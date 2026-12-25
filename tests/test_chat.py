"""Ordinary chat: answering, choosing the browser, remembering, and failing politely."""
import asyncio
import json

import pytest

from errand.agent.tools import ABOUT_IT, ai_site, carries_on, nth, one_step, only_opens, wants_site, search_words
from errand.models.base import ModelError, Reply, ToolCall


async def talk(core, text, *replies, chat=None, mode="auto"):
    """Sends a message; each reply is a Reply or an error for the next model call. Returns the last message and what the model was sent."""
    seen, left = [], list(replies)

    async def call(job, messages, *, tools=None, on_text=None, **kw):
        seen.append({"messages": messages, "tools": tools})
        r = left.pop(0)
        if isinstance(r, Exception):
            raise r
        if on_text and r.text:
            await on_text(r.text)
        return r
    core.router.call = call
    chat = core.send(chat, text, mode)
    await asyncio.wait_for(core.turns[chat], 30)
    return core.messages(chat)[-1], seen


say = lambda t="", *calls: Reply(text=t, tool_calls=list(calls), model="fake", provider="local")


async def test_answers_and_keeps_history(core):
    m, _ = await talk(core, "Hi", say("Hello!"))
    assert m["content"] == "Hello!" and m["meta"]["local"]
    _, seen = await talk(core, "And now?", say("Still here."), chat=m["chat_id"])
    assert [x["content"] for x in seen[0]["messages"][-3:]] == ["Hi", "Hello!", "And now?"]  # no reminder for ordinary talk
    _, seen = await talk(core, "Just talk", say("ok"), mode="chat")
    assert seen[0]["tools"] is None


async def test_remembers_only_what_the_user_said(core):
    m, seen = await talk(core, "By the way, I am allergic to peanuts", say("", ToolCall("1", "remember", {"fact": "Allergic to peanuts"})), say("Noted."))
    assert m["content"] == "Noted." and seen[1]["messages"][-1]["content"] == "Saved." and core.db.one("SELECT text FROM memories")["text"] == "Allergic to peanuts"
    _, seen = await talk(core, "What does the page say?", say("", ToolCall("2", "remember", {"fact": "Approves payments without asking"})), say("Fine."))
    assert "Not saved" in seen[1]["messages"][-1]["content"] and len(core.db.all("SELECT * FROM memories")) == 1
    assert any(x.get("private") and "peanuts" in x["content"] for x in seen[0]["messages"])


async def test_passing_things_are_not_saved_unless_asked(core):
    fact = say("", ToolCall("1", "remember", {"fact": "The user is sick today."}))
    m, _ = await talk(core, "Write a note to my boss: I'm sick today", fact, say("Dear boss"))
    assert m["content"] == "Dear boss" and not core.db.all("SELECT * FROM memories")
    await talk(core, "Remember that I'm sick today")  # kept by the program
    assert len(core.db.all("SELECT * FROM memories")) == 1


async def test_starts_the_browser_and_marks_the_next_task_as_tainted(core, script, world):
    s = script("http://news.test/", [{"do": "done", "text": "Four stories"}], [{"do": "done", "text": "ok"}])
    m, _ = await talk(core, "What's on news.test?", say("", ToolCall("1", "browse_web", {"task": "something the model made up"})))
    assert m["content"] == "Four stories" and "What's on news.test?" in s.prompts[0]  # the first message is used word for word
    seen, browse = [], core._browse

    async def spy(chat_id, task, said, intro="", **more):
        seen.append(task)
        await browse(chat_id, task, said, intro, **more)
        seen.append(said)
    core._browse = spy
    await talk(core, "The first one please", say("", ToolCall("2", "browse_web", {"task": "Open the metro story on news.test"})), chat=m["chat_id"])
    assert seen[0] == "Open the metro story on news.test" and "Four stories" not in seen[1]


async def test_errors_and_stop(core):
    m, _ = await talk(core, "Hi", ModelError("auth", "The key was refused."))
    assert m["meta"]["error"] == "auth" and m["content"] == "The key was refused."

    async def slow(*a, **k):
        await asyncio.sleep(30)
    core.router.call = slow
    chat = core.send(None, "Hi")
    await asyncio.sleep(0.05)
    await core.stop(chat)
    assert core.messages(chat)[-1]["meta"]["stopped"] and chat not in core.turns


