"""Chrome, driven for the agent: reading pages, acting on them, the request checkpoint, the live picture and taking over."""
import asyncio
import base64
import contextlib
import functools
import json
import logging
import re
import shutil
import sqlite3
import sys
import time
import weakref
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

from playwright.async_api import Error as PWError
from playwright.async_api import async_playwright

from .sites import RESOLVER, Reach, host_of, is_search, site_of

log = logging.getLogger("errand.browser")
PAGE_JS = (Path(__file__).parent / "page.js").read_text(encoding="utf-8")
CHECK_FRAME = re.compile(r"/recaptcha/(?:api2|enterprise)/(?:anchor|bframe)|hcaptcha\.com|challenges\.cloudflare\.com|arkoselabs|funcaptcha", re.I)
ADS = re.compile(r"doubleclick|googlesyndication|adservice|amazon-adsystem|taboola|outbrain|criteo|adnxs|googletagmanager")
KEYS = {"Enter", "Tab", "Backspace", "Delete", "Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End", "PageUp", "PageDown"}
W, H = 1280, 800
KEEP = "--restore-last-session"  # many sites sign you in only until the browser closes. With this, Chrome keeps such a sign-in in its own encrypted store


_HALF = re.compile("[\ud800-\udfff]")
NOWHERE = "There is no website at that address. Search for it instead."


class BrowserError(Exception):
    pass


@dataclass
class Snap:
    text: str
    url: str
    title: str
    ids: set[int]
    doc: str
    rows: list[tuple[int, str]]  # (id or 0, text) for every line
    card: bool = False
    password: bool = False
    captcha: str = ""
    popup: bool = False

    @property
    def site(self) -> str:
        return site_of(self.url)

    @property
    def key(self) -> int:
        """Equal for two looks at an unchanged page."""
        return hash((self.url, self.title, tuple(self.rows)))

    @property
    def gist(self) -> int:
        """Like key, but only what there is to read: the same whatever is typed or added to the address, to notice going in circles."""
        return hash((self.site, self.title, tuple(re.sub(r' (?:value|chosen)=".*?"', "", t) for _, t in self.rows)))


@dataclass
class FrameRef:
    cdp: object
    fid: str
    doc: str
    el: object = None  # the iframe element, None for the page itself
    ctx: int | None = None


@dataclass(eq=False)
class Tab:
    page: object
    cdp: object
    fid: str
    frames: dict = field(default_factory=dict)
    num: dict = field(default_factory=dict)
    back: dict = field(default_factory=dict)
    doc: str = ""


