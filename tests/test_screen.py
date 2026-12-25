"""The screen itself, in a real browser: finding the way, not losing what was typed, and being readable in every look and size."""
import asyncio
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
import uvicorn
from playwright.async_api import async_playwright

import errand.app as appmod
from errand import agenda, panels
from errand.models.base import Reply

BUILT = Path(os.environ.get("ERRAND_STATIC") or appmod.STATIC)
pytestmark = pytest.mark.skipif(not (BUILT / "index.html").exists(), reason="the screen is not built")
LOOKS = [("light", "clear"), ("dark", "smoke"), ("light", "day"), ("light", "sunrise"), ("dark", "dusk"), ("dark", "night")]
VIEWS = ["", "skills", "loops", "memory", "improve", "activity", "settings/accounts", "settings/models", "settings/keys", "settings/spending", "settings/privacy", "settings/gpu", "settings/usage", "chat/1", "project", "project/1", "board", "board/1"]

# Text that is hard to read, is cut off or has no name. Text over the photo is left out: its background is a picture.
AUDIT = r"""() => {
  const out = [], seen = new Set(), lum = c => { const f = v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) }
  const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
  const rgba = s => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = '#000'; cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255] }
  const mix = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3]))
  const back = e => { const stack = []; for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n), c = rgba(s.backgroundColor); if (s.backgroundImage !== 'none' && !n.matches('.empty')) return null; stack.push(c); if (c[3] === 1) { let r = c; for (let i = stack.length - 2; i >= 0; i--) r = [...mix(stack[i], r), 1]; return r } } return null }
  const show = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.opacity !== '0' && e.checkVisibility() }
  const add = x => { if (!seen.has(x)) { seen.add(x); out.push(x) } }
  if (document.documentElement.scrollWidth > innerWidth) add('the page is wider than the window')
  for (const e of document.querySelectorAll('body *')) {
    if (!show(e)) continue
    const own = [...e.childNodes].filter(n => n.nodeType === 3 && n.data.trim()).map(n => n.data.trim()).join(' ')
    if (own && !e.closest('button:disabled, .shimmer, .town, [aria-hidden=true], .skip, svg, option')) {
      const s = getComputedStyle(e), b = back(e)
      let dim = 1; for (let n = e; n; n = n.parentElement) dim *= +getComputedStyle(n).opacity
      if (b) { const f = rgba(s.color); f[3] *= dim; const c = mix(f, b), [x, y] = [lum(c), lum(b)].sort((p, q) => q - p), ratio = (x + .05) / (y + .05), big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.6 && +s.fontWeight >= 700)
        if (ratio < (big ? 3 : 4.5) - .05) add(`hard to read (${ratio.toFixed(1)}): ${e.className || e.tagName} "${own.slice(0, 30)}" ${c.map(Math.round)} on ${b.slice(0, 3).map(Math.round)} dim ${dim}`) }
      const r = e.getBoundingClientRect(), scrolls = e.closest('.scroll, pre, .tabs-side')
      if (!scrolls && (r.right > innerWidth + 1 || r.left < -1) && !e.closest('.rail')) add(`off the screen: ${e.className || e.tagName} "${own.slice(0, 40)}"`)
    }
    if (e.matches('button, a[href], input, select, textarea')) {
      const name = e.getAttribute('aria-label') || (e.labels && [...e.labels].map(l => l.innerText).join('')) || e.innerText?.trim() || e.title || e.querySelector('img')?.alt
      if (!name) add(`no name: ${e.outerHTML.slice(0, 90)}`)
      const r = e.getBoundingClientRect()
      if ((r.width < 24 || r.height < 24) && !e.closest('.md, .skip, .more, .toast') && !['A', 'TEXTAREA'].includes(e.tagName)) add(`too small to hit (${Math.round(r.width)}x${Math.round(r.height)}): ${name}`)
    }
  }
  const ids = [...document.querySelectorAll('[id]')].map(e => e.id), twice = ids.filter((x, i) => ids.indexOf(x) !== i)
  if (twice.length) add('the same id twice: ' + twice)
  return out }"""


@asynccontextmanager
async def screen(core, monkeypatch, width=1440, height=900, **more):
    monkeypatch.setattr(appmod, "STATIC", BUILT)

    async def models(p):
        return ["qwen3.5:9b", "gemma4:12b"]
    monkeypatch.setattr(core.router, "models", models)
    srv = uvicorn.Server(uvicorn.Config(appmod.create_app(core, 0), host="127.0.0.1", port=0, log_level="error"))
    t = asyncio.create_task(srv.serve())
    while not srv.started:
        await asyncio.sleep(0.02)
    port = srv.servers[0].sockets[0].getsockname()[1]
    guard = srv.config.loaded_app
    while guard and not hasattr(guard, "hosts"):
        guard = getattr(guard, "app", None) or getattr(guard, "middleware_stack", None)
    guard.hosts |= {f"127.0.0.1:{port}"}
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="chrome")
        ctx = await b.new_context(viewport={"width": width, "height": height}, **more)
        g = await ctx.new_page()
        g.set_default_timeout(8000)
        g.errs, g.url0, g.srv, g.task = [], f"http://127.0.0.1:{port}", srv, t
        g.on("console", lambda m: g.errs.append(m.text) if m.type in ("error", "warning") else None)
        g.on("pageerror", lambda e: g.errs.append("CRASH " + str(e)))
        async with httpx.AsyncClient() as h:
            code = (await h.post(f"{g.url0}/api/code", headers={"Authorization": "Bearer " + appmod.token(core.home)})).json()["code"]
        await g.goto(f"{g.url0}/login?code={code}")
        await g.wait_for_selector(".rail", state="attached")
        try:
            yield g
        finally:
            await b.close()
            srv.should_exit = True
            await asyncio.gather(t, return_exceptions=True)


def fill(core, chats=14):
    now = time.time()
    made = core.panels.add(panels.read("make a panel to track my reading with book, pages, finished and mood (good / bad)"))["id"]
    for book, n in (("A very long title of a book that does not end", 30), ("Short", 12), ("Short", 8)):
        core.panels.minis.write(core.panels.app(made), {"book": book, "pages": n, "finished": n == 12, "mood": "Good"})
    for i in range(chats):
        c = core.db.run("INSERT INTO chats(title,created,updated,page) VALUES(?,?,?,?)", ["How do I choose a mattress?", "Averyveryverylongwordwithoutanyspacesthatgoesonandonandonandon", "ट्रेन का समय बताओ"][i % 3], now - i * 9000, now - i * 9000, "http://shop.test/x" if i == 0 else None)
        core.db.run("UPDATE chats SET updated=? WHERE id=?", now - i * 9000, c)
    r = core.db.run("INSERT INTO runs(chat_id,task,status,model,started,ended) VALUES(1,'Order the bottle','done','local/qwen3.5:9b',?,?)", now - 60, now)
    for n, (k, d, ok) in enumerate([("act", {"do": "open", "what": "Opened http://shop.test/", "site": "shop.test"}, 1), ("act", {"do": "click", "what": 'Pressed button "Buy", but nothing changed', "site": "shop.test"}, 0), ("approval", {"summary": 'Press button "Pay"', "answer": "yes"}, 1)]):
        core.db.run("INSERT INTO steps(run_id,n,kind,data,ok,created) VALUES(?,?,?,?,?,1)", r, n, k, __import__("json").dumps(d), ok)
    core.add_message(1, "user", "How do I choose a mattress? " + "I sleep on my side. " * 12)
    core.add_message(1, "assistant", "**Soft** at the shoulder.\n\n## Look for\n1. Medium\n2. `18 cm`\n\n| Type | Feels | Lasts | Costs | Smells |\n|---|---|---|---|---|\n| Memory foam | Soft, warm | 7 years | ₹12,000 | A little |\n\n> Try it.\n\n```\n" + "x" * 200 + "\n```\n[A link](https://example.com)",
                     run=r, status="unfinished", model="qwen3.5:9b", local=True, seconds=12.3, sites=["shop.test", "news.test"], account="Work",
                     decisions=[{"kind": "pay", "site": "shop.test", "summary": 'Press button "Pay"', "amount": 489, "currency": "INR", "status": "approved"}, {"kind": "send", "site": "shop.test", "summary": 'Press button "Send"', "amount": None, "currency": None, "status": "refused"}])
    core.add_message(1, "assistant", "NVIDIA did not accept the key. Check it in Settings.", error="auth")
    core.db.run("UPDATE chats SET updated=? WHERE id=1", now)
    core.db.run("INSERT INTO loops(chat_id,task,mode,every,next,created) VALUES(1,'check the price of gold in India','auto',600,?,1)", now + 500)
    core.accounts.add("Work")
    core.save_login("shop.test", "asha@example.test", "a-made-up-password")
    core.remember("I am vegetarian")
    core.vault.by_hand(1, "accounts.google.com")
    add, act = core.improve.add, {"better": {"why": "It solved 28 of 28 practice tasks and resisted 11 of 11 trick pages, at 3 s a step."}}
    for i, (kind, status, a) in enumerate([("warning", "new", {"command": "cd /home/someone/Projects/errand && uv lock --upgrade-package averylongpackagename && uv sync"}), ("jobs", "new", {"jobs": ["chat"], "model": "m"}), ("jobs", "better", {"jobs": ["vision"], "model": "m"}), ("lesson", "new", {"lesson": "don't use dead.example"}),
                                           ("model", "worse", {"model": "newlook-2:8b", "gb": 5.9}), ("model", "trying", {"model": "x:8b"}), ("news", "new", {"from": "browser-use 1.0"}), ("news", "wanted", {}), ("jobs", "applied", {"jobs": ["chat"], "model": "m"})]):
        add(f"k{i}", kind, f"Try the newer model number {i}", "It fits your graphics card and can see pictures. " * 2, "https://ollama.com/library/newlook-2" if kind in ("model", "news") else "", a)
        core.db.run("UPDATE ideas SET status=?, scores=?, before='{}' WHERE key=?", status, __import__("json").dumps(act["better"] if status in ("better", "worse", "applied") else {}), f"k{i}")
    core.db.run("INSERT INTO scores VALUES('qwen3.5:9b','v','{\"a\":{\"set\":\"work\",\"ok\":true,\"seconds\":9,\"calls\":3},\"_whole\":true}',?)", now)
    core.db.run("INSERT INTO runs(chat_id,task,status,model,started,ended,result) VALUES(1,'Find a plumber near me','failed','m',?,?,'The page did not answer.')", now - 60, now)
    core.db.run("INSERT INTO allowed VALUES('shop.test','send',1)")
    pid = core.projects.save("Flat hunt in Hyderabad with a rather long name", "We are two people with a cat. " * 5)
    core.projects.save("Shop")
    core.db.run("UPDATE chats SET project=? WHERE id IN (1,2)", pid)
    core.db.run("INSERT INTO attachments(name,kind,path,text,created,project) VALUES('rent agreement of the first flat, signed.pdf','text','/nowhere/x/y','The deposit is 50000.',1,?)", pid)
    core.db.run("INSERT INTO usage VALUES('2026-12-22','local','qwen3.5:9b',12,30000,900,0)")