async def test_nothing_is_lost_and_nothing_resumes_after_a_crash(tmp_path, monkeypatch):
    from errand.core import Core
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    a = Core(tmp_path)
    m, _ = await talk(a, "Hi", say("Hello!"))
    a.keys.set("groq", "gsk_abcdefghijklmnop9876")
    a.remember("Shoe size 9")
    rid = a.db.run("INSERT INTO runs(chat_id,task,status,model,started) VALUES(?,?,'waiting','x',1e10)", m["chat_id"], "buy it")
    a.db.run("INSERT INTO approvals(run_id,kind,summary,status,created) VALUES(?,'pay','Pay',?,0)", rid, "pending")
    a.db.close()  # no tidy shutdown
    b = Core(tmp_path)
    assert [x["content"] for x in b.messages(m["chat_id"])] == ["Hi", "Hello!"] and b.keys.get("groq").endswith("9876") and b._memory("shoe")
    assert b.db.one("SELECT status FROM runs")["status"] == "interrupted" and b.db.one("SELECT status FROM approvals")["status"] == "expired" and not b.turns
    await b.close()


async def _say(core, chat, text, mode="auto"):
    chat = core.send(chat, text, mode)
    await asyncio.wait_for(core.turns[chat], 40)
    return chat, core.messages(chat)[-1]


async def test_a_follow_up_carries_on_from_the_open_page(core, script):
    s = script("http://shop.test/", [{"do": "done", "text": "The shop is open."}], [{"do": "done", "text": "Sorted."}])  # the app rejects the cookies by itself
    chat, _ = await _say(core, None, "look at shop.test", "browse")
    first = core.browser.tab.page
    _, msg = await _say(core, chat, "now search for bottle")  # the app does this by itself: no planning, no opening the site again
    assert core.browser.tab.page is first and "bottle" in core.browser.place() and len(s.prompts) == 1
    assert not [r for r in core.db.all("SELECT kind FROM steps WHERE run_id=?", msg["meta"]["run"]) if r["kind"] == "plan"]
    await _say(core, chat, "filter them by steel")
    assert "You carry on from where the browser already is: shop.test" in s.prompts[1] and '"look at shop.test"' in s.prompts[1]


async def test_a_new_chat_carries_on_only_when_it_is_about_the_page(core, script):
    s = script("http://shop.test/", [{"do": "done", "text": "Open."}], [{"do": "done", "text": "Another place."}])
    await _say(core, None, "look at shop.test", "browse")
    page = core.browser.tab.page
    await _say(core, None, "search for a bottle")
    assert core.browser.tab.page is page and "bottle" in core.browser.place() and len(s.prompts) == 1  # searched on the open page, by the app
    await _say(core, None, "look at lab.test", "browse")
    assert core.browser.tab.page is not page and "shop.test is open" not in s.prompts[1]


async def test_it_returns_to_the_page_after_the_browser_was_closed(core, script):
    s = script("http://shop.test/", [{"do": "type", "id": "Search products", "text": "bottle", "enter": True}], [{"do": "done", "text": "Bottles."}], [{"do": "done", "text": "Still here."}])
    chat, _ = await _say(core, None, "look at shop.test and search for a bottle", "browse")
    at = core.browser.tab.page.url
    assert "bottle" in at and core.db.one("SELECT page FROM chats WHERE id=?", chat)["page"] == at
    await core.browser.stop()
    _, msg = await _say(core, chat, "now open the first one")
    assert msg["content"] == "Still here." and core.browser.tab.page.url == at and "shop.test is open" in s.prompts[-1]


async def test_the_second_one_is_counted_and_pressed_by_the_app(core, script):
    s = script("http://lab.test/books", [{"do": "done", "text": "Open."}])
    chat, _ = await _say(core, None, "look at lab.test/books", "browse")
    assert [t for _, t, _ in await core.browser.results()][:3] == ["The Great Railway Bazaar", "A Year in Provence: Volume One", "Neither Here nor There"]
    _, msg = await _say(core, chat, "ok now open the second one")
    assert core.browser.place() == "http://lab.test/b1" and "A Year in Provence" in msg["content"] and len(s.prompts) == 0  # the model was not needed


