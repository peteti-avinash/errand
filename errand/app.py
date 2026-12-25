"""The local web server. Only this computer can reach it, and only with the login cookie."""
import asyncio
import hmac
import html
import json
import os
import re
import secrets
import shutil
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from urllib.parse import quote, unquote

from fastapi import FastAPI, Path as PathArg, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from .agent.tools import home as home_country
from . import agenda, aloud, handles, lists, loops, make, mini, panels
from .browser.session import BrowserError
from .learn.builder import run as run_feature
from .core import DEFAULT_MODEL, JOBS, Core, version
from .flash import Flash
from .files import BIGGEST
from .models import gpu
from .models.base import ModelError
from .browser.sites import ENGINES, site_of
from .models.router import PROVIDERS
from .vault import BROWSERS

STATIC = Path(__file__).parent / "static"
COOKIE = "errand"
SPENDING = {"enabled": False, "currency": "INR", "per_purchase": 1000, "per_day": 2000}
DEFAULTS = {"jobs": {}, "local_model": DEFAULT_MODEL, "backup": [], "cloud_fallback": False, "keep_private_local": True, "show_browser": True, "ask_sites": False, "desktop_messages": True, "local_last": True, "gpu_wait": True,
            "limits": {}, "improve": "daily", "check_answers": True, "notice": True, "improve_apply": False, "spending": SPENDING, "theme": "auto", "search_url": ENGINES["DuckDuckGo"], "browser": "chrome"}


Id = Annotated[int, PathArg(ge=0, le=2**53)]  # larger numbers do not fit in the database