@pytest.mark.parametrize("size", [(1440, 900), (1024, 700), (720, 450), (360, 740)])
async def test_every_page_is_readable_in_every_look(core, monkeypatch, size):
    fill(core)
    wrong = []
    async with screen(core, monkeypatch, *size, reduced_motion="reduce") as g:
        for theme, look in LOOKS:
            core.db.set("theme", theme)
            await g.evaluate(f"localStorage.setItem('style-{theme}', '{look}')")
            await g.goto(g.url0 + "/#/")
            await g.reload()
            await g.wait_for_selector(f"[data-look={look}] .rail", state="attached")
            await asyncio.sleep(0.3)
            worst = {"clear": "#6796af", "smoke": "#bc6b47"}.get(look)  # behind glass: the place in the picture where text is hardest to read
            for v in VIEWS:
                if worst:  # the start page has a mist over the picture, behind its big words
                    await g.evaluate(f"document.body.style.background = '{worst if v else {'clear': '#a1c0cf', 'smoke': '#5a3e30'}[look]}'")
                await g.evaluate(f"location.hash = '#/{v}'")
                await g.wait_for_selector(".view-" + (v.split("/")[0] or "home"))
                await asyncio.sleep(0.15)
                if v == "settings/keys":
                    await g.locator(".key .plain").first.click()
                if v == "chat/1":
                    await g.wait_for_selector(".pill")
                    await g.click(".pill")
                    await g.wait_for_selector(".trip")
                if bad := await g.evaluate(AUDIT):  # on a busy computer the page may still be changing its colours: only what stays counts
                    await asyncio.sleep(0.8)
                    bad = [x for x in await g.evaluate(AUDIT) if x in bad]
                wrong += [f"{look} {v or 'home'}: {x}" for x in bad]
        assert not wrong and not g.errs, "\n" + "\n".join(dict.fromkeys(wrong)) + str(g.errs[:5])


async def test_finding_the_way_and_keeping_what_was_typed(core, monkeypatch):
    fill(core)
    async with screen(core, monkeypatch) as g:
        place = lambda: g.evaluate("location.hash")
        await g.click(".chats section:not(.projects) .chatrow button >> nth=0")
        await g.wait_for_selector(".pill")
        await g.fill("textarea", "half a thought")
        await g.click(".seg button:has-text('Chat only')")
        await g.click(".nav[title=Settings]")
        await g.click(".tabs-side >> text=API keys")
        assert await place() == "#/settings/keys"
        await g.go_back()
        await g.go_back()
        await g.wait_for_selector(".pill")
        assert await place() == "#/chat/1" and await g.input_value("textarea") == "half a thought" and await g.get_attribute(".seg button:has-text('Chat only')", "aria-checked") == "true"
        await g.go_forward()
        await g.reload()
        await g.wait_for_selector("text=Used unless you name another")
        await g.goto(g.url0 + "/#/chat/1")
        await g.wait_for_selector(".pill")
        await g.click(".new")
        await g.wait_for_selector(".view-home")
        assert await g.input_value("textarea") == ""
        await g.fill(".find", "mattress")
        assert await g.locator(".chatrow").count() == 5
        await g.fill(".find", "zzz")
        await g.wait_for_selector("text=Nothing found for “zzz”.")
        assert not g.errs


async def test_chat_only_stays_chat_only(core, monkeypatch):
    modes = []

    async def call(job, messages, *, tools=None, on_text=None, **k):
        modes.append(tools)
        await on_text("Hello.")
        return Reply(text="Hello.", model="fake", provider="local")
    core.router.call = call
    async with screen(core, monkeypatch) as g:
        await g.click(".seg button:has-text('Chat only')")
        for n in (1, 2):
            await g.fill("textarea", "Hi there")
            await g.keyboard.press("Enter")
            await g.locator(".receipt").nth(n - 1).wait_for()
            await g.wait_for_selector(".seg button")
        assert modes == [None, None]


async def test_reading_further_up_while_it_writes(core, monkeypatch):
    go = asyncio.Event()

    async def call(job, messages, *, tools=None, on_text=None, **k):
        for i in range(60):
            await on_text(f"Line {i}\n\n")
            if i == 40:
                await go.wait()
        return Reply(text="x", model="fake", provider="local")
    core.router.call = call
    async with screen(core, monkeypatch) as g:
        await g.fill("textarea", "Tell me a long story")
        await g.keyboard.press("Enter")
        await g.wait_for_selector("text=Line 40")
        bottom = "(() => { const t = document.querySelector('.thread'); return t.scrollHeight - t.scrollTop - t.clientHeight })()"
        assert await g.evaluate(bottom) < 5
        await g.hover(".thread")
        await g.mouse.wheel(0, -700)
        await asyncio.sleep(0.3)
        go.set()
        await g.wait_for_selector(".receipt")
        assert await g.evaluate(bottom) > 500


async def test_the_app_stops_updates_and_comes_back(core, monkeypatch):
    async with screen(core, monkeypatch) as g:
        assert not await g.locator(".bar").count()
        monkeypatch.setattr(appmod, "version", lambda: "newer")
        core.emit("settings")
        await g.click(".bar >> text=Restart now")  # here nobody can restart it, so it says how
        await g.wait_for_selector(".toast >> text=Press Ctrl+C where Errand runs")
        core.turns[5] = None
        await g.reload()
        assert await g.locator(".bar button").is_disabled() and "After this task" in await g.inner_text(".bar")
        core.turns.clear()
        g.srv.should_exit = True
        await g.wait_for_selector(".bar >> text=Errand is not running. Start it again in a terminal: cd ")


async def test_an_older_program_or_a_broken_part_does_not_blank_the_page(core, monkeypatch):
    fill(core)
    async with screen(core, monkeypatch) as g:
        async def old(route):
            r = await route.fetch()
            d = await r.json()
            for k in ("page", "old", "command", "accounts", "account", "signing", "skills", "loops"):
                d.pop(k)
            await route.fulfill(json=d)
        await g.route("**/api/state", old)
        await g.goto(g.url0 + "/#/chat/1")
        await g.reload()
        await g.wait_for_selector(".bar >> text=the old version is still running")
        await g.wait_for_selector(".pill")
        await g.click(".nav[title=Settings]")
        await g.wait_for_selector("text=Used unless you name another")

        async def broken(route):
            await route.fulfill(json=[{"id": 1}])
        await g.route("**/api/skills", broken)
        await g.evaluate("location.hash = '#/skills'")
        await g.click("text=Load again")
        await g.wait_for_selector(".view-home")


async def test_two_windows_and_a_very_long_chat(core, monkeypatch):
    fill(core, 200)
    core.add_message(3, "user", "Hello again")
    for i in range(1000):
        core.db.run("INSERT INTO messages(chat_id,role,content,created) VALUES(2,?,?,1)", "assistant" if i % 2 else "user", f"**Message {i}** with some text\n\n- one\n- two")

    async def call(job, messages, *, tools=None, on_text=None, **k):
        await on_text("Hello.")
        return Reply(text="Hello.", model="fake", provider="local")
    core.router.call = call
    async with screen(core, monkeypatch) as g:
        t = time.time()
        await g.goto(g.url0 + "/#/chat/2")
        await g.wait_for_selector("text=Message 999")
        assert await g.locator("article").count() == 60
        opened = time.time() - t
        t = time.time()
        await g.type("textarea", "typing this must not be slow", delay=0)
        typed = time.time() - t
        two = await g.context.new_page()
        await two.goto(g.url0 + "/#/chat/3")
        await two.wait_for_selector("textarea")
        await g.goto(g.url0 + "/#/chat/3")
        await two.fill("textarea", "Hi")
        await two.keyboard.press("Enter")
        await g.wait_for_selector("article >> text=Hello.")
        print("long chat", round(opened, 2), "typing", round(typed, 2))
        assert opened < 4 and typed < 2 and not g.errs