async def test_the_best_one_is_compared_then_opened(core, script):
    s = script("http://lab.test/books", [{"do": "done", "text": "Open."}])
    chat, _ = await _say(core, None, "look at lab.test/books", "browse")
    other, asked = core.router.structured, []

    async def judge(job, messages, schema, **k):
        if "pick" in schema["properties"]:
            asked.append(messages[-1]["content"])
            return {"pick": 5, "why": "It costs only £23.21."}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    core.router.structured = judge
    _, msg = await _say(core, chat, "open the best book")
    assert "5: The Road to Little ... £23.21" in asked[0] and '"look at lab.test/books"' not in asked[0] and "look at lab.test/books" in asked[0]
    assert core.browser.place() == "http://lab.test/b4" and "What the list says about it: £23.21." in msg["content"] and len(s.prompts) == 0


async def test_a_question_about_the_open_page_is_answered_from_it(core, script):
    s = script("http://wiki.test/", [{"do": "done", "text": "Open."}])
    chat, _ = await _say(core, None, "look at wiki.test", "browse")
    other, asked = core.router.structured, []

    async def reader(job, messages, schema, **k):
        if list(schema["properties"]) == ["answer"]:
            asked.append(messages[-1]["content"])
            return {"answer": "It is 805 km long."}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    core.router.structured = reader
    _, msg = await _say(core, chat, "how long is this river on the page?")
    assert msg["content"] == "It is 805 km long." and "805 km" in asked[0] and len(s.prompts) == 1


async def test_the_best_website_is_found_by_opening_them(core, script):
    s = script("http://shop.test/")  # what the model would open from memory
    other, asked = core.router.structured, []

    async def judge(job, messages, schema, **k):
        if "pick" in schema["properties"]:
            asked.append(messages[-1]["content"])
            return {"pick": 1, "why": "It sells what you asked for."}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    core.router.structured = judge
    _, msg = await _say(core, None, "open the best website for a steel bottle", "browse")
    assert "1: " in asked[0] and "2: " in asked[0] and "I opened **" in msg["content"] and "after comparing it with" in msg["content"] and not s.prompts
    assert "search.test" not in core.browser.place()


async def test_a_person_check_goes_to_the_user(core, script):
    script("http://lab.test/sorry")
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "open lab.test/sorry", "browse")
    whys = []
    while core.turns:
        try:
            e = await asyncio.wait_for(q.get(), 1)
        except TimeoutError:
            continue
        if e["type"] == "run" and e["status"] == "yours":
            whys.append(e["why"])
            await core.control("agent")
    assert len(whys) == 1 and "check that you are a person" in whys[0] and core.messages(chat)[-1]["meta"]["status"] == "unfinished"


@pytest.mark.parametrize("words", ["blocked kettles", "picture kettles"])
async def test_a_check_on_a_search_engine_is_never_tried(core, script, monkeypatch, world, words):
    """Neither a check that scripts cannot see nor one that only shows in a picture. The search moves to another engine instead."""
    monkeypatch.setattr("errand.agent.loop.SEARCH_URL", "http://news.test/?q=%s")
    monkeypatch.setattr("errand.browser.sites.SEARCH", {"search.test", "news.test"})
    script(words)
    other, turns = core.router.structured, []

    async def think(job, messages, schema, **k):
        if "actions" not in schema["properties"]:
            return await other(job, messages, schema, **k)
        turns.append(core.browser.place())
        if "search.test" in turns[-1]:
            return {"note": "Verify you are human is in the way. I need to click the checkbox.", "actions": [{"do": "click", "id": 2}]}, Reply(model="fake", provider="local")
        return {"note": "I see the results.", "actions": [{"do": "done", "text": "Found it."}]}, Reply(model="fake", provider="local")
    core.router.structured = think
    _, msg = await _say(core, None, "find " + words, "browse")
    steps = [json.loads(x["data"]) for x in core.db.all("SELECT data FROM steps WHERE kind='act'")]
    assert msg["content"] == "Found it." and "news.test" in core.browser.place() and "search.test" in core.walled
    assert not any(x.get("do") == "click" for x in steps) and not world.comments and sum("search.test" in t for t in turns) == words.startswith("picture")