def whole(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 2**53 else None


def command() -> str:
    """How this copy is started, for messages that ask the user to do it."""
    folder = Path(__file__).parents[1]
    return f"cd {folder} && uv run errand" if Path(sys.prefix) == folder / ".venv" and not shutil.which("errand", path=os.defpath + ":" + str(Path.home() / ".local/bin")) else "errand"


def page() -> str:
    """The name of the screen's program file, which changes with every build."""
    f = STATIC / "index.html"
    m = re.search(r"/assets/([\w.-]+\.js)", f.read_text()) if f.exists() else None
    return m[1] if m else ""


def token(home: Path) -> str:
    f = home / "token"
    if not f.exists():
        with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as h:
            h.write(secrets.token_urlsafe(32))
    return f.read_text().strip()


def check_setting(k: str, v):
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e9
    pick = lambda x: isinstance(x, dict) and isinstance(x.get("provider"), str) and isinstance(x.get("model"), str) and 0 < len(x["model"]) < 200
    ok = {
        "jobs": lambda: isinstance(v, dict) and all(j in JOBS and pick(c) for j, c in v.items()),
        "backup": lambda: isinstance(v, list) and len(v) <= 10 and all(map(pick, v)),
        "limits": lambda: isinstance(v, dict) and all(isinstance(p, str) and (n is None or num(n)) for p, n in v.items()),
        "spending": lambda: isinstance(v, dict) and set(v) == set(SPENDING) and isinstance(v["enabled"], bool) and num(v["per_purchase"]) and num(v["per_day"])
        and re.fullmatch(r"[A-Z]{3}", str(v["currency"])) is not None,
        "local_model": lambda: isinstance(v, str) and 0 < len(v) < 200,
        "improve": lambda: v in ("off", "daily", "weekly"),
        "browser": lambda: isinstance(v, str) and v in BROWSERS,
        "theme": lambda: v in ("auto", "light", "dark"),
        "search_url": lambda: isinstance(v, str) and re.fullmatch(r"https://[\w.-]+/\S*%s\S*", v) is not None,
    }.get(k, lambda: k in DEFAULTS and isinstance(v, bool))
    if not ok():
        raise ValueError(f"That value doesn't work for {k}.")


class Guard:
    """Checks every request: the right address, the right cookie, and nothing sent from another website."""

    def __init__(self, app, secret: str, port: int):
        self.how = html.escape(command())
        self.app, self.secret, self.hosts = app, secret, {f"127.0.0.1:{port}", f"localhost:{port}"}

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        h = {k.decode().lower(): v.decode("latin-1") for k, v in scope["headers"]}
        host, path, ws = h.get("host", ""), scope["path"], scope["type"] == "websocket"
        cookie = next((c.split("=", 1)[1] for c in h.get("cookie", "").split("; ") if c.startswith(COOKIE + "=")), "")
        bearer = h.get("authorization", "").removeprefix("Bearer ")
        good = lambda t: hmac.compare_digest(t.encode(), self.secret.encode())
        why = None
        if host not in self.hosts:
            why = "Wrong address."
        elif h.get("origin", f"http://{host}") != f"http://{host}":
            why = "Requests from other websites are blocked."
        elif not good(bearer) and path != "/login" and not path.startswith("/assets/"):
            if not good(cookie):
                why = "Not signed in."
            elif (ws or scope.get("method") not in ("GET", "HEAD")) and "origin" not in h:
                why = "Requests from other websites are blocked."
        if why:
            if ws:
                await receive()
                return await send({"type": "websocket.close", "code": 4403, "reason": why})
            page = path == "/" and why == "Not signed in."
            body = HTMLResponse("<!doctype html><meta charset=utf-8><title>Errand</title><body style='font:16px system-ui;margin:15vh auto;max-width:28em'>"
                                f"<h2>Errand is running</h2><p>To open it here, run this in a terminal on this computer:</p><p><code>{self.how}</code></p>", 401) if page else JSONResponse({"error": why}, 403)
            return await body(scope, receive, send)

        async def out(m):
            if m["type"] == "http.response.start":
                csp = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self'; font-src 'self'; "
                       f"connect-src 'self' ws://{host}; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
                m["headers"] = [*m["headers"], (b"content-security-policy", csp.encode()), (b"x-content-type-options", b"nosniff"),
                                (b"referrer-policy", b"no-referrer"), (b"cache-control", b"public, max-age=31536000, immutable" if path.startswith("/assets/") else b"no-store")]
            await send(m)
        await self.app(scope, receive, out)


def create_app(core: Core, port: int = 8787, restart=None) -> FastAPI:
    """restart: starts the program again, to use an update. Without it, the user has to do that."""
    began, how = version(), command()

    @asynccontextmanager
    async def life(_):
        t = asyncio.create_task(core.ticking())
        yield
        t.cancel()
    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
    secret, codes = token(core.home), {}
    app.add_middleware(Guard, secret=secret, port=port)
    db = core.db

    @app.exception_handler(ValueError)
    @app.exception_handler(ModelError)
    @app.exception_handler(BrowserError)
    async def bad(_, e):
        return JSONResponse({"error": core.keys.redact(str(e)), "kind": getattr(e, "kind", "")}, 400)

    @app.exception_handler(RequestValidationError)
    async def odd(_, e):
        return JSONResponse({"error": "That request could not be read."}, 400)

    # ---- signing in
    @app.post("/api/code")
    async def code():
        c = secrets.token_urlsafe(16)
        codes[c] = time.time() + 120
        return {"code": c, "old": version() != began, "busy": bool(core.turns or core.signing)}

    @app.post("/api/restart")
    async def again():
        if core.turns or core.signing:
            raise ValueError("I am still working on something. Stop it first, or wait until it is done.")
        if core.browser.control == "user":
            raise ValueError("You are using the browser. Press Done there first.")
        if not restart:
            raise ValueError(f"Press Ctrl+C where Errand runs, then start it again with: {how}")
        restart()
        return {}

    @app.get("/login")
    async def login(code: str = ""):
        if codes.pop(code, 0) < time.time():
            return HTMLResponse(f"<!doctype html><meta charset=utf-8><title>Errand</title><body style='font:16px system-ui;margin:15vh auto;max-width:28em'><h2>This link was already used, or is too old</h2><p>For a new one, run this in a terminal:</p><p><code>{html.escape(how)}</code></p>", 403)
        r = RedirectResponse("/", 303)
        r.set_cookie(COOKIE, secret, max_age=90 * 86400, httponly=True, samesite="strict")
        return r

    # ---- everything the screen needs at start
    def settings() -> dict:
        return {k: db.get(k, d) for k, d in DEFAULTS.items()}

    @app.get("/api/state")
    async def state():
        run = core.run
        pend = db.all("SELECT a.*, r.chat_id chat FROM approvals a LEFT JOIN runs r ON r.id=a.run_id WHERE a.status='pending'")
        return {"page": page(), "old": version() != began, "command": how, "settings": settings(), "attach": BIGGEST, "lessons": True, "places": True, "home": {"cards": len(core.panels.cards())}, "improve": {"new": sum(c["status"] in ("new", "better") for c in core.improve.all()), "now": core.improve.now}, "engines": ENGINES, "browsers": [{"id": k, "name": v[0], "found": core.find_browser(k) is not None} for k, v in BROWSERS.items()], "providers": core.router.info(), "jobs": JOBS, "projects": db.all("SELECT id, name FROM projects ORDER BY name COLLATE NOCASE"), "chats": db.all("SELECT * FROM chats WHERE id NOT IN (SELECT chat FROM panels WHERE chat IS NOT NULL) ORDER BY pinned DESC, updated DESC LIMIT 200"),
                "busy": list(core.turns), "queued": {c: [a.text for a in q] for c, q in core.queued.items() if q}, "approvals": [{**a, **core.shown.get(a["id"], {}), "always": a["kind"] in ("send", "personal", "leave")} for a in pend], "control": core.browser.control, "want": core.browser.wants, "locked": core.keys.locked,
                "browser": core.browser.running, "run": run and {"id": run.id, "chat": run.chat_id, "task": run.task, "status": run.status, "control": core.browser.control, **(run.card if run.status == "yours" else {})}, "accounts": core.accounts.all(), "account": core.accounts.main(), "signing": bool(core.signing), "loops": [{"id": x["id"], "chat_id": x["chat_id"], "task": x["task"], "often": loops.in_words(x), "next": x["next"], "active": x["active"]} for x in db.all("SELECT * FROM loops ORDER BY id")], "skills": [{"name": s["name"], "description": s["description"]} for s in core.skills.all() if s["on"]]}

    @app.get("/api/foryou")
    async def foryou():
        return core.for_you()

    @app.get("/api/chats/{cid}")
    async def chat(cid: Id):
        return core.messages(cid)

    @app.delete("/api/chats/{cid}")
    async def del_chat(cid: Id):
        await core.delete_chat(cid)
        return {}

    @app.post("/api/send")
    async def send(b: dict):
        if b.get("mode", "auto") not in ("auto", "chat", "browse"):
            raise ValueError("Unknown mode.")
        return {"chat": core.send(whole(b.get("chat")), str(b.get("text", ""))[:20000], b.get("mode", "auto"), attached=[i for i in b.get("files") or [] if whole(i) is not None] if isinstance(b.get("files"), list) else None, project=whole(b.get("project")))}

    @app.put("/api/chats/{cid}")
    async def change_chat(cid: Id, b: dict):
        """Another name, or another project."""
        if not db.one("SELECT 1 FROM chats WHERE id=?", cid):
            raise ValueError("That errand is gone.")
        if "title" in b:
            title = " ".join(str(b["title"] or "").split())[:80]
            if not title:
                raise ValueError("Give it a name.")
            db.run("UPDATE chats SET title=? WHERE id=?", title, cid)
        if "project" in b:
            core.projects.put(cid, whole(b["project"]))
        if "pinned" in b:
            db.run("UPDATE chats SET pinned=? WHERE id=?", int(b["pinned"] is True), cid)
        core.emit("chats")
        return {}

    @app.post("/api/find")
    async def find(b: dict):
        return core.find(str(b.get("text") or ""))

    # ---- projects
    @app.get("/api/projects")
    async def projects():
        return core.projects.all()

    @app.post("/api/projects")
    async def new_project(b: dict):
        return {"id": core.projects.save(b.get("name") or "", b.get("about") or "")}

    @app.put("/api/projects/{pid}")
    async def change_project(pid: Id, b: dict):
        core.projects.save(b.get("name") or core.projects.one(pid)["name"], b.get("about"), pid)
        return {}

    @app.delete("/api/projects/{pid}")
    async def del_project(pid: Id):
        core.projects.delete(pid)
        return {}

    @app.put("/api/projects/{pid}/files/{fid}")
    async def project_file(pid: Id, fid: Id):
        core.projects.add_file(pid, fid)
        return {}

    @app.delete("/api/projects/{pid}/files/{fid}")
    async def del_project_file(pid: Id, fid: Id):
        core.forget_files("id=? AND project=?", fid, pid)
        core.emit("chats")
        return {}

    @app.post("/api/attach")
    async def attach(r: Request):
        """One file for the next message."""
        name = re.sub(r"[^\w.\- ()]", "_", unquote(r.headers.get("x-name", ""))).strip(". ")[-120:] or "file"
        d = core.home / "attached" / secrets.token_hex(8)
        d.mkdir(parents=True, mode=0o700)
        try:
            size = 0
            with open(d / name, "wb") as f:
                async for part in r.stream():
                    size += len(part)
                    if size > BIGGEST:
                        raise ValueError(f"{name} is larger than {BIGGEST // 1_000_000} MB.")
                    f.write(part)
        except BaseException:
            shutil.rmtree(d, ignore_errors=True)
            raise
        return await core.attach(d, name)

    @app.post("/api/found/{mid}")
    async def found(mid: Id, b: dict):
        """A file from "find my resume": attached to the next message."""
        if type(b.get("n")) is not int:
            raise ValueError("Which file?")
        return await core.take_found(mid, b["n"])

    @app.get("/api/attach/{fid}")
    async def attached(fid: Id):
        """A picture in the chat. Other files are never sent back, so nothing in them can run on this page."""
        row = db.one("SELECT path FROM attachments WHERE id=? AND kind='picture'", fid)
        if not row or not Path(row["path"]).exists():
            raise ValueError("That picture is gone.")
        return FileResponse(row["path"], media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})

    def to_say(mid: int) -> str:
        m = db.one("SELECT content FROM messages WHERE id=? AND role='assistant'", mid)
        if not m:
            raise ValueError("That answer is gone.")
        return m["content"]

    @app.get("/api/speak/{mid}")
    async def to_speak(mid: Id):
        """An answer in pieces, to be read aloud, and whether this computer has a voice for it."""
        text = to_say(mid)
        lang = aloud.language(text)
        return {"parts": aloud.parts(text), "lang": lang, "voice": bool(aloud.voice(lang))}

    @app.get("/api/speak/{mid}/{n}")
    async def speak(mid: Id, n: Id):
        text = to_say(mid)
        pieces = aloud.parts(text)
        if n >= len(pieces):
            raise ValueError("There is nothing more to read.")
        return Response(await aloud.speak(pieces[n], aloud.language(text)), media_type="audio/wav", headers={"Cache-Control": "no-store"})

    def in_file(mid: int, kind: str) -> tuple[str, bool]:
        """What goes into the file of an answer, and whether charts were asked for."""
        m = db.one("SELECT content, meta, chat_id FROM messages WHERE id=? AND role='assistant'", mid)
        if not m or kind not in make.KINDS:
            raise ValueError("That answer is gone.")
        meta = json.loads(m["meta"] or "{}")
        own = meta.get("file") or {}
        if own.get("chat"):  # the whole chat, up to where it was asked for
            return handles.transcript(own["name"].rpartition(".")[0], [x for x in core.messages(m["chat_id"]) if x["id"] < mid]), bool(meta.get("chart"))
        return m["content"] if own else make.only_the_text(m["content"]), bool(meta.get("chart"))

    @app.get("/api/files/{mid}/{kind}")
    async def as_file(mid: Id, kind: str):
        """An answer as a real file, made when it is asked for."""
        if kind == "ics":
            m = db.one("SELECT meta FROM messages WHERE id=? AND role='assistant'", mid)
            if not m or not (e := json.loads(m["meta"] or "{}").get("event")):
                raise ValueError("That entry is gone.")
            return Response(agenda.ics(e, f"{mid}-{int(e['at'])}"), media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(core.file_name(mid, kind))}", "Cache-Control": "no-store"})
        text, draw = in_file(mid, kind)
        data = await asyncio.to_thread(make.make, kind, text, draw)
        return Response(data, media_type=make.KINDS[kind][1], headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(core.file_name(mid, kind))}", "Cache-Control": "no-store"})

    @app.get("/api/look/{mid}/{kind}")
    async def look_inside(mid: Id, kind: str):
        """What a Word, Excel or CSV file holds, for a look at it before it is saved."""
        if kind not in ("docx", "xlsx", "csv"):
            raise ValueError("There is no preview for this kind of file.")
        text, draw = in_file(mid, kind)
        return await asyncio.to_thread(make.look, kind, text, draw)

    @app.get("/api/slides/{mid}")
    async def slides(mid: Id):
        """The slides of an answer, for a look at them before the file is saved."""
        m = db.one("SELECT content, meta FROM messages WHERE id=? AND role='assistant'", mid)
        if not m:
            raise ValueError("That answer is gone.")
        own = json.loads(m["meta"] or "{}").get("file")
        return await asyncio.to_thread(make.preview, m["content"] if own else make.only_the_text(m["content"]))

    @app.put("/api/messages/{mid}")
    async def edit(mid: Id, b: dict):
        """What the user changed in an answer by hand, or its first version again."""
        if b.get("first") is not True and not isinstance(b.get("content"), str):
            raise ValueError("Nothing to save.")
        return core.edit(mid, None if b.get("first") is True else b["content"])

    @app.post("/api/flash/{card}")
    async def flash_answer(card: Id, b: dict):
        """One flashcard, known or not. Says when it comes back."""
        if type(b.get("knew")) is not bool:
            raise ValueError("Did you know it?")
        when = Flash(db).answered(card, b["knew"])
        core.emit("home")
        return {"next": when}

    @app.post("/api/quiz/{mid}")
    async def quiz_given(mid: Id, b: dict):
        """What the user chose so far, so that it is still there after a reload."""
        m, given = db.one("SELECT meta FROM messages WHERE id=?", mid), b.get("given")
        meta = json.loads(m["meta"] or "{}") if m else {}
        if not (q := meta.get("quiz")) or not isinstance(given, list) or len(given) != len(q["items"]) or not all(g is None or type(g) is int and 0 <= g < 4 for g in given):
            raise ValueError("That quiz is gone.")
        db.run("UPDATE messages SET meta=? WHERE id=?", json.dumps({**meta, "quiz": {**q, "given": given}}), mid)
        return {}

    @app.get("/api/batch/{mid}")
    def several(mid: Id):
        """What each of several errands is doing."""
        m = db.one("SELECT meta FROM messages WHERE id=?", mid)
        if not m or not (rows := json.loads(m["meta"] or "{}").get("batch")):
            raise ValueError("That list is gone.")
        return core.batch_rows(rows)

    @app.delete("/api/attach/{fid}")
    async def unattach(fid: Id):
        core.forget_files("id=? AND chat_id IS NULL AND project IS NULL", fid)
        return {}

    @app.post("/api/stop/{cid}")
    async def stop(cid: Id):
        await core.stop(cid)
        return {}

    @app.post("/api/approvals/{aid}")
    async def decide(aid: Id, b: dict):
        if not core.decide(aid, b.get("answer", ""), b.get("amount")):
            raise ValueError("This question is no longer open.")
        return {}

    @app.post("/api/control")
    async def control(b: dict):
        if b.get("to") not in ("user", "agent"):
            raise ValueError("Unknown.")
        await core.control(b["to"])
        return {}

    # ---- what a page asks the person who is driving: a file, or yes and no
    given: list[str] = []

    @app.post("/api/page")
    async def page_answer(b: dict):
        v = b.get("answer")
        core.browser.answer(v[:2000] if isinstance(v, str) else True if v is True else None)
        given.clear()
        return {}

    @app.post("/api/files")
    async def files(r: Request):
        """One file for the page that is open. x-left: how many more of them follow."""
        if (core.browser.wants or {}).get("kind") != "file":
            raise ValueError("The page is not asking for a file any more.")
        name = re.sub(r"[^\w.\- ()]", "_", unquote(r.headers.get("x-name", ""))).strip(". ")[-120:] or "file"
        d = core.home / "uploads" / secrets.token_hex(6)
        d.mkdir(parents=True)
        size = 0
        with open(d / name, "wb") as f:
            async for part in r.stream():
                size += len(part)
                if size > 100_000_000:
                    raise ValueError("That file is larger than 100 MB.")
                f.write(part)
        given.append(str(d / name))
        if r.headers.get("x-left", "0") == "0":
            core.browser.answer(given[:])
            given.clear()
        return {}

    # ---- what happened
    @app.get("/api/runs")
    async def runs():
        return db.all("SELECT * FROM runs ORDER BY id DESC LIMIT 100")

    @app.get("/api/runs/{rid}")
    async def run_steps(rid: Id):
        return {"run": db.one("SELECT * FROM runs WHERE id=?", rid), "approvals": db.all("SELECT * FROM approvals WHERE run_id=? ORDER BY id", rid),
                "steps": [{**s, "data": json.loads(s["data"])} for s in db.all("SELECT * FROM steps WHERE run_id=? ORDER BY id", rid)]}

    @app.post("/api/runs/{rid}/rate")
    async def rate(rid: Id, b: dict):
        if "rating" not in b or isinstance(b["rating"], (list, dict)) or b["rating"] not in (1, -1, None):
            raise ValueError("Unknown rating.")
        db.run("UPDATE runs SET rating=? WHERE id=?", b["rating"], rid)
        if b["rating"] == -1 and (r := db.one("SELECT task FROM runs WHERE id=?", rid)):
            core.ways.forget(r["task"])
        return {}

    # ---- settings, keys and models
    @app.put("/api/settings")
    async def put_settings(b: dict):
        for k, v in b.items():
            check_setting(k, v)
        core.put_settings(b)
        if {"show_browser", "browser"} & set(b) and not core.run:
            await core.browser.stop()
        return settings()

    @app.put("/api/keys/{pid}")
    async def put_key(pid: str, b: dict):
        if pid not in PROVIDERS and not db.one("SELECT 1 FROM custom_providers WHERE id=?", pid):
            raise ValueError("Unknown provider.")
        core.keys.set(pid, str(b.get("key", "")))
        core.router.forget(pid)
        return {"hint": core.keys.hint(pid)}

    @app.delete("/api/keys/{pid}")
    async def del_key(pid: str):
        core.keys.delete(pid)
        core.router.forget(pid)
        db.run("DELETE FROM custom_providers WHERE id=?", pid)
        db.set("jobs", {j: c for j, c in db.get("jobs", {}).items() if c["provider"] != pid})
        db.set("backup", [c for c in db.get("backup", []) if c["provider"] != pid])
        return {}

    @app.post("/api/providers")
    async def add_provider(b: dict):
        pid = core.router.add_custom(str(b.get("label", "")), str(b.get("base_url", "")))
        if b.get("key"):
            core.keys.set(pid, str(b["key"]))
        return {"id": pid}

    @app.get("/api/providers/{pid}/models")
    async def models(pid: str):
        return await core.router.models(pid)

    @app.post("/api/providers/{pid}/suggest")
    async def suggest(pid: str):
        return {"model": await core.router.suggest(pid)}

    @app.post("/api/providers/{pid}/quicker")
    async def quicker(pid: str):
        m = await core.router.quicker(pid)
        core.emit("settings")
        return {"model": m}

    @app.post("/api/providers/{pid}/test")
    async def test(pid: str, b: dict):
        t = time.time()
        rep = await core.router.test(pid, str(b.get("model", "")))
        return {"text": rep.text.strip()[:100], "seconds": round(time.time() - t, 1)}

    @app.get("/api/usage")
    async def usage():
        return db.all("SELECT * FROM usage ORDER BY day DESC, input+output DESC LIMIT 200")

    # ---- memory and standing permissions
    @app.get("/api/memories")
    async def memories():
        return db.all("SELECT * FROM memories ORDER BY id DESC")

    @app.post("/api/memories")
    async def add_memory(b: dict):
        text = str(b.get("text", "")).strip()[:500]
        if not text:
            raise ValueError("Write something first.")
        return {"id": core.remember(text)}

    @app.put("/api/memories/{mid}")
    async def edit_memory(mid: Id, b: dict):
        text = str(b.get("text", "")).strip()[:500]
        if not text:
            raise ValueError("Write something first.")
        db.run("UPDATE memories SET text=? WHERE id=?", text, mid)
        return {}

    # ---- lessons: what the user wrote about a task that went badly
    @app.get("/api/ways")
    async def ways():
        return core.ways.all()

    @app.delete("/api/ways/{wid}")
    async def del_way(wid: Id):
        db.run("DELETE FROM ways WHERE id=?", wid)
        return {}

    @app.get("/api/lessons")
    async def lessons():
        return core.lessons.all()

    @app.post("/api/runs/{rid}/lesson")
    async def learn(rid: Id, b: dict):
        return core.lessons.learn(rid, b.get("text", ""), b.get("every") is True)

    @app.put("/api/lessons/{lid}")
    async def edit_lesson(lid: Id, b: dict):
        text = " ".join(str(b.get("text", "")).split())[:300]
        if len(text.split()) < 2:
            raise ValueError("Say in a few words what I should do differently.")
        db.run("UPDATE lessons SET text=? WHERE id=?", text, lid)
        return {}

    @app.delete("/api/lessons/{lid}")
    async def del_lesson(lid: Id):
        db.run("DELETE FROM lessons WHERE id=?", lid)
        return {}

    @app.delete("/api/memories/{mid}")
    async def del_memory(mid: Id):
        if r := db.one("SELECT text FROM memories WHERE id=?", mid):
            core.habits.dropped(r["text"])  # not noticed a second time
        db.run("DELETE FROM memories WHERE id=?", mid)
        return {}

    # ---- accounts and saved logins. Passwords go in, and never come out.
    @app.post("/api/accounts")
    async def add_account(b: dict):
        aid = core.accounts.add(str(b.get("name", "")))
        core.emit("settings")
        return {"id": aid}

    @app.put("/api/accounts/{aid}")
    async def put_account(aid: Id, b: dict):
        if not core.accounts.get(aid):
            raise ValueError("There is no such account.")
        if "name" in b:
            core.accounts.rename(aid, str(b["name"]))
        if b.get("main"):
            db.set("account", aid)
        core.emit("settings")
        return {}

    @app.delete("/api/accounts/{aid}")
    async def del_account(aid: Id):
        await core.remove_account(aid)
        core.emit("settings")
        return {}

    @app.post("/api/signin")
    async def signin(b: dict):
        await core.sign_in(str(b.get("address", "")), whole(b.get("account")))
        return {}

    @app.get("/api/logins")
    async def logins():
        return core.vault.all()

    @app.post("/api/logins")
    async def add_login(b: dict):
        who, pw = str(b.get("username", "")), str(b.get("password", ""))
        if b.get("use"):
            core.save_and_use(who, pw)
            return {}
        r = core.save_login(str(b.get("address", "")), who, pw, whole(b.get("account")))
        core.emit("settings")
        return r

    @app.get("/api/places")
    async def places():
        """Which account can get in where. No password, only names."""
        return core.vault.places()

    @app.delete("/api/places")
    async def del_place(account: int, host: str):
        db.run("DELETE FROM signed WHERE account=? AND host=?", account, host)
        return {}

    @app.post("/api/accounts/{aid}/signout")
    async def sign_out(aid: Id):
        await core.sign_out(aid)
        core.emit("settings")
        return {}

    @app.delete("/api/logins/{lid}")
    async def del_login(lid: Id):
        core.vault.delete(lid)
        return {}

    # ---- getting better
    @app.get("/api/improve")
    async def improve():
        i = core.improve
        return {"cards": i.all(), "now": i.now, "said": db.get("improve_said", ""), "looked": db.get("improve_looked"), "weak": i.weak_spots(), "history": i.history(), "trial": i.trial_there(), "model": core.router.at_home()[1]}

    @app.post("/api/improve/look")
    async def look():
        if why := core.improve.busy_with(tap=True):
            raise ValueError(why)
        core.improve.start(core.improve.look(), "Looking around…")
        return {}

    @app.post("/api/improve/stop")
    async def stop_improving():
        core.improve.stop()
        return {}

    @app.post("/api/improve/check")
    async def check_self():
        """The practice tasks with the model of this computer, as it is now."""
        i, m = core.improve, core.router.at_home()[1]
        if why := i.busy_with(tap=True) or ("" if i.trial_there() else "The practice tasks come with the source code of Errand. This copy has none."):
            raise ValueError(why)
        i.start(i.practise(m, f"Testing {m}"), f"Testing {m}")
        return {}

    @app.post("/api/improve/{iid}")
    async def idea(iid: Id, b: dict):
        i, do = core.improve, b.get("do")
        if do in ("later", "never", "wanted"):
            i.put_away(iid, do)
        elif do == "apply":
            i.apply(iid)
        elif do == "undo":
            i.undo(iid)
        elif do == "remove":
            await i.remove(iid)
        elif do == "test":
            c = i.one(iid)
            if c["kind"] not in ("jobs", "model") or c["status"] not in ("new", "worse", "undone"):
                raise ValueError("There is nothing to test here.")
            if why := i.busy_with(tap=True):
                raise ValueError(why)
            i.start(i.trial(iid), "Testing…", iid)
        else:
            raise ValueError("Unknown.")
        return {}

    # ---- the Home page
    @app.get("/api/home")
    async def home():
        return {"cards": core.panels.cards(), "panels": core.panels.all(wake=True)}

    @app.post("/api/panels")
    async def new_panel(b: dict):
        if b.get("message"):
            n = b["message"] if isinstance(b["message"], int) and 0 < b["message"] < 2**53 else 0
            m = db.one("SELECT chat_id FROM messages WHERE id=?", n)
            p, pinned = core.pinned(core.messages(m["chat_id"]), n) if m else (None, None)
            if not p:
                raise ValueError("This answer can't be put on the Home page.")
            return core.panels.add(p, pinned)
        t = str(b.get("text", ""))[:300]
        p = panels.read(t, country=home_country(), box=True) or panels.what(re.sub(r"^\W*(?:show|give)\s+me\s+", "", t, flags=re.I))
        if not p or p.get("pin"):
            raise ValueError("Write what it should show, for example: the weather in Pune.")
        return await core.panels.make(p, home_country())

    @app.get("/api/panels/{pid}")
    async def one_panel(pid: Id, whole: bool = False):
        return core.panels.one(pid, whole)

    @app.get("/api/panels/{pid}/csv")
    async def panel_csv(pid: Id):
        p = core.panels.app(pid)
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", p["title"]).strip(" .") or "Panel"
        return Response(mini.as_csv(core.panels.minis.plan(p), core.panels.minis.rows(pid)), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}.csv", "Cache-Control": "no-store"})

    @app.post("/api/panels/{pid}")
    async def panel(pid: Id, b: dict):
        do = b.get("do")
        if do == "refresh":
            core.panels.refresh(pid)
        elif do == "tick":
            core.panels.tick(pid, -1 if b.get("n") == -1 else 1)
        elif do == "first":
            core.panels.first(pid)
        elif do == "write":
            core.panels.minis.write(core.panels.app(pid), b.get("data"), str(b.get("day") or ""), b["row"] if isinstance(b.get("row"), int) and 0 < b["row"] < 2**53 else 0)
            core.emit("home")
        elif do == "drop":
            gone = core.panels.minis.drop(core.panels.app(pid), b["row"] if isinstance(b.get("row"), int) and 0 < b["row"] < 2**53 else 0)
            core.emit("home")
            return gone
        elif do == "change":
            await core.panels.change(pid, str(b.get("text") or ""), home_country())
        elif do == "ask":
            return {"chat": core.panels.ask(pid, str(b.get("text") or ""))}
        elif do == "every":
            core.panels.every(pid, {"hour": {"every": 3600, "at": None, "day": None}, "morning": {"every": 86400, "at": "08:00", "day": None}}.get(str(b.get("often"))))
        elif do == "delete":
            if chat := core.panels.row(pid)["chat"]:
                await core.stop(chat)
            core.panels.delete(pid)
            return {}
        else:
            raise ValueError("Unknown.")
        return core.panels.one(pid)

    @app.post("/api/items")
    async def items(b: dict):
        key, x = str(b.get("list", ""))[:40], str(b.get("x", "")).strip()[:300]
        if b.get("do") not in ("add", "drop") or not key or not x:
            raise ValueError("Write what to add.")
        if b["do"] == "drop":
            db.run("DELETE FROM items WHERE list=? AND text=?", key, x)
        else:
            lists.Lists(db).do({"do": "add", "list": key, "x": x})
        core.emit("home")
        return lists.Lists(db).items(key)

    @app.post("/api/remind")
    async def remind(b: dict):
        at = b.get("at")
        return {"chat": core.panels.remind(at if isinstance(at, (int, float)) else 0, str(b.get("text", "")))}

    @app.post("/api/cards")
    async def card(b: dict):
        core.panels.put_away(b.get("key", ""))
        return {}

    # ---- features that Errand wrote itself
    @app.get("/api/features")
    async def features():
        return core.builder.all()

    @app.post("/api/features/{fid}")
    async def feature(fid: Id, b: dict):
        do = b.get("do")
        if do in ("on", "off"):
            return core.builder.switch(fid, do == "on")
        if do == "delete":
            core.builder.delete(fid)
            return {}
        if do == "try":
            got = (await run_feature(core.builder.one(fid)["code"], [str(b.get("text", ""))]))[0]
            return {"said": got.get("said") or got.get("error") or "It has no answer to that."}
        raise ValueError("Unknown.")

    # ---- skills and loops
    @app.get("/api/skills")
    async def skills():
        return core.skills.all()

    @app.post("/api/skills")
    async def save_skill(b: dict):
        name = core.skills.save(str(b.get("text", "")))
        core.emit("settings")
        return {"name": name}

    @app.post("/api/skills/look")
    async def look_skills(b: dict):
        return await core.skills.look(str(b.get("link", ""))[:500])

    @app.post("/api/skills/add")
    async def add_skills(b: dict):
        names = core.skills.add([str(n) for n in b["names"]] if isinstance(b.get("names"), list) else [])
        core.emit("settings")
        return {"names": names}

    @app.put("/api/skills/{name}")
    async def put_skill(name: str, b: dict):
        core.skills.set_on(name, bool(b.get("on")))
        core.emit("settings")
        return {}

    @app.delete("/api/skills/{name}")
    async def del_skill(name: str):
        core.skills.delete(name)
        core.emit("settings")
        return {}

    @app.get("/api/loops")
    async def get_loops():
        return [{**x, "often": loops.in_words(x)} for x in db.all("SELECT * FROM loops ORDER BY active DESC, next")]

    @app.put("/api/loops/{lid}")
    async def put_loop(lid: Id, b: dict):
        x = db.one("SELECT * FROM loops WHERE id=?", lid)
        if not x:
            raise ValueError("This loop was deleted.")
        now = time.time()
        if b.get("now"):
            db.run("UPDATE loops SET next=?, active=1 WHERE id=?", now, lid)
        else:
            db.run("UPDATE loops SET active=?, next=? WHERE id=?", int(bool(b.get("active"))), max(x["next"], loops.following(x, now) if x["next"] < now else 0), lid)
        if x["until"]:
            db.run("UPDATE loops SET created=? WHERE id=?", now, lid)  # its thirty days begin again
        core.emit("loops")
        return {}

    @app.delete("/api/loops/{lid}")
    async def del_loop(lid: Id):
        db.run("DELETE FROM loops WHERE id=?", lid)
        core.emit("loops")
        return {}

    @app.get("/api/allowed")
    async def allowed():
        return db.all("SELECT * FROM allowed ORDER BY site")

    @app.delete("/api/allowed")
    async def del_allowed(site: str, kind: str):
        db.run("DELETE FROM allowed WHERE site=? AND kind=?", site, kind)
        return {}

    @app.get("/api/gpu")
    async def gpu_state():
        u = await gpu.usage()
        try:
            loaded = [m["name"] for m in await core.router.ollama.loaded()]
        except ModelError:
            loaded = None
        return {"used": u and u[0], "total": u and u[1], "loaded": loaded, "ollama": loaded is not None}

    @app.post("/api/gpu/free")
    async def gpu_free():
        return {"unloaded": await core.free_gpu()}

    # ---- live connections
    @app.websocket("/ws")
    async def events(ws: WebSocket):
        await ws.accept()
        q: asyncio.Queue = asyncio.Queue()
        core.clients.add(q)

        async def pump():
            while True:
                await ws.send_text(json.dumps(await q.get()))
        t = asyncio.create_task(pump())
        try:
            while True:
                await ws.receive_text()
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            t.cancel()
            core.clients.discard(q)

    @app.websocket("/live")
    async def live(ws: WebSocket):
        await ws.accept()
        new, frame = asyncio.Event(), {}

        async def cb(data: bytes) -> None:  # a slow screen only gets the newest picture
            frame["data"] = data
            new.set()

        async def pump():
            while True:
                await new.wait()
                new.clear()
                await ws.send_bytes(frame["data"])
        t = asyncio.create_task(pump())
        try:
            await core.browser.watch(cb)
            while True:
                m = json.loads(await ws.receive_text())
                if isinstance(m, dict):
                    await core.browser.user_input(m)
        except (WebSocketDisconnect, RuntimeError, ValueError):
            pass
        finally:
            t.cancel()
            core.browser.unwatch(cb)

    if STATIC.is_dir():
        app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app