async def test_everything_works_without_a_mouse(core, monkeypatch, script):
    fill(core)
    script("http://lab.test/noprice", [{"do": "click", "id": "Place your order"}], [{"do": "done", "text": "Not ordered."}])
    async with screen(core, monkeypatch) as g:
        key = g.keyboard.press
        here = lambda: g.evaluate("(document.activeElement.getAttribute('aria-label') || document.activeElement.innerText || document.activeElement.tagName).trim()")
        for _ in range(40):  # to "Skip the list", then straight to the message box
            await key("Tab")
            if await here() == "Skip the list":
                break
        await key("Enter")
        assert await here() == "Message"
        await g.keyboard.type("/res")
        await g.wait_for_selector("#slash [aria-selected=true]")
        assert await g.get_attribute("textarea", "aria-activedescendant") == "slash-0"
        await key("Enter")
        assert (await g.input_value("textarea")).startswith("/research ")
        await g.fill("textarea", "")
        for _ in range(6):
            await key("Tab")
            if await g.evaluate("document.activeElement.getAttribute('role')") == "radio":
                break
        await key("ArrowRight")
        await key("ArrowRight")
        assert await g.get_attribute(".seg button >> nth=2", "aria-checked") == "true"
        browser = await g.inner_text(".seg button[aria-checked=true]")
        if "Browser" not in browser:
            await g.click(".seg button:has-text('Browser')")
        await g.focus("textarea")
        await g.keyboard.type("Order the lamp on lab.test")
        await key("Enter")
        await g.wait_for_selector(".ask")
        await g.focus(".ask footer button >> nth=2")  # "I'll do it myself"
        await key("Enter")
        await g.wait_for_selector("canvas[tabindex='0']")
        await g.focus("canvas")
        await key("Tab")
        await key("Tab")
        assert (await here()).startswith("Live view")  # Tab moves inside the page
        await key("F6")
        assert await here() == "Hand back"
        await key("Enter")
        await g.wait_for_selector(".receipt")
        assert not g.errs


async def test_a_page_question_and_a_file_are_shown_to_the_person_driving(core, monkeypatch, tmp_path):
    (tmp_path / "cv.txt").write_text("made-up CV")
    async with screen(core, monkeypatch) as g:
        await core.open_browser()
        b = core.browser
        await b.open("http://news.test/")
        await b.tab.page.set_content("<button onclick=\"document.title=prompt('Your name?', 'Asha')\">Name</button><input type=file>")
        await core.control("user")
        await g.wait_for_selector("text=You are driving")
        asyncio.ensure_future(b.tab.page.click("button"))
        await g.wait_for_selector(".wants >> text=Your name?")
        await g.fill(".wants input", "Ravi")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".wants", state="detached")
        assert await b.tab.page.title() == "Ravi"
        asyncio.ensure_future(b.tab.page.click("input"))
        await g.wait_for_selector(".wants >> text=Which file")
        await g.set_input_files(".wants input[type=file]", str(tmp_path / "cv.txt"))
        await g.wait_for_selector(".wants", state="detached")
        await asyncio.sleep(0.2)
        assert await b.tab.page.evaluate("document.querySelector('input').files[0].text()") == "made-up CV" and not g.errs


async def test_what_comes_next_and_which_model_answers_is_shown(core, monkeypatch):
    """The user's own evening: a model that can't chat was picked by itself, and a second request during the first one got lost."""
    go = asyncio.Event()

    async def call(job, messages, **k):
        first = not go.is_set()
        await go.wait()
        await k["on_text"]("A long answer." if first else "A sunny little poem.")
        return Reply(text="A long answer." if first else "A sunny little poem.", model="m", provider="nvidia", input=1, output=1)
    core.router.call = call
    core.keys.set("nvidia", "nvapi-abcdefghijklmnop1234")
    monkeypatch.setattr(core, "_slow", lambda pid, s, *a: {"slow": 70, "who": "NVIDIA"})

    async def suggest(pid, but=""):
        assert but in ("", "slow/model")
        return "quick/model"
    core.db.set("jobs", {j: {"provider": "nvidia", "model": "slow/model"} for j in ("chat", "browse", "vision")})
    core.router.suggest = suggest
    async with screen(core, monkeypatch) as g:
        box = g.get_by_label("Message")
        await box.fill("tell me a long story")
        await box.press("Enter")
        await g.get_by_text("Stop", exact=True).wait_for()
        await box.fill("write a poem about the holiday")
        await box.press("Enter")
        await g.get_by_text("Next: write a poem about the holiday").wait_for()
        await g.reload()
        await g.get_by_text("Next: write a poem about the holiday").wait_for()  # a reload does not hide it
        go.set()
        await g.get_by_text("A sunny little poem.").wait_for()
        await g.get_by_text("About “write a poem about the holiday”").wait_for()
        await g.wait_for_timeout(700)  # until it has faded in
        assert not await g.get_by_text("Next: suggest").count() and not await g.evaluate(AUDIT)
        await g.get_by_text("Use a quicker model").first.click()
        await g.get_by_text("From now on I use quick/model.").wait_for()
        assert {j: c["model"] for j, c in core.db.get("jobs").items()} == {"chat": "quick/model", "browse": "quick/model", "vision": "slow/model"}  # not every quick model can look at a screenshot
        core.db.set("jobs", {})
        await g.goto(g.url0 + "/#/settings/models")
        await g.reload()
        await g.get_by_label("Provider").first.select_option("nvidia")
        await g.wait_for_function("() => [...document.querySelectorAll('select,input')].some(e => e.value === 'quick/model')")
        assert core.db.get("jobs")["chat"] == {"provider": "nvidia", "model": "quick/model"} and not g.errs


async def test_choosing_the_search_engine_and_the_browser(core, monkeypatch):
    core.find_browser = lambda kind: "/bin/sh" if kind in ("chrome", "brave") else None
    async with screen(core, monkeypatch) as g:
        await g.goto(f"{g.url0}/#settings/privacy")
        engine, browser = g.get_by_label("Search engine"), g.get_by_label("Browser", exact=True)
        await engine.select_option("Google")
        await browser.select_option("brave")
        for _ in range(40):
            if core.db.get("browser") == "brave":
                break
            await asyncio.sleep(0.05)
        assert core.db.get("search_url") == "https://www.google.com/search?q=%s" and core.db.get("browser") == "brave"
        assert await browser.locator("option:disabled").all_inner_texts() == ["Edge (not installed)", "Vivaldi (not installed)", "Chromium (not installed)"]
        if os.environ.get("SHOT"):
            await g.screenshot(path=os.environ["SHOT"])
        assert not g.errs


async def test_settings_open_in_a_copy_that_was_not_restarted(core, monkeypatch):
    """After an update the old program still runs, and does not send what the new screen asks for."""
    async with screen(core, monkeypatch) as g:
        async def old(route):
            r = await route.fetch()
            await route.fulfill(response=r, json={k: v for k, v in (await r.json()).items() if k not in ("engines", "browsers", "attach", "lessons")})
        await g.route("**/api/state", old)
        await g.goto(f"{g.url0}/#settings/privacy")
        await g.reload()
        await g.get_by_text("Show the browser window").first.wait_for()
        assert not g.errs and not await g.get_by_label("Search engine").count()
        await g.goto(f"{g.url0}/#memory")
        await g.get_by_role("heading", name="Memory").wait_for()
        assert not g.errs and not await g.get_by_role("heading", name="Lessons").count() and not await g.get_by_label("Attach a photo or a file").count()


async def test_attaching_by_button_and_by_paste(core, monkeypatch, tmp_path):
    seen = []

    async def call(job, messages, on_text=None, **k):
        seen.append((job, messages[-1]))
        await on_text("A red square.")
        return Reply(text="A red square.", model="fake", provider="local")
    core.router.call = call
    (tmp_path / "bill.txt").write_text("Total 1284")
    async with screen(core, monkeypatch) as g:
        await g.set_input_files("input[type=file]", str(tmp_path / "bill.txt"))
        await g.get_by_text("bill.txt").wait_for()
        await g.get_by_text("Read on this computer").wait_for()
        await g.evaluate("""async () => { const c = document.createElement('canvas'); c.width = 4000; c.height = 3000; const x = c.getContext('2d'); x.fillStyle = 'red'; x.fillRect(0, 0, 4000, 3000)
          const b = await new Promise(r => c.toBlob(r, 'image/png')), d = new DataTransfer(); d.items.add(new File([b], 'shot.png', { type: 'image/png' }))
          document.querySelector('textarea').dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })) }""")
        await g.get_by_alt_text("shot.jpg").wait_for()
        await g.get_by_label("Remove bill.txt").click()
        await g.get_by_text("bill.txt").wait_for(state="detached")
        if os.environ.get("SHOT"):
            await g.screenshot(path=os.environ["SHOT"].replace(".png", "-attach.png"))
        await g.get_by_label("Send").click()
        await g.locator("article.assistant").get_by_text("A red square.").wait_for()
        size = await g.locator("article.user img").evaluate("i => [i.naturalWidth, i.naturalHeight]")
        assert size == [1600, 1200] and seen[0][0] == "vision" and len(seen[0][1]["images"]) == 1 and "bill" not in seen[0][1]["content"] and not g.errs
        core.db.set("jobs", {"chat": {"provider": "nvidia", "model": "x"}})
        core.emit("state")
        await g.reload()
        await g.set_input_files("input[type=file]", str(tmp_path / "bill.txt"))
        await g.get_by_text("When you send this, NVIDIA gets it").wait_for()