def to_url(text: str, search: str) -> str:
    """An address, or a search for these words."""
    t = text.strip().strip("<>\"'")
    if re.match(r"https?://", t, re.I):
        return t
    if re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+)?(?:[/?#]\S*)?", t, re.I):
        return "https://" + t
    if re.match(r"[a-z][a-z0-9+.-]*:(//|\S)", t, re.I) and " " not in t:
        raise BrowserError("Only normal web addresses can be opened.")
    return search.replace("%s", quote_plus(t[:300]))


async def online() -> bool:
    """Can any address be looked up at all? Otherwise a missing page is not the page's fault."""
    loop = asyncio.get_running_loop()
    for h in ("duckduckgo.com", "wikipedia.org"):
        try:
            await asyncio.wait_for(loop.getaddrinfo(h, 443), 4)
            return True
        except (OSError, TimeoutError):
            pass
    return False


def steady(f):
    """A tab that closes in the middle of an action is something to look at again, not an error in the program."""
    @functools.wraps(f)
    async def g(self, *a, **k):
        try:
            return await f(self, *a, **k)
        except PWError as e:
            await asyncio.sleep(0.4)
            if not self.ctx or not self.tab:
                raise BrowserError("The browser window was closed.") from e
            return "The page closed or changed at that moment. Look again before you go on."
    return g


class Browser:
    def __init__(self, home: Path, *, test_map: dict[str, str] | None = None):
        self.home, self.test_map = home, test_map or {}
        self.silent: re.Pattern | None = None  # addresses that are not loaded during a job, such as the player of a video that is only read
        self.reach = Reach(set(self.test_map))
        self.pw = self.ctx = self.root = self.tab = None
        self.control = "agent"  # or "user"
        self.links: dict[int, str] = {}  # where the items of the lists seen lately lead to
        self.guard = None  # the running task; asked before risky requests, dialogs and downloads
        self.holding = 0
        self.denied = False  # the last address was refused
        self.notes: list[str] = []  # things that happened on the page, for the agent
        self.user_log: list[str] = []
        self.last_chat = None
        self.kind, self.name, self.exe = "chrome", "Chrome", None  # which browser; exe: where it is, if it is not Google Chrome
        self.account = 1  # which Chrome profile: each account has its own sign-ins
        self.hide: set[str] = set()  # passwords filled in since the start; never shown to the model
        self.saved: list[str] = []  # files downloaded during this task
        self.drove = False  # the user went somewhere by hand since the last task
        self.on_want = None  # told what the page wants from the user: a file, or an answer
        self.wants, self._want, self._hooked = None, None, weakref.WeakSet()
        self._picture, self._heard, self._starting = b"", weakref.WeakSet(), None
        self.on_running = None  # told when Chrome opens and closes
        self.on_point = None  # told where each click lands, as parts of the width and height
        self._busy: dict[object, tuple[str, float]] = {}
        self._watch: set = set()
        self._lock, self._start = asyncio.Lock(), asyncio.Lock()
        self._casting = None
        self.last_used = time.time()

    # ---- life cycle
    @property
    def running(self) -> bool:
        return self.ctx is not None

    async def start(self, hidden: bool = False) -> None:
        async with self._start:
            if self.ctx:
                return
            rules = [f"MAP {h} {to}" for h, to in self.test_map.items()] + RESOLVER
            if self.test_map:
                rules.append("MAP * ~NOTFOUND")  # practice runs must never reach a real site
            opts = dict(headless=hidden, viewport={"width": W, "height": H}, service_workers="block", accept_downloads=True,
                        # let Chrome lock its cookies with the system keyring instead of a fixed password
                        ignore_default_args=["--use-mock-keychain" if sys.platform == "darwin" else "--password-store=basic"] if sys.platform != "win32" and not self.test_map else None,
                        args=[f"--host-resolver-rules={','.join(rules)}", "--hide-crash-restore-bubble", KEEP])
            self.folder()
            self._calm()
            self.no_tabs()
            self.pw = await async_playwright().start()
            try:
                try:
                    ctx = await self.pw.chromium.launch_persistent_context(str(self.folder()), **({"executable_path": self.exe} if self.exe else {"channel": "chrome"}), **opts)
                except PWError as e:
                    if self.exe or "is not found" not in str(e) and "Executable doesn't exist" not in str(e):
                        raise
                    ctx = await self.pw.chromium.launch_persistent_context(str(self.folder("chromium")), **opts)
                self.root = await ctx.browser.new_browser_cdp_session()
                self.root.on("Fetch.requestPaused", self._paused)
                await self.root.send("Fetch.enable", {"patterns": [{"resourceType": t} for t in ("Document", "XHR", "Fetch", "Ping")]})
            except BaseException as e:  # also when the user presses Stop, or that Chrome would stay open and hold the folder
                pw, self.pw, self.root = self.pw, None, None
                try:
                    await asyncio.wait_for(asyncio.shield(pw.stop()), 10)
                except (PWError, TimeoutError):
                    pass
                if not isinstance(e, PWError):
                    raise
                why = "Google Chrome was not found. Install it, or run: errand setup" if "Executable doesn't exist" in str(e) else (
                    f"Errand's {self.name} window is already open from an earlier run. Close it and try again." if "SingletonLock" in str(e) or
                    "existing browser session" in str(e) else str(e).splitlines()[0][:200])
                raise BrowserError(f"{self.name} could not start. {why}") from e
            self.ctx = ctx
            ctx.set_default_timeout(15000)
            ctx.on("page", lambda p: asyncio.ensure_future(self._use(p)))
            ctx.on("close", lambda _: self._gone())
            ctx.on("request", lambda r: self._busy.__setitem__(r, (r.resource_type, time.monotonic())))
            for ev in ("requestfinished", "requestfailed"):
                ctx.on(ev, lambda r: self._busy.pop(r, None))
            await self._use(ctx.pages[0] if ctx.pages else await ctx.new_page())
            if self.on_running:
                self.on_running(True)

    def folder(self, kind: str = "") -> Path:
        """This account's own Chrome folder. It must exist: without it, Chrome would quietly use the user's everyday profile."""
        kind = kind or self.kind
        d = self.home / (kind if self.account == 1 else f"{kind}-{self.account}")
        try:
            d.mkdir(parents=True, exist_ok=True)
            (d / ".errand").touch()
        except OSError as e:
            raise BrowserError(f"The browser folder {d} can't be used ({type(e).__name__}).") from e
        return d

    def no_tabs(self) -> None:
        """KEEP would also open the tabs of last time again. Only the sign-ins are wanted, so the list of tabs goes first."""
        shutil.rmtree(self.folder() / "Default" / "Sessions", ignore_errors=True)

    def signed_in_to_google(self, account: int = 0, kind: str = "") -> bool:
        """Only looks whether Google's sign-in cookie is there. What is in it stays encrypted by Chrome."""
        account, kind = account or self.account, kind or self.kind
        d = self.home / (kind if account == 1 else f"{kind}-{account}") / "Default"
        for f in (d / "Cookies", d / "Network" / "Cookies"):
            if f.exists():
                try:
                    with contextlib.closing(sqlite3.connect(f"{f.as_uri()}?mode=ro&immutable=1", uri=True)) as c:
                        return c.execute("SELECT 1 FROM cookies WHERE host_key='.google.com' AND name='SID'").fetchone() is not None
                except sqlite3.Error:
                    return False
        return False

    async def use(self, account: int) -> None:
        """Changes to another account's Chrome. Only one is open at a time."""
        if account != self.account:
            await self.stop()
            self.account = account

    def _calm(self) -> None:
        """Settings of Errand's own Chrome profile. Nothing may pop up over a page and wait for an answer: requests for your location, camera, microphone or notifications are refused, and Chrome
        does not offer to translate, to save passwords or to sign in with Google. PDFs are downloaded, which asks the user, because the viewer cannot be read from here."""
        f = self.folder() / "Default" / "Preferences"
        try:
            p = json.loads(f.read_text()) if f.exists() else {}
            was = json.dumps(p)
            p.setdefault("plugins", {})["always_open_pdf_externally"] = True
            for k in ("notifications", "geolocation", "media_stream_mic", "media_stream_camera", "federated_identity_api"):
                p.setdefault("profile", {}).setdefault("default_content_setting_values", {}).setdefault(k, 2)  # 2: no. A yes the user gave to one website stays
            p.setdefault("translate", {})["enabled"] = False
            p["credentials_enable_service"] = False
            if json.dumps(p) != was:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(p))
        except (OSError, ValueError) as e:
            log.warning("Chrome settings: %s", type(e).__name__)

    def _gone(self) -> None:
        if self.ctx and self.on_running:
            self.on_running(False)
        self.answer(None)
        self.ctx = self.root = self.tab = self._casting = None
        shutil.rmtree(self.home / "uploads", ignore_errors=True)  # copies of files the user gave to a page
        self._busy.clear()

    async def stop(self) -> None:
        ctx, pw = self.ctx, self.pw
        self._gone()
        self.pw = None
        for closer in (ctx and ctx.close, pw and pw.stop):
            if closer:
                try:
                    await asyncio.wait_for(closer(), 10)
                except Exception as e:
                    log.warning("closing Chrome: %s", type(e).__name__)

    async def _use(self, page) -> None:
        """Makes this tab the one the agent sees."""
        async with self._lock:
            if page.is_closed() or (self.tab and self.tab.page is page):
                return
            try:
                cdp = await self.ctx.new_cdp_session(page)
                fid = (await cdp.send("Page.getFrameTree"))["frameTree"]["frame"]["id"]
            except (PWError, AttributeError):
                return
            if page not in self._hooked:  # a tab can become the current one more than once
                self._hooked.add(page)
                page.on("dialog", self._dialog)
                page.on("download", self._download)
                page.on("filechooser", self._chooser)
                page.on("close", lambda _: asyncio.ensure_future(self._closed(page)))
                if self.tab:
                    self.notes.append("A new tab opened. You are looking at it now.")
            elif self.tab:
                self.notes.append("You are back on an earlier tab.")
            self.tab = Tab(page, cdp, fid)
            await self._cast()

    async def _closed(self, page) -> None:
        if self.ctx and self.tab and self.tab.page is page:
            rest = [p for p in self.ctx.pages if not p.is_closed()]
            if not rest:
                self.tab = None
            try:
                await self._use(rest[-1] if rest else await self.ctx.new_page())
            except PWError:
                pass

    async def fresh(self) -> None:
        """One new, empty tab for a new task."""
        old = list(self.ctx.pages)
        await self._use(await self.ctx.new_page())
        for p in old:
            try:
                await p.close()
            except PWError:
                pass
        self.notes.clear()

    async def aside(self) -> list:
        """A new tab for a short job, while the open ones stay as they are and music goes on playing."""
        keep = [self.tab.page, *(p for p in self.ctx.pages if p is not self.tab.page)]
        await self._use(await self.ctx.new_page())
        self.notes.clear()
        return keep

    async def rejoin(self, keep: list) -> None:
        if not self.ctx or not (left := [p for p in keep if not p.is_closed() and p in self.ctx.pages]):
            return
        await self._use(left[0])
        for p in list(self.ctx.pages):
            if p not in left:
                try:
                    await p.close()
                except PWError:
                    pass
        self.notes.clear()

    async def close_tab(self) -> None:
        if len(self.ctx.pages) > 1:
            await self.tab.page.close()
            await asyncio.sleep(0.2)

    def place(self) -> str:
        """The address of the open page, or nothing if there is none."""
        u = self.tab.page.url if self.ctx and self.tab else ""
        return u if u.startswith("http") and len(u) < 2000 else ""

    def _live(self) -> Tab:
        if not self.tab:
            raise BrowserError("The browser window was closed.")
        self.last_used = time.time()
        return self.tab

    # ---- the request checkpoint
    async def _paused(self, e: dict) -> None:
        root, ok = self.root, False
        try:
            ok = await self._may(e)
        except Exception:
            log.exception("request check failed, so the request was stopped")
        try:
            await root.send(*(("Fetch.continueRequest", {"requestId": e["requestId"]}) if ok else
                              ("Fetch.failRequest", {"requestId": e["requestId"], "errorReason":
                               "Aborted" if e["resourceType"] == "Document" else "BlockedByClient"})))
        except (PWError, AttributeError):
            pass  # the tab is gone

    async def _may(self, e: dict) -> bool:
        r, kind = e["request"], e["resourceType"]
        if why := await self.reach.blocked(r["url"]):
            self.denied = self.denied or kind == "Document"
            self.notes.append(f"Blocked {host_of(r['url']) or r['url'][:40]}: {why}.")
            return False
        if self.silent and self.silent.search(r["url"]):
            return False
        guard = self.guard
        if self.control == "user" or not guard:
            return True
        self.holding += 1
        try:
            if kind == "Document":
                tabs = (await self.root.send("Target.getTargets"))["targetInfos"]
                if any(t["targetId"] == e["frameId"] and t["type"] == "page" for t in tabs) and not await guard.may_visit(r["url"]):
                    self.denied = True
                    return False
            return r["method"] in ("GET", "HEAD", "OPTIONS") or await guard.may_send(r["method"], r["url"], r.get("postData") or "", kind.lower())
        finally:
            self.holding -= 1

    async def _dialog(self, d) -> None:
        try:
            if d.type in ("alert", "beforeunload"):
                if d.type == "alert":
                    self.notes.append(f'The page showed a message: "{d.message[:200]}"')
                return await d.accept()
            if self.control == "user":
                got = await self.ask_user({"kind": d.type, "text": d.message[:300], "value": d.default_value})
                return await (d.dismiss() if got is None else d.accept(str(got)) if d.type == "prompt" else d.accept())
            self.holding += 1
            try:
                ok = await self.guard.may_dialog(d.message[:300]) if self.guard else False
            finally:
                self.holding -= 1
            self.notes.append(f'The page asked "{d.message[:200]}" and the answer was {"OK" if ok else "Cancel"}.')
            await (d.accept() if ok else d.dismiss())
        except PWError:
            pass

    async def _download(self, d) -> None:
        name = re.sub(r"[^\w.\- ()]", "_", d.suggested_filename).lstrip(".")[-120:] or "file"
        if self.control != "user" and (take := getattr(self.guard, "take_paper", None)) and await take(name, d):
            return  # read, and not kept
        self.holding += 1
        try:
            ok = self.control == "user" or (self.guard is not None and await self.guard.may_download(name))
        finally:
            self.holding -= 1
        try:
            if not ok:
                self.notes.append(f"The download of {name} was not allowed.")
                return await d.cancel()
            base = Path.home() / "Downloads"
            folder = (base if base.is_dir() and not self.test_map else self.home) / "Errand"
            folder.mkdir(parents=True, exist_ok=True)
            path, n = folder / name, 1
            while path.exists():
                path, n = folder / f"{Path(name).stem} ({n}){Path(name).suffix}", n + 1
            await d.save_as(path)
            self.notes.append(f"Downloaded {path.name} to {folder}.")
            self.saved.append(str(path))
        except PWError as e:
            self.notes.append(f"The download of {name} failed ({type(e).__name__}).")

    async def _chooser(self, fc) -> None:
        if self.control != "user":
            self.notes.append("The page asked for a file. Only the user can choose files.")
            return
        try:
            if files := await self.ask_user({"kind": "file", "text": "", "many": fc.is_multiple()}):
                await fc.set_files(files)
        except PWError as e:
            log.warning("giving a file to the page: %s", type(e).__name__)

    async def ask_user(self, what: dict, limit: float = 600):
        """Shows a question of the page on the Errand screen, because Chrome's own windows do not open here. None: cancelled."""
        self.answer(None)
        self.wants, self._want = what, asyncio.get_running_loop().create_future()
        if self.on_want:
            self.on_want(what)
        try:
            return await asyncio.wait_for(self._want, limit)
        except TimeoutError:
            return None
        finally:
            self.wants = self._want = None
            if self.on_want:
                self.on_want(None)

    def answer(self, value) -> None:
        if self._want and not self._want.done():
            self._want.set_result(value)

    # ---- running our script, out of the page's reach
    async def _eval(self, f: FrameRef, expr: str, timeout: float = 8):
        for last in (False, False, True):
            try:
                if f.ctx is None:
                    f.ctx = (await f.cdp.send("Page.createIsolatedWorld", {"frameId": f.fid, "worldName": "errand"}))["executionContextId"]
                    await f.cdp.send("Runtime.evaluate", {"expression": PAGE_JS, "contextId": f.ctx})
                r = await asyncio.wait_for(f.cdp.send("Runtime.evaluate", {"expression": expr, "contextId": f.ctx, "returnByValue": True,
                                                                           "awaitPromise": True}), timeout)
                if "exceptionDetails" in r:
                    x = r["exceptionDetails"]
                    raise BrowserError("page script: " + ((x.get("exception") or {}).get("description") or x.get("text", ""))[:200])
                return self._scrub(r["result"].get("value"))
            except (PWError, TimeoutError) as e:  # the page moved on while we were asking
                f.ctx = None
                if last:
                    raise BrowserError("The page did not answer.") from e
                await asyncio.sleep(0.25)

    def _scrub(self, v):
        """No page gets to show a saved password to the model, for example after "show password"."""
        if isinstance(v, str):
            v = _HALF.sub("", v)  # half an emoji, where a text was cut: no model and no database takes it
            for p in self.hide:
                v = v.replace(p, "•••")
            return v
        return [self._scrub(x) for x in v] if isinstance(v, list) else {k: self._scrub(x) for k, x in v.items()} if isinstance(v, dict) else v

    async def _main(self, t: Tab) -> FrameRef:
        fr = (await t.cdp.send("Page.getFrameTree"))["frameTree"]["frame"]
        if fr["loaderId"] != t.doc:
            t.doc, t.frames, t.num, t.back = fr["loaderId"], {}, {}, {}
        return t.frames.setdefault("main", FrameRef(t.cdp, t.fid, t.doc))

    async def _inner(self, t: Tab) -> list[FrameRef]:
        """Visible frames inside the page, such as an embedded booking form."""
        out, used = [], set()
        for f in t.page.main_frame.child_frames[:25]:
            if len(out) == 4:
                break
            if ADS.search(f.url):
                continue
            try:
                el = await f.frame_element()
                box = await el.bounding_box()
                if not box or box["width"] < 120 or box["height"] < 50 or box["y"] > H * 1.8 or box["y"] + box["height"] < 0:
                    continue
                ref = t.frames.get(f)
                if ref is None or ref.cdp is t.cdp:
                    try:
                        cdp = await self.ctx.new_cdp_session(f)
                        fr = (await cdp.send("Page.getFrameTree"))["frameTree"]["frame"]
                    except PWError:  # same process as the page
                        cdp = t.cdp
                        kids = [c["frame"] for c in (await cdp.send("Page.getFrameTree"))["frameTree"].get("childFrames", [])]
                        fr = next((k for k in kids if k["id"] not in used and k["url"] == f.url.split("#")[0]), None)
                        if not fr:
                            continue
                    used.add(fr["id"])
                    if ref is None or ref.doc != fr["loaderId"]:
                        ref = t.frames[f] = FrameRef(cdp, fr["id"], fr["loaderId"])
                ref.el = el
                out.append(ref)
            except PWError:
                continue
        return out

    async def _call(self, gid: int, expr: str):
        t = self._live()
        if gid not in t.back:
            return None
        ref, local = t.back[gid]
        if (await self._main(t)).doc != t.doc or gid not in t.back:
            return None
        return await self._eval(ref, expr.replace("ID", str(local), 1))

    # ---- reading
    async def snapshot(self, cap: int = 9000) -> Snap:
        for last in (False, False, True):
            t = self._live()
            try:
                main = await self._main(t)
                break
            except PWError as e:  # a pop-up that closes by itself: the tab under it is next
                if last:
                    raise BrowserError("The browser window was closed." if not self.ctx else "The page did not answer.") from e
                await asyncio.sleep(0.4)
        s = await self._eval(main, f"__er.snap({{cap:{cap}}})")
        parts = [(main, s)]
        if not s["popup"]:
            for ref in await self._inner(t):
                try:
                    if host_of(await ref.el.get_attribute("src") or "") in s["pay"]:
                        continue
                    parts.append((ref, await self._eval(ref, f"__er.snap({{cap:{cap // 3}}})", 3)))
                except (BrowserError, PWError):
                    pass
        lines, ids, rows = [], set(), []
        for ref, p in parts:
            if ref is not main and p["lines"]:
                lines.append("(inside a frame on this page:)")
            mark = 0 < sum(p["fresh"]) <= 0.4 * len(p["lines"])
            for (local, text), new in zip(p["lines"], p["fresh"], strict=True):
                rows.append((0, text))
                if local:
                    key = (ref.fid, ref.doc, local)
                    n = t.num.setdefault(key, len(t.num) + 1)
                    t.back[n] = (ref, local)
                    ids.add(n)
                    rows[-1] = (n, text)
                    text = f"[{n}] {text}"
                lines.append(("+ " if new and mark else "") + text)
        for h in s["pay"]:
            lines.append(f"(payment box from {h}: only the user can fill this in)")
        if s["captcha"] != "wall" and await self._check_box(t):
            s["captcha"] = "wall" if is_search(s["url"]) else "box"  # a search page with a check on it shows no results
        if s["captcha"] == "box":
            lines.append("(robot check: only the user can do this)")
        head = f'Page: "{s["title"]}" at {re.sub(r"^https?://(www[.])?", "", s["url"])[:110]}'
        if s["popup"]:
            head += "\nA box is open in front of the page. Deal with it or close it first."
        if s["y"] > 40:
            head += "\n(more above: scroll up)"
        tail = "\n(more below: scroll down)" if s["cut"] or s["y"] + s["view"] * 1.8 < s["height"] - 40 else ""
        return Snap(head + "\n" + ("\n".join(lines) or "(the page is empty)") + tail, s["url"], s["title"], ids, t.doc, rows, s["card"], s["password"],
                    s["captcha"], s["popup"])

    async def _check_box(self, t: Tab) -> bool:
        """A visible person check in a frame. The browser lists these frames even when the page hides them from scripts."""
        for f in t.page.frames[1:40]:
            if CHECK_FRAME.search(f.url) and "size=invisible" not in f.url:
                try:
                    box = await (await f.frame_element()).bounding_box()
                except PWError:
                    continue
                if box and box["width"] > 200 and box["height"] > 50 and box["y"] < H and box["y"] + box["height"] > 0:
                    return True
        return False

    async def results(self) -> list[tuple[int, str, str]]:
        """The items of the main list on this page, in order: the number the agent can press, the title, and all its text."""
        t = self._live()
        main, out = await self._main(t), []
        for local, text, full, href in await self._eval(main, "__er.results()"):
            n = t.num.setdefault((main.fid, main.doc, local), len(t.num) + 1)
            t.back[n] = (main, local)
            out.append((n, text, full))
            if re.match(r"https?://", href or ""):
                self.links[n] = href
        return out

    async def media(self, wish: str, by: float = 0) -> dict | None:
        """Pauses, plays or mutes the video or music on the page. None if there is none."""
        return await self._eval(await self._main(self._live()), f"__er.media({json.dumps(wish)}, {float(by)})")

    async def choose_order(self, label: str) -> str:
        """Picks an order in a list that the shop hides behind a button of its own. Returns the name of the order, or nothing."""
        return await self._eval(await self._main(self._live()), f"__er.order({json.dumps(label)})")

    async def info(self, gid: int) -> dict | None:
        return await self._call(gid, "__er.info(ID)")

    async def read(self, limit: int = 7000) -> str:
        t = self._live()
        return await self._eval(await self._main(t), f"__er.text({limit})")

    async def ask_page(self, expr: str):
        """One of the program's own questions to the open page."""
        return await self._eval(await self._main(self._live()), expr)

    async def heads(self, limit: int = 40) -> list[tuple[str, str]]:
        """An article that is a list ("the 20 best ..."): its headings, each with a sentence or two. Empty if it is not one."""
        return [tuple(x) for x in await self._eval(await self._main(self._live()), f"__er.heads({limit})")]

    async def ai(self) -> list[dict]:
        """What the website's own AI wrote: kind "answer" (above search results) or "reviews" (what customers say), and the text."""
        return await self._eval(await self._main(self._live()), "__er.ai()", 3) or []

    async def nag(self) -> dict | None:
        """The box that lies over the page: its text, and the button that closes it. None if there is no box."""
        t = self._live()
        main = await self._main(t)
        p = await self._eval(main, "__er.nag()", 3)
        if p and p["id"]:
            n = t.num.setdefault((main.fid, main.doc, p["id"]), len(t.num) + 1)
            t.back[n] = (main, p["id"])
            p["id"] = n
        return p

    async def shot(self) -> str:
        return base64.b64encode(await self._live().page.screenshot(type="jpeg", quality=60, scale="css", timeout=10000)).decode()

    # ---- acting. Each returns a problem in plain words, or None.
    async def _point(self, gid: int) -> dict:
        p = await self._call(gid, "__er.point(ID)")
        if p and p.get("away"):  # the bar with Amazon's search box slides out of the window on the way down, and comes back at the top
            await self._call(gid, "__er.top()")
            for _ in range(6):
                await asyncio.sleep(.2)
                if not (p := await self._call(gid, "__er.point(ID)")) or not p.get("away"):
                    break
        if not p or p.get("gone"):
            return {"problem": "That item is no longer on the page."}
        ref = self.tab.back[gid][0]
        if ref.el:
            box = await ref.el.bounding_box() or {"x": 0, "y": 0}
            p["x"], p["y"] = p["x"] + box["x"], p["y"] + box["y"]
        if p.get("covered"):
            p["problem"] = f'"{p["covered"]}" is in front of it. Close or handle that first.'
        return p

    @steady
    async def click(self, gid: int) -> str | None:
        p = await self._point(gid)
        if p.get("problem"):
            return p["problem"]
        if self.on_point:
            self.on_point(round(p["x"] / W, 4), round(p["y"] / H, 4))
        m = self._live().page.mouse
        await m.move(p["x"], p["y"], steps=4)
        await m.click(p["x"], p["y"], delay=25)
        return None

    async def focused(self) -> dict | None:
        """The field that really has the cursor; clicking a search box often opens another one."""
        t = self._live()
        for ref in [await self._main(t), *(await self._inner(t))]:
            a = await self._eval(ref, "__er.active()")
            if a and a.get("editable"):
                n = t.num.setdefault((ref.fid, ref.doc, a["id"]), len(t.num) + 1)
                t.back[n] = (ref, a["id"])
                return {**a, "gid": n}
        return None

    @steady
    async def fill(self, gid: int, text: str) -> str | None:
        """Types into the field that has the cursor, then checks what arrived."""
        kb = self._live().page.keyboard
        if (await self.info(gid) or {}).get("kind") == "date field":
            return None if await self._call(gid, f"__er.setDate(ID,{json.dumps(text)})") else "Use the form YYYY-MM-DD for this date."
        await kb.press("ControlOrMeta+a")
        if len(text) <= 80 and not re.search(r"[\r\n]", text):  # typed as keys, a line break would be Enter, and that can send
            await kb.type(text, delay=12)
        else:
            await kb.insert_text(text)
        await asyncio.sleep(0.15)
        got = await self._call(gid, "__er.value(ID)")
        plain = lambda s: re.sub(r"[\W_]+", "", s or "").lower()
        if got is not None and plain(text)[:40] not in plain(got):
            day = " Type the date in the same form as it shows, or press the field and then the day in the calendar." if re.search(r"\d{1,4}[-/. ]\w{2,3}[-/. ]\d{1,4}", got) and re.search(r"\d", text) else ""
            return f'The field now shows "{got[:60]}" instead of what was typed.{day}'
        return None

    @steady
    async def slide(self, gid: int, text: str) -> str | None:
        """Moves a slider to the value it should show, with the arrow keys, because dragging needs the exact spot."""
        number = lambda s: float(m[0].replace(",", "")) if (m := re.search(r"-?\d[\d,]*(?:\.\d+)?", s or "")) else None
        want, s = number(text), await self._call(gid, "__er.slider(ID)")
        if not s:
            return "That item is no longer on the page."
        if want is None:
            return "A slider needs a number."
        if s["plain"]:
            s = await self._call(gid, f"__er.slider(ID,{want:g})")
        else:
            kb, seen, key = self._live().page.keyboard, [number(s["text"])], ""
            while len(seen) < 300 and seen[-1] is not None and seen[-1] != want:
                step = "ArrowRight" if seen[-1] < want else "ArrowLeft"
                if key and step != key:  # it went past: the value does not exist, so take the nearer of the two
                    if abs(seen[-2] - want) < abs(seen[-1] - want):
                        await kb.press(step)
                    break
                key = step
                await kb.press(key)
                s = await self._call(gid, "__er.slider(ID)") or s
                now = number(s["text"])
                if now == seen[-1] or now is None:
                    break
                seen.append(now)
            await asyncio.sleep(0.1)
            s = await self._call(gid, "__er.slider(ID)") or s
        got = number((s or {}).get("text"))
        return None if got == want else f'The slider now shows "{(s or {}).get("text", "")[:40]}", the nearest it could be set to.' if got is not None else "The slider did not move."

    @steady
    async def press(self, key: str) -> None:
        await self._live().page.keyboard.press(key)

    @steady
    async def choose(self, gid: int, text: str) -> str | None:
        r = await self._call(gid, f"__er.choose(ID,{json.dumps(text)})")
        if not r or r.get("gone"):
            return "That item is no longer on the page."
        if r.get("notSelect"):
            return "That is not a dropdown list. Click it instead, then click a choice."
        return f"No such choice. Choices: {' | '.join(r['options'])}"[:600] if "options" in r else None

    @steady
    async def scroll(self, up: bool) -> None:
        m = self._live().page.mouse
        await m.move(W / 2, H / 2)
        await m.wheel(0, -620 if up else 620)

    async def login_form(self) -> dict | None:
        """The sign-in form on this page, if there is one: its exact address and which fields it has."""
        t = self._live()
        for ref in [await self._main(t), *(await self._inner(t))]:
            try:
                f = await self._eval(ref, "__er.login()", 3)
            except (BrowserError, PWError):
                continue
            if f and (f["user"] or f["pass"]) and not f["many"] and (f["safe"] or f["host"] in self.test_map):
                gids = [t.num.setdefault((ref.fid, ref.doc, i), len(t.num) + 1) for i in (f["user"], f["pass"]) if i]
                return {**f, "ref": ref, "gids": gids}
        return None

    async def sign_in(self, host: str, username: str, password: str) -> str | None:
        """Fills a saved login into the form of exactly this address, once. Returns a problem, or None."""
        if len(password) > 3:
            self.hide.add(password)
        for part in (1, 2):
            f = await self.login_form()
            end = time.monotonic() + 10
            while part == 2 and not (f and f["pass"]) and time.monotonic() < end:  # many sites ask for the name first
                await asyncio.sleep(0.4)
                f = await self.login_form()
            if not f or f["host"] != host or (part == 2 and not f["pass"]):
                return "It did not ask for the password in the usual way."
            for gid, value, secret in ((f["user"], username, False), (f["pass"], password, True)):
                if gid and value and not await self._eval(f["ref"], f"__er.putLogin({gid},{json.dumps(value)},{json.dumps(host)},{json.dumps(secret)})"):
                    return "The sign-in form changed while I was filling it in."
            await asyncio.sleep(0.2)
            await self._live().page.keyboard.press("Enter")
            if f["pass"]:
                break
        doc, start, gone = self._live().doc, time.monotonic(), 0
        while time.monotonic() < start + 9:
            await self.settle()
            now = await self.login_form()
            if not (now and now["pass"]):
                gone += 1
                if gone > 1:  # not just the moment between two pages
                    return None
            elif self._live().doc != doc and time.monotonic() > start + 1.5:
                break  # a new page with the same form
            await asyncio.sleep(0.4)
        return "The site did not accept it."

    async def open(self, url: str) -> str | None:
        err = await self._goto(url)
        if err == NOWHERE and (m := re.match(r"(https?://)(www\.)?([^/:]+\..+)", url)):  # some sites exist only with www, others only without
            err = await self._goto(m[1] + ("" if m[2] else "www.") + m[3])
        return err

    async def _goto(self, url: str) -> str | None:
        if host_of(url) in self.test_map:
            url = url.replace("https://", "http://", 1)
        self.denied, self.answered = False, 0
        try:
            r = await self._live().page.goto(url, wait_until="commit", timeout=30000)
            self.answered = r.status if r else 0
        except PWError as e:
            m = str(e)
            if self.denied:
                return "That address was not allowed."
            if "ERR_ABORTED" in m or "Download is starting" in m or "interrupted by another navigation" in m:
                return None  # a download, or the site moved us on
            if "INTERNET_DISCONNECTED" in m or "PROXY_CONNECTION_FAILED" in m or ("NAME_NOT_RESOLVED" in m and not self.test_map and not await online()):
                raise BrowserError("There is no internet connection right now. Check it, then press Try again.") from e
            if "NAME_NOT_RESOLVED" in m:
                return NOWHERE
            if "ERR_CERT" in m or "ERR_SSL" in m:
                return "The browser warns that the connection to that website is not safe (its security certificate is not valid), so it stays closed. Use another website."
            return "That page did not open" + (" in time." if "Timeout" in m else f" ({(re.search(r'ERR_[A-Z_]+', m) or ['unknown reason'])[0]}).")
        return None

    async def _to(self, page, close) -> None:
        """From a tab that a link opened, back to the page with that link."""
        await self._use(page)
        await close.close()

    async def go_back(self) -> str | None:
        try:
            page = self._live().page
            was = page.url
            back = await page.opener()
            back = back if back and not back.is_closed() else None
            if not await page.go_back(wait_until="commit", timeout=10000) and page.url != "about:blank":
                for _ in range(15):  # sites like YouTube change pages by themselves, and then going back gives no answer
                    if page.url != was:
                        return None
                    await asyncio.sleep(0.1)
                return await self._to(back, page) if back else "There is no earlier page."
            if page.url == "about:blank":  # the empty page a new tab starts with
                if back:
                    return await self._to(back, page)
                await page.go_forward(wait_until="commit", timeout=10000)
                return "There is no earlier page."
            return None
        except PWError:
            return "Going back did not work."

    async def reply(self, limit: float = 75) -> bool:
        """After sending a message: waits while an answer is being written, as on AI chat sites. Returns whether one came."""
        start, size, still, grew = time.monotonic(), None, 0, 0
        while (t := time.monotonic() - start) < limit:
            try:
                n, busy = await self._eval(await self._main(self._live()), "__er.writing()", 3)
            except (BrowserError, PWError):
                n, busy = size, False
            if size is not None:
                grew += max(0, n - size)
                still = 0 if busy or n != size else still + 1
            size = n
            if still >= (5 if grew > 40 else 8) and t > 3:
                break
            await asyncio.sleep(0.4)
        return grew > 40

    async def settle(self, limit: float = 6.0) -> None:
        """Waits until the page has reacted: requests finished, then nothing moving for a moment."""
        await asyncio.sleep(0.12)
        end = time.monotonic() + limit
        while time.monotonic() < end:
            now = time.monotonic()
            if self.holding:
                end = now + limit
            elif not any(k in ("document", "xhr", "fetch", "script", "stylesheet") and now - t < 3.5 for k, t in list(self._busy.values())):
                break
            await asyncio.sleep(0.07)
        try:
            t = self._live()
            await self._eval(await self._main(t), "document.body ? __er.quiet(170, 900) : 0", 3)
        except (BrowserError, PWError):
            pass

    # ---- live picture and taking over
    async def watch(self, cb) -> None:
        self._watch.add(cb)
        await self._cast()
        if self._picture:  # Chrome sends a new one only when something moves, so a second window would stay empty
            await cb(self._picture)

    def unwatch(self, cb) -> None:
        self._watch.discard(cb)
        if not self._watch and self._casting:
            asyncio.ensure_future(self._cast())

    async def _cast(self) -> None:
        want = self.tab.cdp if self.tab and self._watch else None
        if want is self._casting and want is not None:
            return
        old, self._casting, self._picture = self._casting, want, b""
        if old:
            try:
                await old.send("Page.stopScreencast")
            except PWError:
                pass
        if want:
            if want not in self._heard:
                self._heard.add(want)
                want.on("Page.screencastFrame", lambda e, c=want: asyncio.ensure_future(self._frame(c, e)))
            self._starting = asyncio.ensure_future(self._first(want))

    async def _first(self, cdp) -> None:
        """Starts the pictures. While a page is changing this can fail, and a page on which nothing moves may send none at all, so then the first one is taken."""
        started = False
        for _ in range(12):
            if cdp is not self._casting:
                return
            try:
                if not started:
                    await asyncio.wait_for(cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 80, "maxWidth": W, "maxHeight": H}), 3)
                    started = True
                await asyncio.sleep(0.4)
                if self._picture or cdp is not self._casting:
                    return
                r = await asyncio.wait_for(cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 80}), 3)
                if cdp is self._casting and not self._picture:
                    self._picture = base64.b64decode(r["data"])
                    await asyncio.gather(*(cb(self._picture) for cb in list(self._watch)), return_exceptions=True)
                return
            except (PWError, TimeoutError):
                await asyncio.sleep(0.3)

    async def _frame(self, cdp, e: dict) -> None:
        if cdp is self._casting:
            data = self._picture = base64.b64decode(e["data"])
            await asyncio.gather(*(cb(data) for cb in list(self._watch)), return_exceptions=True)
        try:
            await cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
        except PWError:
            pass

    async def user_input(self, m: dict) -> None:
        """Mouse and keys from the person watching. Only while they are in control. What they type is never recorded."""
        if self.control != "user" or not self.tab:
            return
        page, k = self.tab.page, m.get("t")
        try:
            if k in ("move", "down", "up", "wheel"):
                x, y = min(max(float(m["x"]), 0), 1) * W, min(max(float(m["y"]), 0), 1) * H
                await page.mouse.move(x, y)
                if k == "down":
                    hit = await self._eval(await self._main(self.tab), f"__er.at({x},{y})", 2)
                    if hit and not hit["secret"] and hit["name"]:
                        self.user_log.append(f'clicked {hit["kind"]} "{hit["name"]}" on {site_of(page.url)}')
                    await page.mouse.down(click_count=min(int(m.get("n", 1)), 3))
                elif k == "up":
                    await page.mouse.up(click_count=min(int(m.get("n", 1)), 3))
                elif k == "wheel":
                    await page.mouse.wheel(float(m.get("dx", 0)), float(m.get("dy", 0)))
            elif k == "text":
                await page.keyboard.insert_text(str(m["text"])[:5000])
            elif k == "key" and (m["key"] in KEYS or (m.get("ctrl") and re.fullmatch(r"[acvxzy]", m["key"]))):
                await page.keyboard.press(("ControlOrMeta+" if m.get("ctrl") else "") + ("Shift+" if m.get("shift") else "") + m["key"])
            elif k == "open":
                await page.goto(to_url(str(m["url"]), "https://duckduckgo.com/?q=%s"), wait_until="commit", timeout=20000)
            elif k in ("back", "reload"):
                await (page.go_back if k == "back" else page.reload)(wait_until="commit", timeout=10000)
        except (PWError, BrowserError, KeyError, ValueError, TypeError) as e:
            log.info("input ignored: %s", type(e).__name__)
