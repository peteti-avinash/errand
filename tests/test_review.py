"""One test for each fault that the code review found."""
import asyncio
import time

import httpx
import pytest
from cryptography.fernet import Fernet
from starlette.testclient import TestClient

from errand import loops
from errand.agent import checks
from errand.agent.abroad import abroad
from errand.agent.tools import PAST_CHECK
from errand.app import COOKIE, create_app, token
from errand.browser.session import BrowserError
from errand.models import keys as keys_module
from errand.models.base import ModelError, Reply
from errand.vault import AccountError
from tests.test_logins import _run


async def _page(core, html):
    await core.open_browser()
    b = core.browser
    await b.open("http://news.test/")
    await b.tab.page.set_content(html)
    await b.settle()
    return b, b.tab.page


def _id(snap, text):
    return next(g for g, t in snap.rows if g and text in t)


# ---- the browser
async def test_a_line_break_in_a_text_never_presses_enter(core):
    b, page = await _page(core, "<textarea aria-label='Message' onkeydown=\"if(event.key==='Enter')document.title='SENT'\"></textarea>")
    gid = _id(await b.snapshot(), "Message")
    await b.click(gid)
    assert await b.fill(gid, "Hi Sam\nI'll be late") is None
    assert await page.title() != "SENT" and await page.input_value("textarea") == "Hi Sam\nI'll be late"


async def test_choices_with_the_letters_id_arrive_whole(core):
    b, page = await _page(core, "<select aria-label='Proof'><option>PAN<option>Voter ID<option>IDFC First Bank</select>")
    gid = _id(await b.snapshot(), "Proof")
    assert await b.choose(gid, "Voter ID") is None and await page.input_value("select") == "Voter ID"
    assert await b.choose(gid, "IDFC First Bank") is None


async def test_rows_with_pictures_and_pages_without_a_body_can_be_read(core):
    b, page = await _page(core, "<div role=row><div>a.pdf</div><div>3 MB</div><div>Monday</div><svg width=9 height=9></svg></div>")
    assert "a.pdf | 3 MB | Monday" in (await b.snapshot()).text
    await page.evaluate("document.body.remove()")
    assert (await b.snapshot()) is not None


async def test_going_back_to_a_tab_does_not_ask_twice(core):
    b, page = await _page(core, "<button onclick=\"document.title=confirm('Sure?')\">Remove</button>")
    first = b.tab.page
    for _ in range(2):
        two = await b.ctx.new_page()
        await b._use(two)
        await two.close()
        await asyncio.sleep(0.3)
    assert b.tab.page is first
    asked = []

    class Guard:
        async def may_dialog(self, m):
            asked.append(m)
            return True
    b.guard = Guard()
    await b.click(_id(await b.snapshot(), "Remove"))
    await asyncio.sleep(0.3)
    b.guard = None
    assert asked == ["Sure?"] and await first.title() == "true"


async def test_a_tab_that_closes_is_not_an_error_in_the_program(core):
    b, page = await _page(core, "<button>Go</button>")
    pop = await b.ctx.new_page()
    await b._use(pop)
    await pop.set_content("<button>Pay</button>")
    gid = _id(await b.snapshot(), "Pay")
    asyncio.get_running_loop().call_later(0.01, lambda: asyncio.ensure_future(pop.close()))
    await b.click(gid)  # says what happened, or was just in time
    await asyncio.sleep(0.4)
    assert "Go" in (await b.snapshot()).text
    await b.stop()
    with pytest.raises(BrowserError, match="closed"):
        await b.snapshot()


async def test_stop_while_chrome_starts_leaves_no_window_behind(core):
    t = asyncio.create_task(core.open_browser())
    await asyncio.sleep(0.25)
    t.cancel()
    await asyncio.gather(t, return_exceptions=True)
    await core.open_browser()  # the folder is free again
    assert core.browser.running