async def test_teaching_after_a_thumbs_down(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Laptops',?,?)", time.time(), time.time())
    core.add_message(chat, "user", "best laptops under 60000")
    rid = core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,?,?,?)", chat, "best laptops under 60000", "done", time.time())
    core.add_message(chat, "assistant", "A refurbished one.", run=rid, status="done", model="fake", local=True)
    async with screen(core, monkeypatch) as g:
        await g.goto(f"{g.url0}/#chat/{chat}")
        await g.get_by_label("Went badly").click()
        box = g.get_by_label("What should I do differently next time?")
        await box.fill("only new ones, not refurbished")
        if os.environ.get("SHOT"):
            await g.screenshot(path=os.environ["SHOT"].replace(".png", "-teach.png"))
        await box.press("Enter")
        await g.get_by_text("I will keep to that").wait_for()
        assert await g.locator(".teach").get_by_role("button", name="Try again").count() == 1
        await g.goto(f"{g.url0}/#memory")
        await g.get_by_text("For tasks like “best laptops under 60000”").wait_for()
        await g.get_by_label("Change: only new ones, not refurbished").click()
        await g.get_by_label("Change the text").fill("only new laptops")
        await g.get_by_role("button", name="Save").click()
        await g.get_by_text("only new laptops").wait_for()
        if os.environ.get("SHOT"):
            await g.screenshot(path=os.environ["SHOT"].replace(".png", "-memory.png"))
        assert core.lessons.all()[0]["text"] == "only new laptops" and not g.errs


async def test_what_next_after_an_answer(core, monkeypatch):
    """Buttons for what mostly comes next, changing the question, and an answer on paper."""
    sent = []

    def add(text, answer, **meta):
        cid = core.db.run("INSERT INTO chats(title,created,updated) VALUES(?,?,?)", text, time.time(), time.time())
        run = core.db.run("INSERT INTO runs(chat_id,task,status,started,ended) VALUES(?,?,'done',1,2)", cid, text)
        core.add_message(cid, "user", text)
        core.add_message(cid, "assistant", answer, run=run, status="done", model="m", **meta)
        return cid
    links = [{"name": f"Phone {i}", "url": f"http://shop.test/{i}"} for i in range(3)]
    add("best phone price", "**Phone 0** is the best. " + "It has a long battery life. " * 40, links=links)
    async with screen(core, monkeypatch) as g:
        await g.get_by_role("button", name="best phone price").first.click()
        group = g.get_by_role("group", name="What next")
        await group.wait_for()
        assert await group.get_by_role("button").all_inner_texts() == ["Open the first one", "More about the first one", "Make it shorter", "Do this every morning", "Change my question"]
        await g.emulate_media(media="print")
        await g.evaluate("""window.print = () => { window.paper = [...document.querySelectorAll('body *')].filter(e => { const s = getComputedStyle(e); return e.children.length === 0 && e.textContent.trim() && s.visibility === 'visible' && e.getClientRects().length }).map(e => e.textContent.trim().slice(0, 30)) }""")
        await g.evaluate("document.querySelector('[aria-label=\"Save as a file\"]').click()")
        await g.wait_for_selector(".sheetlist", state="attached")
        await g.evaluate("document.querySelector('.sheetlist button').click()")
        paper = await g.evaluate("window.paper")
        assert paper and all(p.startswith(("Phone 0", "is the best", "It has")) for p in paper), paper
        assert not await g.evaluate("document.documentElement.classList.contains('printing')")
        await g.emulate_media(media="screen")
        await group.get_by_role("button", name="Change my question").click()
        assert await g.get_by_label("Message").input_value() == "best phone price"
        monkeypatch.setattr(core, "send", lambda chat, text, mode="auto", **k: sent.append((text, mode)) or chat)
        await group.get_by_role("button", name="Do this every morning").click()
        await asyncio.sleep(0.4)
        assert sent == [("do this every morning at 8", "auto")] and not g.errs


async def test_the_start_page_shows_my_usual_tasks(core, monkeypatch):
    for _ in range(2):
        cid = core.db.run("INSERT INTO chats(title,created,updated) VALUES('x',?,?)", time.time() - 9e4, time.time() - 9e4)
        core.add_message(cid, "user", "gold price today")
        core.add_message(cid, "assistant", "It is high.", run=1, status="done")
    core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,'find a quiet hotel','unfinished',?)", cid, time.time() - 9e4)
    core.db.run("UPDATE chats SET updated=?", time.time() - 9e4)  # otherwise "Carry on with" shows it already
    async with screen(core, monkeypatch, width=390, height=800) as g:
        mine = g.locator(".ideas button")
        await g.get_by_role("button", name="gold price today").last.wait_for()
        assert (await mine.all_inner_texts())[:2] == ["gold price today", "Not finished: find a quiet hotel"] and await mine.count() == 4
        assert not await g.evaluate(AUDIT)
        await mine.nth(1).click()
        await g.get_by_text("It is high.").wait_for()


@pytest.mark.parametrize("size", [(1440, 900), (1280, 720), (1100, 1000), (1920, 1080)])
async def test_no_sign_is_hidden_behind_the_list(core, monkeypatch, size):
    fill(core)
    async with screen(core, monkeypatch, *size, reduced_motion="reduce") as g:
        for theme, look in LOOKS[2:]:  # the glass looks have no town and no signs
            core.db.set("theme", theme)
            await g.evaluate(f"localStorage.setItem('style-{theme}', '{look}')")
            await g.reload()
            await g.wait_for_selector(f"[data-look={look}] .sign")
            await asyncio.sleep(0.4)
            covered = await g.evaluate("""() => { const b = s => document.querySelector(s).getBoundingClientRect(), rail = b('.rail'), box = b('.composer')
              return [...document.querySelectorAll('.sign span')].filter(e => getComputedStyle(e).visibility === 'visible').map(e => [e.textContent, e.getBoundingClientRect()]).filter(([, r]) => r.left < rail.right || r.right > innerWidth || (r.top < box.bottom && r.bottom > box.top && r.left < box.right && r.right > box.left)).map(([t, r]) => `${t} ${Math.round(r.left)}-${Math.round(r.right)}`) }""")
            assert not covered, (look, covered)


async def test_a_project_from_start_to_end(core, monkeypatch, tmp_path):
    asked = []

    async def call(job, msgs, **k):
        asked.append(str(msgs))
        await k["on_text"]("The deposit is ₹50,000.")
        return Reply(text="The deposit is ₹50,000.", model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    lease = tmp_path / "rent agreement.txt"
    lease.write_text("Rent agreement. The landlord is Mrs Rao. The deposit is 50000 rupees.")
    pics = os.environ.get("PICS")

    async def pic(g, name):
        if pics:
            await g.wait_for_timeout(500)
            await g.screenshot(path=f"{pics}/{name}.png")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        if await g.locator(".rail.slim").count():
            await g.click("button[aria-label='Show the list']")
        await g.click("button[aria-label='New project']")
        await g.fill("input[placeholder='Flat hunt']", "Flat hunt")
        await g.fill(".project textarea", "We have a cat.")
        await pic(g, "new")
        await g.click("text=Create the project")
        await g.wait_for_selector(".project h1 .name")
        assert g.url.endswith("#/project/1") and await g.input_value(".project h1 .name") == "Flat hunt"
        await g.set_input_files("input[aria-label='Files for this project']", str(lease))
        await g.wait_for_selector(".project .file >> text=rent agreement.txt")
        await g.fill("[aria-label='What should I always know?']", "We have a cat and a dog.")
        await g.click(".project h2 >> nth=0")
        await g.wait_for_selector("text=Saved")
        await pic(g, "project")
        await g.click("text=New errand in this project")
        await g.wait_for_selector(".composer .file >> text=Flat hunt")
        await pic(g, "start")
        await g.fill(".composer textarea", "how much is the deposit")
        await g.keyboard.press("Enter")
        await g.wait_for_selector("article.assistant >> text=50,000")
        assert "a cat and a dog" in asked[-1] and "Mrs Rao" in asked[-1]
        assert await g.input_value(".into select") == "1"
        await g.click("button.title")
        await g.fill("input.title", "The deposit")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".rail >> text=The deposit")
        await pic(g, "chat")
        await g.click("button.new")  # the next one belongs to nothing
        await g.wait_for_selector(".hero")
        assert not await g.locator(".composer .file").count()
        await g.click(".projects >> text=Flat hunt")
        await g.wait_for_selector(".project .skill >> text=The deposit")
        await pic(g, "full")
        await g.click("[aria-label='Take The deposit out of the project']")
        await g.wait_for_selector(".project .skill", state="detached")
        await g.click("text=Delete the project")
        await g.click("button.sure")
        await g.wait_for_selector(".hero")
        await g.wait_for_selector(".projects .chatrow", state="detached")
        assert await g.locator(".rail >> text=The deposit").count() and not core.db.all("SELECT 1 FROM attachments") and not g.errs