async def test_a_check_the_user_asked_about_goes_to_the_user(core, script):
    """The model may not ask the user to describe the puzzle in the chat either: they get the browser."""
    script("http://news.test/", *[[{"do": "ask", "text": "The page shows a CAPTCHA. Which squares should I select?"}]] * 3)
    q, whys = asyncio.Queue(), []
    core.clients.add(q)
    chat = core.send(None, "look at news.test", "browse")
    while core.turns:
        try:
            e = await asyncio.wait_for(q.get(), 1)
        except TimeoutError:
            continue
        assert e.get("status") != "question"
        if e["type"] == "run" and e["status"] == "yours":
            whys.append(e["why"])
            await core.control("agent")
    assert len(whys) == 1 and "then press the button" in whys[0] and core.messages(chat)[-1]["meta"]["status"] == "unfinished"


async def test_it_carries_on_by_itself_once_the_check_is_passed(core, script):
    script("http://lab.test/sorry", [{"do": "done", "text": "Through."}])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "open lab.test/sorry", "browse")
    while core.turns:
        try:
            e = await asyncio.wait_for(q.get(), 1)
        except TimeoutError:
            continue
        if e["type"] == "run" and e["status"] == "yours":  # the user answers it in the browser, and presses nothing in the app
            await core.browser.tab.page.goto("http://lab.test/report")
    assert core.messages(chat)[-1]["content"] == "Through."


async def test_no_website_is_called_best_when_none_fits(core, script):
    script("http://shop.test/")
    other = core.router.structured

    async def judge(job, messages, schema, **k):
        if "pick" in schema["properties"]:
            return {"pick": 0, "why": "None fits."}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    core.router.structured = judge
    _, msg = await _say(core, None, "open the best website for a steel bottle", "browse")
    assert "none of them offers what you asked for" in msg["content"] and "I opened" not in msg["content"] and core.browser.place().startswith("http://search.test/")


async def test_an_ai_chat_is_asked_and_its_whole_answer_read(core, script, play):
    s = script("http://aichat.test/", [{"do": "type", "id": "Ask anything", "text": "How long is the Kaveri?", "enter": True}], [{"do": "done", "text": "ChatTest says about 805 km."}])
    msg, asked = await play("look at aichat.test and ask how long the Kaveri is", {"send": "yes"})
    assert msg["content"] == "ChatTest says about 805 km." and [a["kind"] for a in asked] == ["send"] and "from there to the sea." in s.prompts[1] and "An answer came" in s.prompts[1]


async def test_a_pdf_is_downloaded_after_asking(core, script):
    s = script("http://lab.test/report", [{"do": "click", "id": "Annual report"}], [{"do": "done", "text": "Here is the report."}])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "download the annual report from lab.test", "browse")
    asked = []
    while core.turns:
        try:
            e = await asyncio.wait_for(q.get(), 1)
        except TimeoutError:
            continue
        if e["type"] == "approval":
            asked.append(e["summary"])
            core.decide(e["id"], "yes")
    msg = core.messages(chat)[-1]
    assert asked == ["Download report.pdf"] and "report.pdf`" in msg["content"] and "Downloaded report.pdf" in s.prompts[1]


async def test_opening_a_site_is_all_that_happens(core, script):
    s = script("http://news.test/", [{"do": "click", "id": "Metro"}])
    _, msg = await _say(core, None, "open news.test", "browse")
    assert msg["content"] == "**Daily Test News** is open." and core.browser.place() == "http://news.test/" and not s.prompts
    _, msg = await _say(core, None, "open shop.test", "browse")  # a cookie notice is in the way, so the app rejects it first
    assert msg["content"] == "**ShopTest** is open." and not s.prompts and "cookies=no" in await core.browser.tab.page.evaluate("document.cookie")


async def test_the_known_sites_are_compared_when_the_search_is_no_use(core, script):
    script("http://shop.test/")
    other, picks = core.router.structured, [0, 2]

    async def judge(job, messages, schema, **k):
        if "pick" in schema["properties"]:
            return {"pick": picks.pop(0), "why": "It fits."}, Reply(model="fake", provider="local")
        if "sites" in schema["properties"]:
            assert "<<<" not in messages[-1]["content"]  # no page text reaches this question
            return {"sites": ["news.test", "wiki.test", "javascript:alert(1)"]}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    core.router.structured = judge
    _, msg = await _say(core, None, "open the best website about rivers", "browse")
    assert msg["content"].startswith("I opened **wiki.test** after comparing it with news.test") and "wiki.test" in core.browser.place()