async def test_the_person_driving_can_answer_the_page_and_give_a_file(core):
    b, page = await _page(core, "<button onclick=\"document.title=confirm('Remove device?')\">Remove</button><input type=file multiple aria-label=CV>")
    wants = []
    b.on_want = wants.append
    b.control = "user"
    c = TestClient(create_app(core, 8787), base_url="http://127.0.0.1:8787", headers={"Origin": "http://127.0.0.1:8787"}, cookies={COOKIE: token(core.home)})
    asyncio.ensure_future(page.click("button"))
    await asyncio.sleep(0.3)
    assert wants[-1]["text"] == "Remove device?" and b.wants
    b.answer(True)
    await asyncio.sleep(0.3)
    assert await page.title() == "true" and wants[-1] is None
    assert c.post("/api/files", content=b"x", headers={"x-name": "cv.pdf"}).status_code == 400  # nobody asked
    asyncio.ensure_future(page.click("input"))
    await asyncio.sleep(0.3)
    assert wants[-1]["kind"] == "file" and wants[-1]["many"]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(c.app), base_url="http://127.0.0.1:8787", headers=dict(c.headers), cookies={COOKIE: token(core.home)}) as h:
        assert (await h.post("/api/files", content=b"one", headers={"x-name": "..%2F..%2Fmy%20cv.pdf", "x-left": "1"})).status_code == 200
        assert (await h.post("/api/files", content=b"two", headers={"x-name": "b.txt", "x-left": "0"})).status_code == 200
    await asyncio.sleep(0.4)
    got = await page.evaluate("Promise.all([...document.querySelector('input').files].map(async f => [f.name, await f.text()]))")
    assert [t for _, t in got] == ["one", "two"] and got[0][0].endswith("my cv.pdf") and "/" not in got[0][0]
    await b.stop()
    assert not (core.home / "uploads").exists()


# ---- a running task
async def test_taking_over_answers_the_open_question(core, script):
    s = script("http://news.test/", [{"do": "ask", "text": "Which story?"}], [{"do": "done", "text": "Thanks."}])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "look at news.test", "browse")
    while (await asyncio.wait_for(q.get(), 20)).get("status") != "question":
        pass
    await core.control("user")
    await core.control("agent")
    await asyncio.wait_for(core.turns[chat], 15)
    assert core.messages(chat)[-1]["content"] == "Thanks." and "took over in the browser" in s.prompts[1]


async def test_a_payment_that_was_not_pressed_does_not_count(core, script, world, monkeypatch):
    tried = []
    real = core.browser.click

    async def click(gid):
        tried.append(gid)
        return '"Cookies" is in front of it.' if len(tried) == 1 else await real(gid)
    monkeypatch.setattr(core.browser, "click", click)
    core.db.set("spending", {"enabled": True, "currency": "INR", "per_purchase": 1000, "per_day": 1000})
    script("http://lab.test/noprice", [{"do": "click", "id": "Place your order"}], [{"do": "done", "text": "Could not press it."}])
    q = asyncio.Queue()
    core.clients.add(q)
    core.send(None, "Order the lamp on lab.test", "browse")
    while core.turns or not q.empty():
        try:
            e = await asyncio.wait_for(q.get(), 0.5)
        except TimeoutError:
            continue
        if e["type"] == "approval":
            core.decide(e["id"], "yes", 900.0)
    assert tried and not core.db.all("SELECT * FROM spend")


async def test_stop_during_an_approval_ends_the_task_for_good(core, script):
    script("http://lab.test/noprice", [{"do": "click", "id": "Place your order"}])
    q, seen = asyncio.Queue(), []
    core.clients.add(q)
    chat = core.send(None, "Order the lamp on lab.test", "browse")
    while (e := await asyncio.wait_for(q.get(), 20))["type"] != "approval":
        pass
    await core.stop(chat)
    await asyncio.sleep(0.3)
    while not q.empty():
        seen.append(q.get_nowait())
    assert core.db.one("SELECT status FROM runs")["status"] == "stopped" and [e["status"] for e in seen if e["type"] == "run"][-1] == "stopped"


@pytest.mark.parametrize("label,kind", [("Löschen", "delete"), ("Senden", "send"), ("Reservieren", "book"), ("Envoyer le message", "send"), ("Eliminar cuenta", "delete"), ("Acquista ora", "pay"),
                                        ("పంపు", "send"), ("削除", "delete"), ("Einstellungen", ""), ("Weiter", ""), ("Search", ""), ("Sender", ""), ("Nachrichten", ""), ("Continue", "")])
def test_buttons_in_other_languages_ask_too(label, kind):
    assert abroad({"tag": "button", "text": label}).kind == kind