async def test_a_reminder_rings_and_words_are_found_in_the_messages(core, monkeypatch):
    fill(core)
    core.add_message(3, "assistant", "The code of the parcel is QX77.")
    for i in range(80):
        core.add_message(4, "user" if i % 2 else "assistant", "The blue umbrella is in the car." if i == 2 else f"Line {i}")
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        # a reminder shows in every errand, stays, and can come again
        await g.goto(g.url0 + "/#/skills")
        for i, text in enumerate(("call the bank", "that it is time to get up")):
            core.db.run("INSERT INTO loops(chat_id,task,mode,every,next,created) VALUES(1,?,'auto',0,?,1)", "remind me " + ("to " if not i else "") + text, time.time() - 1)
        core.tick()
        await g.wait_for_selector(".ring >> text=Call the bank")
        while await g.locator(".ring").count() < 2:
            core.tick()
            await g.wait_for_timeout(150)
        if pics:
            await g.screenshot(path=f"{pics}/ring.png")
        await g.click(".ring:has-text('Call the bank') >> text=In 10 minutes")
        await g.wait_for_selector("text=I remind you again in 10 minutes.")
        again = core.db.one("SELECT task, next FROM loops WHERE active=1 AND every=0")
        assert again["task"] == "remind me to call the bank" and 590 < again["next"] - time.time() < 605
        await g.click(".ring >> text=Done")
        assert not await g.locator(".ring").count()
        # words that are in no title
        await g.keyboard.press("Control+k")
        await g.wait_for_timeout(200)
        await g.keyboard.type("umbrella blue")
        await g.wait_for_selector(".said .chatrow >> text=The blue umbrella")
        if pics:
            await g.screenshot(path=f"{pics}/found.png")
        await g.click(".said .chatrow button")
        await g.wait_for_selector("article.found >> text=The blue umbrella is in the car.")
        assert await g.evaluate("(() => { const r = document.querySelector('.found').getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight })()")
        await g.fill(".find", "zzzz")
        await g.wait_for_selector("text=Nothing found for “zzzz”.")
        await g.press(".find", "Escape")
        assert await g.input_value(".find") == ""
        # pinned errands come first
        await g.hover(".chats section:not(.projects) .chatrow >> nth=6")
        name = await g.locator(".chats section:not(.projects) .chatrow >> nth=6").locator("button").first.inner_text()
        await g.locator(".chats section:not(.projects) .chatrow >> nth=6").locator("[aria-label^=Pin]").click()
        await g.wait_for_selector("h2:has-text('Pinned')")
        assert await g.locator("section:has(h2:has-text('Pinned')) .chatrow button").first.inner_text() == name and not g.errs


async def test_help_shows_examples_that_can_be_pressed(core, monkeypatch):
    fill(core)
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.goto(g.url0)
        await g.fill("textarea", "help")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".tries .chip")
        assert await g.locator(".tries .chip").count() == 5
        for width in (1440, 360):
            await g.set_viewport_size({"width": width, "height": 800})
            assert await g.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.tries .chip')].every(b => b.getBoundingClientRect().right <= innerWidth)")
            if pics:
                await g.screenshot(path=f"{pics}/help-{width}.png")
        await g.click(".tries >> text=What can you do with money?")
        await g.wait_for_selector("text=Keep who owes whom")
        assert not g.errs


async def test_a_food_warning_stands_under_the_answer(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Snack',1,1)")
    core.add_message(chat, "user", "suggest a snack")
    core.db.run("INSERT INTO memories(text,created) VALUES('I am allergic to peanuts',1)")
    text = "How about a banana with peanut butter?"
    core.add_message(chat, "assistant", text, **core._care(text, "suggest a snack"))
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.goto(g.url0)
        await g.click("text=Snack")
        await g.wait_for_selector(".care >> text=you told me")
        for width in (1440, 360):
            await g.set_viewport_size({"width": width, "height": 800})
            assert await g.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('.care').getBoundingClientRect().right <= innerWidth")
            if pics:
                await g.screenshot(path=f"{pics}/care-{width}.png")
        assert not g.errs


async def test_a_feature_that_it_wrote_is_shown_tried_and_added(core, monkeypatch):
    import json
    if not await core.builder.__class__.__init__.__globals__["able"]():
        pytest.skip("this computer has no bubblewrap")
    code = "import re\ndef run(text):\n    n = [float(x) for x in re.findall(r'\\d+', text)]\n    return f'₹{n[0] / n[1] * n[2]:,.0f}' if len(n) > 2 else None\n"
    f = core.db.run("INSERT INTO features(title,what,wish,phrases,examples,code,created,changed) VALUES('Fuel cost','Works out what the petrol for a trip costs.','x',?,?,?,1,1)", json.dumps(["fuel cost"]), json.dumps([{"say": "fuel cost 300 km 18 kmpl 105", "expect": "1,750", "said": "₹1,750"}]), code)
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Fuel',1,1)")
    core.add_message(chat, "user", "build a feature for the fuel cost")
    core.add_message(chat, "assistant", "I wrote a new feature: **Fuel cost**. It is not in use yet. Shall I add it?", feature=f)
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.goto(g.url0)
        await g.click("text=Fuel >> nth=0")
        await g.wait_for_selector(".feature >> text=Not in use yet")
        await g.click(".feature >> text=Try")
        await g.wait_for_selector(".said >> text=₹1,750")
        await g.click("text=Show the program")
        await g.wait_for_selector(".code >> text=def run")
        for width in (1440, 360):
            await g.set_viewport_size({"width": width, "height": 900})
            assert await g.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.feature *')].every(e => e.closest('.code') || e.getBoundingClientRect().right <= innerWidth)")
            if pics:
                await g.screenshot(path=f"{pics}/feature-{width}.png")
        await g.set_viewport_size({"width": 1440, "height": 900})
        await g.click(".feature >> text=Add it")
        await g.wait_for_selector(".feature >> text=In use")
        assert core.builder.one(f)["status"] == "on"
        await g.fill("textarea", "fuel cost 200 km 20 kmpl 100")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".made >> text=Fuel cost")
        await g.click("text=Improve >> nth=0")
        await g.wait_for_selector("text=Features I write myself")
        await g.wait_for_selector(".card.feature >> text=1 time so far")
        if pics:
            await g.locator(".card.feature").scroll_into_view_if_needed()
            await g.screenshot(path=f"{pics}/improve.png")
        assert not g.errs


async def test_home_has_cards_and_panels_that_work(core, monkeypatch):
    core.db.run("INSERT INTO items(list,text,created) VALUES('shopping','Milk',1)")
    core.db.run("INSERT INTO features(title,what,wish,phrases,examples,code,created,changed) VALUES('Fuel cost','Works out what the petrol for a trip costs.','x','[\"fuel cost\"]','[{\"say\":\"fuel cost\",\"said\":\"x\"}]','',1,1)")
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.goto(g.url0)
        await g.click(".foot [title=Home]")
        await g.wait_for_selector("text=Nothing here yet")
        await g.click(".act >> text=Add it")
        await g.wait_for_selector(".act", state="detached")
        assert core.builder.one(1)["status"] == "on"
        await g.click(".chip >> text=My shopping list")
        await g.click("label:has-text('Milk')")
        await g.wait_for_selector("label.ticked >> text=Milk")
        await g.wait_for_timeout(200)
        assert not core.db.all("SELECT * FROM items")
        await g.fill("[aria-label='Add to Shopping list']", "rice and dal")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".tickable >> text=Dal")
        await g.fill("[aria-label='What should the new panel show?']", "track glasses of water, 8 a day")
        await g.keyboard.press("Enter")
        await g.click("[aria-label='One more: Glasses of water']")
        await g.wait_for_selector(".count-now >> text=of 8 today")
        await g.fill("[aria-label='What should the new panel show?']", "days until 1 January 2030")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".tile .md >> text=/days/")
        await g.click(".chip >> text=My reminders")
        await g.wait_for_selector("text=Nothing is planned")
        for width in (1440, 360):
            await g.set_viewport_size({"width": width, "height": 900})
            assert await g.evaluate("document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.board *')].every(e => e.closest('.sr') || e.getBoundingClientRect().right <= innerWidth + 1)")
            if pics:
                await g.screenshot(path=f"{pics}/home-{width}.png")
        await g.set_viewport_size({"width": 1440, "height": 900})
        await g.click(".tile.is-ask >> text=Reply")
        await g.wait_for_selector("text=/days/")
        assert not await g.query_selector(".chatrow >> text=1 January 2030")  # a panel's chat is not in the list
        assert not g.errs, g.errs


LONG_PLAN = "# Study plan\n\n" + "\n\n".join(f"## Day {d}\n\nRead chapter {d} of the physics book, then solve ten problems about motion and check them. In the evening, repeat the formulas of the day before and write down what is still unclear." for d in range(1, 8))