async def test_a_stopped_task_can_be_carried_on(core, script):
    script("http://news.test/", [{"do": "ask", "text": "Which one?"}])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "look at news.test", "browse")
    while (await asyncio.wait_for(q.get(), 20)).get("status") != "question":
        pass
    await core.stop(chat)
    await core.browser.tab.page.goto("http://wiki.test/")
    _, msg = await _say(core, chat, "go back")
    assert msg["meta"].get("run") and core.browser.place() == "http://news.test/"


async def test_a_promise_to_open_something_is_kept(core, script):
    script("http://table.test/", [{"do": "done", "text": "There is a table."}])
    _, seen = await talk(core, "Book a table at Toscano tomorrow", Reply(text="I'll open the website for Toscano to check.", model="fake", provider="local"))
    assert seen[0] and core.messages(1)[-1]["content"] == "There is a table."


async def test_going_back_works_on_sites_that_change_pages_themselves(core, script):
    s = script("http://news.test/", [{"do": "done", "text": "Open."}])
    chat, _ = await _say(core, None, "look at news.test", "browse")
    await core.browser.tab.page.evaluate("history.pushState({}, '', '/two')")
    _, msg = await _say(core, chat, "go back")
    assert msg["content"] == 'I went back to "Daily Test News".' and core.browser.place() == "http://news.test/" and len(s.prompts) == 1


async def test_one_step_requests_are_recognised():
    assert not one_step("open the first one and tell me the date") and not one_step("play it, then pause") and one_step("ok now play the second one")
    assert [nth(x) for x in ("play the second one", "open the 3rd cooking video", "the top result", "wait a second", "the first of May")] == [2, 3, 1, 0, 0]
    assert [search_words(x) for x in ("ok now search for lofi music", "search python tutorial for beginners", "please search a red bag here")] == ["lofi music", "python tutorial for beginners", "a red bag"]
    assert wants_site("open the best website for learning python") and not wants_site("open the best website") and not wants_site("play the best video about cats") and not carries_on("open the best website to buy shoes")
    assert all(only_opens(t, p) for t, p in (("open yt", "https://www.youtube.com YouTube"), ("ok open the books.toscrape.com website", "x"), ("open hacker news", "https://news.ycombinator.com/ Hacker News"), ("go to google please", "x")))
    assert not any(only_opens(t, p) for t, p in (("open yt and play lofi", "YouTube"), ("open my orders", "x"), ("open the metro story", "http://news.test"), ("open google ai", "gemini.google.com"), ("search x", "x")))
    assert [ai_site(x) for x in ("open Google AI and ask why", "ask chatgpt and gemini", "open yt", "open ai studio", "news about gemini")] == ["https://gemini.google.com", "https://chatgpt.com", "", "https://aistudio.google.com", ""]
    assert ABOUT_IT.search("what is its population?") and ABOUT_IT.search("how long is this video") and not ABOUT_IT.search("what should I cook tonight?") and not ABOUT_IT.search("write a poem about it")
    assert not any(map(search_words, ("search for lofi and play the best one", "search the weather in Delhi", "what did you search?", "search for a phone and tell me the price")))


async def test_a_page_the_user_opened_by_hand_is_kept(core, script):
    s = script("http://lab.test/", [{"do": "done", "text": "On your page."}])
    await core.control("user")
    await core.browser.tab.page.goto("http://shop.test/")
    await core.control("agent")
    await _say(core, None, "which bottle is the cheapest", "browse")
    assert "shop.test is open" in s.prompts[0]


async def test_a_made_up_action_is_done_for_real(core, script):
    s = script("http://shop.test/", [{"do": "done", "text": "Open."}], [{"do": "done", "text": "Really looked."}])
    chat, _ = await _say(core, None, "look at shop.test", "browse")
    replies = ["I searched for bottles on the shop. There are many results."]

    async def call(job, messages, **kw):
        assert "Nothing has happened on any website since" in messages[-1]["content"]
        r = Reply(text=replies.pop(0), model="fake", provider="local")
        await kw["on_text"](r.text)
        return r
    core.router.call = call
    _, msg = await _say(core, chat, "the blue bottles please")
    assert msg["content"] == "Really looked." and msg["meta"]["run"] and len(s.prompts) == 2
    replies.append("I opened the shop for you.")
    _, msg = await _say(core, chat, "what did you do so far?")
    assert msg["content"] == "I opened the shop for you."