# ---- prices, loops, accounts
def test_prices_of_other_countries():
    assert [checks.amount(x) for x in ("1,299.00", "1.299,00", "1.299", "899,00", "1 299,50", "1,29,900")] == [1299, 1299, 1299, 899, 1299.5, 129900]
    rows = [{"name": f"Lamp {n}", "price": p} for n, p in (("A", "899,00 €"), ("B", "1.299,00 €"), ("C", "949,00 €"))]
    assert [r[0] for r in checks.rank_prices(rows, " ".join(f"{r['name']} {r['price']}" for r in rows))] == ["Lamp A", "Lamp C", "Lamp B"]
    assert checks.measured("open the cheapest one", ["Lamp B €1.299,00", "Lamp A 899,00 €", "Lamp C 949,00 € 4.5 stars"])[0] == 1


@pytest.mark.parametrize("text,words,task", [
    ("every day 5 news headlines", "every day at 09:00", "5 news headlines"), ("tell me every morning 3 facts about space", "every day at 08:00", "tell me 3 facts about space"),
    ("every day check the price at 6 pm", "every day at 18:00", "check the price"), ("tell me the news at 7 every morning", "every day at 07:00", "tell me the news"),
    ("every monday and thursday at 9 check the mail", "every Monday and Thursday at 09:00", "check the mail"), ("every sat, sun check x", None, None),
    ("every weekend tell me a story", "every Saturday and Sunday at 09:00", "tell me a story"), ("every evening 7:30 remind me to walk", "every day at 19:30", "remind me to walk"),
    ("daily 9am give me a quote", "every day at 09:00", "give me a quote")])
def test_when_a_loop_runs(text, words, task):
    got = loops.read(text)
    assert (got and (loops.in_words(got), got["task"])) == (words and (words, task))


def test_two_days_a_week():
    at = time.mktime((2026, 12, 22, 12, 0, 0, 0, 0, -1))  # a Tuesday
    x = {**loops.read("every monday and thursday at 9 check the mail"), "last": at}
    first = loops.following(x, at)
    assert [time.strftime("%a", time.localtime(t)) for t in (first, loops.following(x, first), loops.following(x, loops.following(x, first)))] == ["Thu", "Mon", "Thu"]


async def test_do_this_every_morning_means_the_last_request(core):
    async def call(job, messages, **k):
        await k["on_text"]("₹ 9,000.")
        return Reply(text="₹ 9,000.", model="fake", provider="local")
    core.router.call = call
    chat = core.send(None, "Convert 100 dollars to rupees", "chat")
    await asyncio.gather(*core.turns.values())
    core.send(chat, "do this every morning at 8")
    await asyncio.gather(*core.turns.values())
    assert core.db.one("SELECT task FROM loops")["task"] == "Convert 100 dollars to rupees"
    new = core.send(None, "do this every morning at 8")
    await asyncio.gather(*core.turns.values())
    assert core.messages(new)[-1]["content"].startswith("What should I do every day at 08:00?") and len(core.db.all("SELECT 1 FROM loops")) == 1


def test_a_removed_account_is_not_replaced_by_the_next_one(core):
    for _ in range(2):
        core.accounts.add()
    core.accounts.remove(2)
    with pytest.raises(AccountError, match="no account 2"):
        core.accounts.named("open yt with account 2")
    assert core.accounts.named("open yt with account 3")[0] == 3 and core.accounts.several("open yt in account 1 and 3")[0] == [1, 3]


async def test_each_waiting_message_gets_its_own_answer(core, monkeypatch):
    seen, go = [], asyncio.Event()

    async def browse(chat, task, said, **k):
        seen.append(k.get("words"))
        return "done"

    async def call(job, messages, **k):
        await go.wait()
        if any("weather" in m["content"] for m in messages[-2:] if m["role"] == "user"):
            from errand.models.base import ToolCall
            return Reply(text="", model="fake", provider="local", tool_calls=[ToolCall("1", "browse_web", {"task": "Weather in Paris"})])
        await k["on_text"]("Fine.")
        return Reply(text="Fine.", model="fake", provider="local")
    monkeypatch.setattr(core, "_browse", browse)
    core.router.call = call
    chat = core.send(None, "Tell me a joke")
    await asyncio.sleep(0.05)
    core.send(chat, "whats the weather in Paris")
    core.send(chat, "search for lofi music")
    go.set()
    while core.turns:
        await asyncio.gather(*core.turns.values())
    assert seen[0] == "whats the weather in Paris"