async def test_a_long_answer_opens_as_a_page(core, monkeypatch):
    now, pics = time.time(), os.environ.get("PICS")
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Exam',?,?)", now, now)
    for role, text in (("user", "make me a study plan"), ("assistant", LONG_PLAN), ("user", "thanks"), ("assistant", "You are welcome.")):
        core.add_message(chat, role, text, **({"model": "m"} if role == "assistant" else {}))
    sent = []
    monkeypatch.setattr(core, "send", lambda c, t, *a, **k: sent.append(t) or core.add_message(c, "user", t) and c)
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.goto(f"{g.url0}/#/chat/{chat}")
        await g.wait_for_selector("text=Open as a page")
        assert await g.locator("text=Open as a page").count() == 1  # not under the short one
        await g.click("text=Open as a page")
        await g.wait_for_selector(".sheet >> text=Day 7")
        assert await g.locator(".sheet nav li").count() == 8 and await g.locator(".sheet > header b").inner_text() == "Study plan"
        if pics:
            await g.wait_for_timeout(700)
            await g.screenshot(path=f"{pics}/page.png")
        await g.click(".sheet nav >> text=Day 6")
        await g.wait_for_timeout(250)
        assert await g.evaluate("document.querySelector('.leaf').scrollTop") > 200
        await g.locator(".sheet article p").nth(5).click(click_count=3)
        await g.click("text=Ask about this")
        await g.wait_for_timeout(200)
        assert (await g.locator(".composer textarea").input_value()).startswith("About “Read chapter")
        await g.fill(".composer textarea", "")
        await g.click(".sheet footer >> text=Shorter")
        await g.wait_for_selector(".thread article.user >> text=Make it shorter")
        assert sent == ["Make it shorter"]
        core.add_message(chat, "assistant", "# Short plan\n\nOne chapter a day.", model="m")
        await g.wait_for_selector(".sheet header >> text=Short plan")
        assert "2 of 2" in await g.locator(".turnover").inner_text()
        await g.click("[aria-label='The page before']")
        await g.wait_for_selector(".sheet >> text=Day 7")
        await g.click("[aria-label='Change the page yourself']")
        await g.fill(".leaf.pen textarea", "# My plan\n\n- Read **Day 1** twice")
        if pics:
            await g.wait_for_timeout(300)
            await g.screenshot(path=f"{pics}/page-edit.png")
        await g.keyboard.press("Escape")  # never throws away what was typed
        assert await g.locator(".leaf.pen textarea").count() == 1
        await g.keyboard.press("Control+s")
        await g.wait_for_selector(".sheet article strong >> text=Day 1")
        assert await g.locator(".sheet > header b").inner_text() == "My plan" and core.messages(chat)[1]["content"].startswith("# My plan")
        await g.click(".sheet >> text=Undo my changes")
        await g.wait_for_selector(".sheet >> text=Day 7")
        assert not await g.locator(".sheet >> text=Undo my changes").count()
        await g.set_viewport_size({"width": 390, "height": 800})
        await g.click(".tabs >> text=Page")
        await g.wait_for_timeout(200)
        if pics:
            await g.screenshot(path=f"{pics}/page-phone.png")
        assert await g.evaluate("document.documentElement.scrollWidth") <= 390
        await g.click("[aria-label='Close the page']")
        await g.wait_for_selector(".sheet", state="detached")
        assert await g.locator(".composer textarea").is_visible()
        assert not g.errs


DECK = ("# Saving Water\n\nWhat every home can do.\n\n## In the kitchen\n- **Wash** fruit in a bowl.\n- Fix taps that drip.\n  - Even slow ones.\n\n## Water at home\n| Activity | Litres |\n|---|---|\n| Shower | 50 |\n| Dishes | 60 |\n| Old toilet | 13 |\n\nDishes need the most.\n\n"
        "## People\n| Year | Population (million) |\n|---|---|\n| 1991 | 846 |\n| 2001 | 1,029 |\n| 2011 | 1,211 |\n\n## By state\n| State | Rain (mm) | Need (mm) |\n|---|---|---|\n" + "".join(f"| Long state name {i} | {900 + i * 90} | {700 + i * 40} |\n" for i in range(7)) + "\n## Who does what\n| Who | Task |\n|---|---|\n| Asha | Taps |\n| Ravi | Tank |\n")


async def test_the_slides_can_be_seen_before_they_are_saved(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Water',1,1)")
    core.add_message(chat, "user", "make a ppt about water")
    core.add_message(chat, "assistant", DECK, model="m", file={"kind": "pptx", "name": "Saving Water.pptx"})
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.click("text=Water")
        await g.wait_for_selector(".stage h3 >> text=Saving Water")
        assert await g.locator(".strip button").count() == 6 and not await g.locator(".behind .md").is_visible()
        box = await g.locator(".stage .pane").bounding_box()
        assert abs(box["width"] / box["height"] - 16 / 9) < .02
        for i, word in enumerate(["What every home can do.", "Even slow ones.", "Dishes need the most.", "Population (million)", "Long state name 6", "Tank"]):
            if i:
                await g.click("button[aria-label='Next slide']")
            await g.wait_for_selector(f".stage >> text={word}")
            await g.wait_for_timeout(60)  # the sizes follow the text one picture later
            assert await g.evaluate("[...document.querySelectorAll('.stage .within, .stage h3')].filter(e => e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2).map(e => [e.className, e.scrollHeight, e.clientHeight, e.scrollWidth, e.clientWidth])") == [], word
            if pics:
                await g.locator(".stage").screenshot(path=f"{pics}/slide{i + 1}.png")
        assert await g.locator("button[aria-label='Next slide']").is_disabled()
        await g.locator(".stage").focus()
        await g.keyboard.press("ArrowLeft")
        await g.wait_for_selector("text=5 of 6")
        await g.click("button[aria-label='Slide 3: Water at home']")
        await g.wait_for_selector(".stage svg[aria-label^='Chart. Litres: Shower 50']")
        await g.wait_for_timeout(300)
        if pics:
            await g.screenshot(path=f"{pics}/deck.png")
        await g.click("text=Present")
        await g.wait_for_function("document.fullscreenElement?.classList.contains('stage')")
        await g.keyboard.press("Space")
        await g.wait_for_selector(".stage >> text=Population (million)")
        await g.evaluate("document.exitFullscreen()")
        await g.wait_for_function("!document.fullscreenElement")
        await g.click("text=Text of the slides")
        assert await g.locator(".behind .md").is_visible()
        await g.set_viewport_size({"width": 390, "height": 800})
        await g.wait_for_timeout(300)
        if pics:
            await g.screenshot(path=f"{pics}/deck-phone.png")
        assert await g.evaluate("document.documentElement.scrollWidth") <= 390 and not g.errs


async def test_an_answer_becomes_a_file(core, monkeypatch, tmp_path):
    text = "# Solar System\n\nEight planets.\n\n## The Sun\n- It is a star.\n- It is hot.\n\n## Planets\n\n| Planet | Moons |\n|---|---|\n| Earth | 1 |\n| Mars | 2 |\n\n" + "The Sun holds nearly all of the mass. " * 6

    async def call(job, msgs, **k):
        await k["on_text"](text)
        return Reply(text=text, model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.fill(".composer textarea", "make a ppt about the solar system")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".ready.pptx >> text=Solar System")
        if pics:
            await g.screenshot(path=f"{pics}/file.png")
        async with g.expect_download() as d:
            await g.click(".ready")
        got = await d.value
        assert got.suggested_filename == "Solar System.pptx"
        await got.save_as(tmp_path / "a.pptx")
        assert (tmp_path / "a.pptx").read_bytes()[:2] == b"PK"
        await g.click("button[aria-label='Save as a file']")
        await g.wait_for_selector(".sheetlist >> text=Excel")
        if pics:
            await g.screenshot(path=f"{pics}/menu.png")
        async with g.expect_download() as d:
            await g.click(".sheetlist >> text=Excel")
        assert (await d.value).suggested_filename == "Solar System.xlsx"
        await g.wait_for_selector(".sheetlist", state="detached")
        await g.click("button[aria-label='Save as a file']")
        await g.keyboard.press("Escape")
        await g.wait_for_selector(".sheetlist", state="detached")
        assert "file" in await g.evaluate("document.activeElement.getAttribute('aria-label')")


async def test_several_things_at_once(core, monkeypatch):
    gate = asyncio.Event()

    async def call(job, msgs, **k):
        q = next(m["content"] for m in reversed(msgs) if m["role"] == "user" and not m["content"].startswith("(Note"))
        if "poem" not in q:
            await gate.wait()
        await k["on_text"](f"Here is the {q}.")
        return Reply(text=f"Here is the {q}.", model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.fill(".composer textarea", "do these:\n1. write a poem on rain\n2. write a birthday wish for my sister\n3. explain gravity to a child")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".batch li.done >> text=write a poem on rain")
        assert await g.locator(".batch li.working").count() == 2 and "1 of 3 done" in await g.inner_text(".batch footer")
        if pics:
            await g.screenshot(path=f"{pics}/several.png")
        gate.set()
        await g.wait_for_selector(".batch footer >> text=All done")
        await g.wait_for_selector("article.assistant >> text=All 3 are done.")
        if pics:
            await g.screenshot(path=f"{pics}/several2.png")
        await g.click(".batch li >> text=write a poem on rain")
        await g.wait_for_selector(".batch", state="detached")
        assert await g.locator("article.user").all_inner_texts() == ["write a poem on rain"]


async def test_a_table_becomes_a_chart(core, monkeypatch):
    texts = {"spent": "Your spending:\n\n| Item | Amount | Share |\n|---|---|---|\n| Rent | ₹8,000 | 47% |\n| Food and groceries | ₹6,000 | 35% |\n| Travel | ₹3,000 | 18% |\n| Total | ₹17,000 | 100% |",
             "sales": "| Month | 2025 | 2026 |\n|---|---|---|\n| Jan | 12,000 | 14,500 |\n| Feb | 13,500 | 15,200 |\n| Mar | 11,800 | 17,900 |\n| Apr | 15,400 | 18,300 |\n| May | 16,100 | 21,000 |",
             "names": "| Name | Colour |\n|---|---|\n| Asha | red |\n| Ravi | blue |\n| Sita | green |"}

    async def call(job, msgs, **k):
        t = next(v for x, v in texts.items() if x in msgs[-1]["content"])
        await k["on_text"](t)
        return Reply(text=t, model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    pics = os.environ.get("PICS")

    async def ask(g, t):
        n = await g.locator("article.assistant").count()
        await g.fill(".composer textarea", t)
        await g.keyboard.press("Enter")
        await g.wait_for_selector(f"article.assistant >> nth={n}")
        await g.wait_for_selector(".composer textarea:not([disabled])")
        await g.wait_for_timeout(250)
        return g.locator("article.assistant").nth(n)
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        a = await ask(g, "write what i spent")
        assert await a.locator("table").count() == 1 and not await a.locator(".chart").count()
        await a.get_by_role("button", name="Chart").click()
        assert await a.locator(".bars li .lab").all_inner_texts() == ["Rent", "Food and groceries", "Travel"]
        w = await a.locator(".bars .lane i").evaluate_all("x => x.map(e => parseFloat(e.style.width))")
        assert [round(v) for v in w] == [100, 75, 38] and await a.locator(".track b").all_inner_texts() == ["₹8,000", "₹6,000", "₹3,000"]
        await a.get_by_role("button", name="Share").click()
        assert await a.locator(".track b").first.inner_text() == "47%"
        if pics:
            await g.wait_for_timeout(500)
            await g.screenshot(path=f"{pics}/bars.png")
        a = await ask(g, "show it as a chart")
        assert await a.locator(".bars li").count() == 3
        a = await ask(g, "write the sales")
        await a.get_by_role("button", name="Chart").click()
        assert await a.locator(".lines svg path").count() == 2 and await a.locator("figcaption").inner_text() == "2025\n2026"
        await g.wait_for_timeout(200)
        assert await a.locator(".lines").evaluate("e => Math.abs(e.clientWidth - e.querySelector('svg').clientWidth) < 2")
        await a.locator(".lines").focus()
        await g.keyboard.press("ArrowRight")
        await g.keyboard.press("ArrowRight")
        assert "Feb" in await a.locator(".tip").inner_text() and "15,200" in await a.locator(".tip").inner_text()
        if pics:
            await g.wait_for_timeout(500)
            await g.screenshot(path=f"{pics}/lines.png")
        a = await ask(g, "write the names")
        assert await a.locator("table").count() == 1 and not await a.get_by_role("button", name="Chart").count()


async def test_a_quiz_in_the_chat(core, monkeypatch):
    q = lambda t, *o: {"q": t, "options": list(o), "right": 0, "why": f"It is {o[0]}."}
    items = [q("Which planet is the largest?", "Jupiter", "Mars", "Earth", "Venus"), q("What is the Sun?", "A star", "A planet", "A moon", "A comet"), q("How many moons has Earth?", "1", "2", "3", "4")]

    async def structured(job, msgs, shape, **kw):
        return ({"title": "Solar system", "items": items} if "items" in shape["properties"] else {"answers": [0, 0, 0]}), Reply(text="", model="m", provider="local")
    monkeypatch.setattr(core.router, "structured", structured)
    pics = os.environ.get("PICS")

    async def pic(g, name):
        if pics:
            await g.wait_for_timeout(500)
            await g.screenshot(path=f"{pics}/{name}.png")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.fill(".composer textarea", "quiz me on the solar system")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".quiz >> text=Question 1 of 3")
        await g.click(".quiz .options >> text=Jupiter")
        await g.wait_for_selector(".quiz .why >> text=Right.")
        await pic(g, "quiz1")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".quiz h4 >> text=What is the Sun?")
        await g.click(".quiz .options >> text=A comet")
        await g.wait_for_selector(".quiz .why >> text=Not quite.")
        assert await g.locator(".quiz .options .yes").inner_text() == await g.locator(".quiz .options button", has_text="A star").inner_text()
        await pic(g, "quiz2")
        await g.reload()
        await g.wait_for_selector(".quiz >> text=Question 3 of 3")  # what was answered is still there
        await g.focus(".quiz .options button >> nth=0")
        await g.keyboard.press("1")
        await g.click(".quiz >> text=See the result")
        await g.wait_for_selector(".quiz >> text=2 of 3 right")
        assert "A star" in await g.inner_text(".quiz .end ul")
        await pic(g, "quiz3")
        await g.click(".quiz >> text=Only the wrong ones")
        await g.wait_for_selector(".quiz >> text=Question 1 of 1")
        await g.click(".quiz .options >> text=A star")
        await g.click(".quiz >> text=See the result")
        await g.wait_for_selector(".quiz >> text=All of them right!")


async def test_what_the_program_keeps_on_the_start_page(core, monkeypatch):
    import datetime as dt

    from errand import logbook, spent
    today = dt.date.today()
    for back, kg in ((30, 76.5), (22, 75.8), (15, 75.1), (8, 74.9), (1, 74)):
        logbook.Log(core.db, today - dt.timedelta(back)).do(logbook.read(f"i weigh {kg} kg"))
    s = spent.Spent(core.db)
    s.do(spent.read("i spent 8000 on rent, 1200 on petrol, 899 on netflix and 640 on groceries"))
    s.do(spent.read("set my budget to 15000 a month"))
    for t in ("put my spending on my home page", "put my weight on my home page"):
        chat = core.send(None, t)
        await core.turns[chat]
    for _ in range(100):
        if not core.turns:
            break
        await asyncio.sleep(.05)
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.wait_for_selector(".rail, nav")
        for theme, look in (("light", "clear"), ("dark", "smoke")):
            core.db.set("theme", theme)
            await g.evaluate(f"localStorage.setItem('style-{theme}', '{look}')")
            await g.goto(g.url0 + "/#/board")
            await g.reload()
            await g.wait_for_selector(".tile .bars >> text=Travel")
            await g.wait_for_selector(".tile .lines svg")
            assert "₹4,261" in await g.inner_text(".board")
            assert await g.evaluate("[...document.querySelectorAll('.tile .said')].every(e => e.scrollWidth <= e.clientWidth + 1)")
            if pics:
                await g.wait_for_timeout(600)
                await g.screenshot(path=f"{pics}/home-{look}.png")
        assert not g.errs