# ---- keys and providers
def test_a_locked_keyring_loses_nothing(tmp_path, monkeypatch):
    import keyring

    from errand.db import DB
    box, state = {}, {"locked": False}

    def get(s, u):
        if state["locked"]:
            raise RuntimeError("locked")
        return box.get((s, u))
    monkeypatch.delenv("ERRAND_KEYRING", raising=False)
    monkeypatch.setattr(keyring, "get_password", get)
    monkeypatch.setattr(keyring, "set_password", lambda s, u, p: box.__setitem__((s, u), p))
    d = DB(tmp_path / "e.db")
    keys_module.KeyStore(d, tmp_path).set("openai", "sk-made-up-for-this-test")
    state["locked"] = True
    k = keys_module.KeyStore(d, tmp_path)
    assert k.locked and k.get("openai") is None and not (tmp_path / "master.key").exists()
    with pytest.raises(ValueError, match="keyring"):
        k.set("groq", "gsk_made_up_for_this_test")
    state["locked"] = False
    k = keys_module.KeyStore(d, tmp_path)
    assert not k.locked and k.get("openai") == "sk-made-up-for-this-test"
    d.close()
    Fernet.generate_key()


async def test_an_answer_never_starts_twice(core, monkeypatch):
    class Drops:
        n = 0

        async def chat(self, model, messages, on_text=None, **k):
            self.n += 1
            await on_text("The three main reasons are")
            raise ModelError("network", "The connection was lost.")
    a, out = Drops(), []
    monkeypatch.setattr(core.router, "adapter", lambda p: a)
    monkeypatch.setattr(core.router, "_order", lambda *x: [("openai", "m"), ("groq", "n")])

    async def on_text(t):
        out.append(t)
    with pytest.raises(ModelError, match="broke off"):
        await core.router.call("chat", [{"role": "user", "content": "why"}], on_text=on_text)
    assert out == ["The three main reasons are"] and a.n == 1


async def test_a_limit_of_nothing_means_nothing(core, monkeypatch):
    core.db.set("limits", {"openai": 0})
    monkeypatch.setattr(core.router, "_order", lambda *x: [("openai", "m")])
    with pytest.raises(ModelError, match="daily limit"):
        await core.router.call("chat", [{"role": "user", "content": "hi"}])


def test_models_with_short_answers():
    from errand.models.openai_compat import OpenAICompat
    q = {"limit": "max_completion_tokens", "format": "json_schema", "usage": True}
    assert OpenAICompat._adapt(q, "max_tokens is too large: 6000. this model supports at most 4096 completion tokens", False) and q["most"] == 4096


def test_a_plugin_skill_named_after_its_folder(core):
    core.skills.found = [{"name": "bar", "text": "---\ndescription: Finds bars.\n---\nLook for bars that are open now."}, {"name": "foo", "text": "---\nname: foo\n---\nLook for food nearby."}]
    assert core.skills.add(["bar", "foo"]) == ["bar", "foo"] and {"bar", "foo"} <= {s["name"] for s in core.skills.all()}


async def test_a_website_that_refuses_is_not_tried_again(core, web, script, world):
    world.denied = 0
    web[0].extra_results = [("http://lab.test/denied", "Lamp prices today | Lab", "Lamp prices, all lamps."), ("http://lab.test/denied?b", "More lamp prices", "Lamp prices from Lab.")]
    s = script("http://search.test/?q=lamp+prices", [{"do": "click", "id": "Lamp prices today"}], [{"do": "click", "id": "Lamp prices today"}], [{"do": "open", "text": "http://lab.test/denied"}], [{"do": "done", "text": "Lab refused."}])
    _, msg, _ = await _run(core, "find lamp prices")
    assert msg["content"] == "Lab refused." and world.denied == 1
    assert "lab.test does not let Errand in, so I went back" in s.prompts[1] and 'search box "Search"' in s.prompts[1] and "Choose another website" in s.prompts[2]


async def test_going_back_from_a_tab_that_a_link_opened(core):
    b, page = await _page(core, "<a href='http://wiki.test/' target=_blank>Read more here</a>")
    await b.click(_id(await b.snapshot(), "Read more"))
    await asyncio.sleep(0.8)
    assert b.place() == "http://wiki.test/" and len(b.ctx.pages) == 2
    assert await b.go_back() is None
    await asyncio.sleep(0.3)
    assert "Read more here" in (await b.snapshot()).text and len(b.ctx.pages) == 1
    assert await b.go_back() is not None or b.place() != "http://wiki.test/"