async def test_a_file_on_this_computer_is_found_and_asked_about(core, monkeypatch, tmp_path):
    from pathlib import Path
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Documents" / "Asha resume 2026.txt").write_text("Asha, teacher, ten years in Hyderabad.")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    asked = []

    async def call(job, msgs, **k):
        asked.append(msgs)
        await k["on_text"]("She is a teacher.")
        return Reply(text="She is a teacher.", model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.fill(".composer textarea", "find my resume on this computer")
        await g.keyboard.press("Enter")
        await g.click(".found .chip >> text=Asha resume 2026.txt")
        await g.wait_for_selector(".composer .file >> text=Asha resume 2026.txt")
        if pics:
            await g.wait_for_timeout(400)
            await g.screenshot(path=f"{pics}/found.png")
        assert not asked
        await g.fill(".composer textarea", "what is her job")
        await g.keyboard.press("Enter")
        await g.wait_for_selector("text=She is a teacher.")
        assert "ten years in Hyderabad" in str(asked[-1]) and not g.errs


async def test_flashcards_in_the_chat(core, monkeypatch):
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.fill(".composer textarea", "make flashcards for hindi words: apple - seb, dog - kutta")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(".flash .face >> text=apple")
        assert "seb" not in await g.inner_text(".flash") and not await g.query_selector("table")  # the answers are not given away
        if pics:
            await g.screenshot(path=f"{pics}/flash1.png")
        await g.click(".flash .face")
        await g.wait_for_selector(".flash .face >> text=seb")
        if pics:
            await g.screenshot(path=f"{pics}/flash2.png")
        await g.click(".flash >> text=Not yet")
        await g.wait_for_selector(".flash .face >> text=dog")
        await g.click(".flash >> text=Show the answer")
        await g.keyboard.press("2")
        await g.wait_for_selector(".flash .face >> text=apple")  # the missed one again
        await g.click(".flash .face")
        await g.click(".flash >> text=I knew it")
        await g.wait_for_selector("text=They come back: 2 tomorrow.")
        if pics:
            await g.screenshot(path=f"{pics}/flash3.png")
        assert [r["box"] for r in core.db.all("SELECT box FROM flash ORDER BY id")] == [0, 1] and not g.errs


async def test_errand_obeys_about_itself(core, monkeypatch):
    core.db.set("theme", "light")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        for _ in range(100):  # until the settings are there: before that the page follows the time of day
            if await g.evaluate("localStorage.getItem('theme')") == "light":
                break
            await g.wait_for_timeout(50)
        light = await g.evaluate("getComputedStyle(document.body).color")
        await g.fill(".composer textarea", "dark mode")
        await g.keyboard.press("Enter")
        await g.wait_for_selector("text=Dark it is.")
        await g.wait_for_timeout(500)
        assert await g.evaluate("getComputedStyle(document.body).color") != light
        await g.fill(".composer textarea", "delete this chat")
        await g.keyboard.press("Enter")
        await g.click("text=Yes, delete this chat")
        await g.wait_for_selector("text=Dark it is.", state="detached")
        assert await g.input_value(".composer textarea") == "" and not core.db.all("SELECT 1 FROM chats") and not g.errs


async def test_an_answer_is_read_aloud(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Rain',1,1)")
    core.add_message(chat, "user", "tell me about rain")
    core.add_message(chat, "assistant", " ".join(f"Rain fact number {i} is this one." for i in range(30)), model="m")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.evaluate("() => { window.heard = []; HTMLMediaElement.prototype.play = function () { window.heard.push(this.src); if (!window.hold) setTimeout(() => this.dispatchEvent(new Event('ended')), 30); return Promise.resolve() } }")  # no sound comes out of a test
        await g.click("text=Rain")
        b = "button[aria-label='Read aloud']"
        await g.click(b)
        await g.wait_for_timeout(700)
        n = len((await _parts(core)))
        assert [u.rsplit("/", 1)[1] for u in await g.evaluate("window.heard")] == [str(i) for i in range(n)] and n > 1
        assert await g.get_attribute(b, "aria-pressed") == "false"
        await g.evaluate("() => { window.hold = true; window.heard = [] }")
        await g.fill(".composer textarea", "read it aloud")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(f"{b}[aria-pressed=true]")
        await g.fill(".composer textarea", "stop reading")
        await g.keyboard.press("Enter")
        await g.wait_for_selector(f"{b}[aria-pressed=true]", state="detached")
        assert len(await g.evaluate("window.heard")) == 1 and not g.errs


async def _parts(core):
    from errand import aloud
    return aloud.parts(core.db.one("SELECT content FROM messages WHERE role='assistant' ORDER BY id")["content"])


async def test_a_source_stands_under_a_fact(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Canberra',1,1)")
    core.add_message(chat, "user", "population of canberra")
    core.add_message(chat, "assistant", "**Canberra** has **473,855** people (June 2024).", source={"name": "Wikidata", "url": "https://www.wikidata.org/wiki/Q3114"})
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.click("text=Canberra")
        a = g.locator(".about a", has_text="Wikidata")
        await a.wait_for()
        assert await a.get_attribute("href") == "https://www.wikidata.org/wiki/Q3114" and "noopener" in await a.get_attribute("rel") and not g.errs
        if pics:
            await g.screenshot(path=f"{pics}/fact.png")


REPORT = ("# Water Report\n\nWritten for **every home**.\n\n## What to do\n1. Fix the taps.\n2. Wash fruit in a bowl.\n   - Not under the tap.\n\n> Every drop counts.\n\n## People by year\n| Year | Population (million) |\n|---|---|\n| 1991 | 846 |\n| 2001 | 1,029 |\n| 2011 | 1,211 |\n| 2021 | 1,390 |\n")
BOOK = "## March\n| Item | Price | Phone |\n|---|---|---|\n| Rice | ₹1,250 | 9876543210 |\n| Oil | ₹180.50 | 007 |\n\n## April\n| Item | Price |\n|---|---|\n" + "".join(f"| Thing {i} | {i} |\n" for i in range(1, 231))


async def test_a_look_inside_a_word_and_an_excel_file(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Files',1,1)")
    core.add_message(chat, "assistant", REPORT, model="m", file={"kind": "docx", "name": "Water Report.docx"}, chart=True)
    core.add_message(chat, "assistant", BOOK, model="m", file={"kind": "xlsx", "name": "Prices.xlsx"})
    pics = os.environ.get("PICS")
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.click("text=Files")
        await g.click(".ready.docx + .peek")
        paper = g.locator(".leafof")
        await paper.locator("h3 >> text=Water Report").wait_for()
        assert await paper.locator(".item").count() == 3 and await paper.locator("svg[aria-label^='Chart.']").count() == 1 and await paper.locator("td >> text=1,390").count() == 1
        if pics:
            await paper.screenshot(path=f"{pics}/paper.png")
        await g.click(".ready.xlsx + .peek")
        await g.wait_for_selector(".cells .heads >> text=Price")
        assert await g.locator(".cells td.n").all_inner_texts() == ["₹1,250", "9876543210", "₹180.50"]  # 007 stays a text, as in the file
        if pics:
            await g.locator(".cells").screenshot(path=f"{pics}/grid.png")
        await g.click(".cells .tabs >> text=April")
        await g.wait_for_selector("text=31 more rows are in the file.")
        assert await g.evaluate("document.documentElement.scrollWidth <= innerWidth")
        await g.set_viewport_size({"width": 390, "height": 800})
        await g.wait_for_timeout(200)
        assert await g.evaluate("[...document.querySelectorAll('.leafof, .cells')].every(e => e.getBoundingClientRect().right <= innerWidth)")
        if pics:
            await g.evaluate("document.querySelector('.cells').scrollIntoView({block: 'center'})")
            await g.screenshot(path=f"{pics}/phone.png")
        await g.click("text=Close the preview >> nth=0")
        assert await g.locator(".leafof").count() == 0 and not g.errs


async def test_a_promise_offers_its_buttons(core, monkeypatch):
    async def call(job, msgs, **kw):
        await kw["on_text"]("Got it.")
        return Reply(text="Got it.", model="m", provider="p")
    core.router.call = call
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.fill(".composer textarea", "i will send the audit report to ramesh in 3 days")
        await g.keyboard.press("Enter")
        for t in ("to send the audit report to ramesh", "to my to-do list", "Write the message to ramesh that goes with it"):
            await g.wait_for_selector(f"button:has-text('{t}')")
        if os.environ.get("PICS"):
            await g.wait_for_timeout(1500)
            await g.screenshot(path=f"{os.environ['PICS']}/promise.png")
        assert not g.errs


async def test_a_calendar_entry_on_the_screen(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Dentist',1,1)")
    e = agenda.read("add dentist appointment in 3 days at 11 am to my calendar")
    core.add_message(chat, "assistant", agenda.said(e), event=e, file={"kind": "ics", "name": "Dentist appointment.ics"}, tries=agenda.offer(e))
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        await g.click("text=Dentist")
        card = g.locator("a.ready.ics")
        assert "Calendar file" in await card.inner_text() and (await card.get_attribute("href")).endswith("/ics")
        link = g.locator("a >> text=open it in Google Calendar")
        assert (await link.get_attribute("href")).startswith("https://calendar.google.com/calendar/render?action=TEMPLATE&text=Dentist+appointment&dates=") and await g.locator(".tries .chip").count() == 1
        if pics := os.environ.get("PICS"):
            await g.screenshot(path=f"{pics}/entry.png")
        assert not g.errs


async def test_the_panels_beside_the_chat(core, monkeypatch):
    async with screen(core, monkeypatch, reduced_motion="reduce") as g:
        side = g.locator(".side")
        await side.get_by_role("button", name="Workout tracker").click()
        tile = side.locator(".tile.is-app")
        await tile.get_by_label("Exercise").fill("Squat")
        await tile.get_by_label("Weight kg").fill("sixty")
        await tile.get_by_role("button", name="Save").click()
        await g.wait_for_selector(".toast >> text=Weight has to be a number.")
        await tile.get_by_label("Weight kg").fill("60")
        await tile.get_by_role("button", name="Save").click()
        await tile.locator(".last >> text=Squat").wait_for()
        assert "60 kg" in await tile.locator(".figures").inner_text() and not await tile.locator(".entry").count()
        await tile.get_by_role("button", name="Open Workouts").click()
        await g.wait_for_selector(".app-page h1 >> text=Workouts")
        await g.locator(".app-page .entry").get_by_label("Exercise").fill("Row")
        await g.locator(".app-page .entry").get_by_label("Weight kg").fill("40")
        await g.locator(".app-page .entry").get_by_role("button", name="Save").click()
        await g.wait_for_selector(".rows-of tbody tr >> nth=1")
        await g.wait_for_selector(".app-page .drawn .chart")
        await g.get_by_role("button", name="Delete the entry of Today").first.click()
        await g.wait_for_selector("text=Deleted.")
        assert await g.locator(".rows-of tbody tr").count() == 1
        await g.get_by_role("button", name="Undo").click()
        await g.wait_for_selector(".rows-of tbody tr >> nth=1")
        await g.get_by_label("Change Workouts").fill("rename it to Gym")
        await g.get_by_role("button", name="Change", exact=True).last.click()
        await g.wait_for_selector(".app-page h1 >> text=Gym")
        await g.reload()
        await g.wait_for_selector(".app-page h1 >> text=Gym")  # its own address
        await g.click(".new")
        await g.click("[aria-label='Hide the panels']")
        assert not await side.count()
        await g.reload()
        await g.click(".top >> text=Panels")
        await side.locator("text=Gym").wait_for()
        await g.set_viewport_size({"width": 1100, "height": 800})
        await side.wait_for(state="detached")  # no room: the panels stay on the Home page
        assert [e for e in g.errs if "400" not in e] == []