async def test_a_blank_website_is_not_tried_again(core, script, monkeypatch):
    s = script("http://lab.test/blank", [{"do": "open", "text": "http://lab.test/blank"}], [{"do": "open", "text": "http://lab.test/blank?2"}], [{"do": "done", "text": "Lab stays empty."}])
    _, msg, _ = await _run(core, "look at lab.test")
    assert msg["content"] == "Lab stays empty." and "does not let Errand in. Tell the user that, unless another website will do" in s.prompts[1]


@pytest.mark.parametrize("text,topic", [("latest news on isro", "isro"), ("whats the latest news", ""), ("today's news on cricket", "cricket"), ("give me the main news of india today", "india"), ("top 5 news about AI and jobs", "AI and jobs"), ("morning brief", "")])
def test_what_the_news_is_about(text, topic):
    from errand.agent.tools import news_topic
    assert news_topic(text) == topic


async def test_a_news_brief_reads_some_of_the_stories(core, web, script, monkeypatch):
    from errand.agent import tools
    monkeypatch.setattr(tools, "NEWS_AT", "http://search.test/?q=%s")
    web[0].extra_results = [(f"http://{h}/", f"{t} | Daily Test", f"What happened with the metro today, told in one full sentence for story {t}.") for h, t in (("wiki.test", "River"), ("shop.test", "Bottle"), ("table.test", "Dinner"), ("forum.test", "Washer"), ("trains.test", "Rails"))]
    s = script("http://wiki.test/", [{"do": "done", "text": "Not needed."}])
    normal, asked = core.router.structured, []

    async def structured(job, messages, schema, **k):
        rep = Reply(model="fake", provider="local")
        if "numbers" in schema["properties"]:
            return {"numbers": [2, 99, 2, 3]}, rep
        if "stories" in schema["properties"]:
            asked.append(messages[1]["content"])
            return {"stories": [{"number": 2, "text": "What happened with the metro, for story River."}, {"number": 2, "text": "The same story once more."}, {"number": 50, "text": "A story that is not in the list."}, {"number": 1, "text": "The bakery, the budget and the comet are in the news."}]}, rep
        return await normal(job, messages, schema, **k)
    core.router.structured = structured
    _, msg, _ = await _run(core, "latest news on the metro")
    assert msg["content"] == "1. What happened with the metro, for story River.\n2. The bakery, the budget and the comet are in the news." and len(asked) == 1 and not s.prompts
    assert len(msg["meta"]["sites"]) == 3 and "The full text of story 2:" in asked[0] and "The full text of story 3:" in asked[0]


@pytest.mark.parametrize("title,shut", [("500 Greatest Albums of All Time", False), ("(500) Days of Summer", False), ("500 ml bottle", False), ("Forbidden City - Wikipedia", False), ("403 - Forbidden", True), ("Error 403", True), ("503 Service Unavailable", True), ("403", True),
                                        ("Access Denied", True), ("Attention Required! | Cloudflare", True), ("Attention required: new rules for drivers", False), ("Forbidden", True), ("429 Too Many Requests", True), ("404 Not Found", False)])
def test_which_pages_let_nobody_in(title, shut):
    from errand.agent.loop import SHUT
    assert bool(SHUT.search(title)) == shut


async def test_a_page_that_checks_for_a_person_is_left_at_once(core, web, script, world):
    """The model wanted to "bypass" Cloudflare, and pressed the links on its page."""
    web[0].extra_results = [("http://lab.test/moment", "Lamp prices today | Lab", "Lamp prices, all lamps."), ("http://lab.test/moment?b", "More lamp prices", "Lamp prices from Lab.")]
    s = script("http://search.test/?q=lamp+prices", [{"do": "click", "id": "Lamp prices today"}], [{"do": "click", "id": "More lamp prices"}], [{"do": "done", "text": "Another shop has them."}])
    _, msg, _ = await _run(core, "find lamp prices")
    assert msg["content"] == "Another shop has them." and not msg["meta"].get("error")
    assert not any("Performing security verification" in p for p in s.prompts)  # the model never gets to see that page
    assert "lab.test wanted to check for a person, so it is left out" in s.prompts[1] and "Choose another website" in s.prompts[2]


def test_words_about_getting_past_a_check():
    for t in ("Cloudflare challenge page detected. Need to bypass it to access the article.", "I need to bypass this security check", "I will solve the captcha", "Cloudflare security check blocking access to the site"):
        assert PAST_CHECK.search(t), t
    for t in ("The highway bypass opened today.", "I will solve the equation", "The Cloudflare share price is on the page", "The user has to pass the exam"):
        assert not PAST_CHECK.search(t), t
