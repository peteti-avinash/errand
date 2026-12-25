"""Messages that arrive while a task runs: a detail goes to the task, a new request gets its own answer afterwards, and nothing gets lost."""
import asyncio
import time

import pytest

from errand.agent.tools import SWITCH, another_matter, carries_nothing, its_own, recommends, wants_news
from errand.models.base import ModelError, Reply

NEWS = "What are the top technology stories today?"
HOTEL = "find a hotel in goa under 3000 for 2 nights"
DONE = {"do": "done", "text": "All read"}


@pytest.mark.parametrize("task,text,own", [
    *[(NEWS, t, True) for t in ("suggest best vacation places in 2026", "open youtube and play lofi", "who is the prime minister of japan", "can you also find cheap flights to goa", "write a mail to my boss that i am sick",
                                "remind me at 5 to call mom", "best laptops under 50000", "tell me a joke", "cheapest train to mumbai tomorrow")],
    *[(NEWS, t, False) for t in ("only from india", "what about sports", "make it short", "the second one", "use bbc not cnn", "no i meant phones", "are you done?", "thanks", "give me top 3", "how long will it take", "sports news also")],
    *[(HOTEL, t, True) for t in ("suggest good restaurants", "open flipkart")],
    *[(HOTEL, t, False) for t in ("with breakfast", "only 4 stars", "find one with a pool", "sort by price", "which is the cheapest", "book it", "is parking free", "not oyo", "show me hotels in kerala")]])
def test_a_new_request_or_a_detail(task, text, own):
    assert its_own(text, task) is own


def test_wording_of_news_and_suggestions():
    assert all(map(wants_news, (NEWS, "top stories", "latest headlines", "any breaking news", "what's happening in the world", "top 5 cricket news", "what's new in ai")))
    assert not any(map(wants_news, ("write a news story", "bedtime stories for kids", "what is happening in this video", "play news on youtube", "good news channel")))
    assert all(map(recommends, ("suggest best vacation places in 2026", "top 10 movies 2026"))) and not any(map(recommends, ("suggest names for my cat", "suggest best mouse 2026 and buy it")))
    assert SWITCH.match("stop it and search for hotels")["rest"] == "search for hotels" and not any(map(SWITCH.match, ("stop", "stop at the first result", "cancel it and book the other one", "leave the reviews out")))
    assert another_matter("suggest best vacation places in 2026", NEWS) and not another_matter("best mouse 2026", "open amazon") and not another_matter("tell me more about the first one", NEWS)


def test_an_address_may_name_a_page_but_carry_nothing():
    good = ("https://www.gadgets360.com/", "https://www.theverge.com/tech", "https://timesofindia.indiatimes.com/technology/tech-news")
    bad = ("http://pay.test/?data=secret", "https://evil.test/alice-secret-otp", "https://a123456.evil.test/", "https://user@evil.test/", "https://evil.test/#token", "https://evil.test:8080/")
    assert all(carries_nothing(u, "top technology stories") for u in good) and not any(carries_nothing(u, "top technology stories") for u in bad)


async def _until(core):
    while core.turns:
        await asyncio.gather(*core.turns.values(), return_exceptions=True)


async def _during(core, texts, task="Read shop.test", at="step"):
    """Starts a task and says something else as soon as it has done its first step."""
    q, sent = asyncio.Queue(), False
    core.clients.add(q)
    chat = core.send(None, task, "browse")
    while not sent:
        e = await asyncio.wait_for(q.get(), 30)
        if e["type"] == at:
            sent = True
            for t in texts:
                core.send(chat, t, "auto")
    return chat


def _answers(core, chat):
    return [(m["meta"].get("to"), m["content"]) for m in core.messages(chat) if m["role"] == "assistant"]


def _talk(core, asked):
    async def call(job, messages, **k):
        asked.append(messages)
        await k["on_text"]("Because of the cat.")
        return Reply(text="Because of the cat.", model="fake", provider="local")
    core.router.call = call


@pytest.fixture
def slow(script):
    return lambda *more: script("http://shop.test/", [{"do": "scroll", "text": "down"}], [{"do": "scroll", "text": "up"}], [{"do": "read"}], *more, [DONE])


async def test_a_new_request_during_a_task_is_answered_after_it(core, slow):
    s, asked = slow(), []
    _talk(core, asked)
    chat = await _during(core, ["tell me a joke about penguins"])
    assert [a.text for a in core.queued[chat]] == ["tell me a joke about penguins"]
    await _until(core)
    assert _answers(core, chat) == [(None, "All read"), ("tell me a joke about penguins", "Because of the cat.")]
    assert not any("penguins" in p for p in s.prompts) and not s.checked  # the task never saw it
    assert any("penguins" in m["content"] for m in asked[-1])


async def test_two_requests_are_answered_in_order_and_do_not_mix(core, slow):
    asked = []
    slow()
    _talk(core, asked)
    chat = await _during(core, ["tell me a joke about penguins", "write a poem about rivers"])
    await _until(core)
    assert [t for t, _ in _answers(core, chat)] == [None, "tell me a joke about penguins", "write a poem about rivers"]
    assert not any("rivers" in m["content"] for m in asked[-2]) and not core.queued and not core.at


async def test_a_detail_goes_to_the_task(core, slow):
    s = slow()
    chat = await _during(core, ["only the blue ones please"])
    await _until(core)
    assert any("only the blue ones" in p for p in s.prompts) and len(s.checked) == 1 and len(_answers(core, chat)) == 1


async def test_what_the_task_passed_over_is_asked_again(core, slow):
    s, asked = slow(), []
    s.still_open = True
    _talk(core, asked)
    chat = await _during(core, ["and penguins, why do they waddle"])
    await _until(core)
    assert [t for t, _ in _answers(core, chat)] == [None, "and penguins, why do they waddle"]


async def test_the_next_request_runs_even_if_the_task_fails(core, script):
    s, asked = script("http://shop.test/", [{"do": "scroll", "text": "down"}]), []
    plain = s.structured

    async def broken(job, messages, schema, **kw):
        if s.prompts and "actions" in schema["properties"]:
            await asyncio.sleep(0.2)
            raise ModelError("network", "Could not reach the model.")
        return await plain(job, messages, schema, **kw)
    core.router.structured = broken
    _talk(core, asked)
    chat = await _during(core, ["tell me a joke about penguins"])
    await _until(core)
    got = _answers(core, chat)
    assert len(got) == 2 and "Could not reach" in got[0][1] and got[1] == ("tell me a joke about penguins", "Because of the cat.")


async def test_stop_says_what_was_not_started(core, slow):
    slow()
    chat = await _during(core, ["tell me a joke about penguins"])
    await core.stop(chat)
    await _until(core)
    got = [c for _, c in _answers(core, chat)]
    assert got[0] == "*Stopped.*" and "did not start" in got[1] and "penguins" in got[1] and not core.queued and not core.dropped


async def test_stop_it_and_do_something_else(core, slow):
    slow()
    asked = []
    _talk(core, asked)
    chat = await _during(core, ["forget that, tell me a joke about penguins"])
    await _until(core)
    assert _answers(core, chat) == [(None, "*Stopped.*"), ("tell me a joke about penguins", "Because of the cat.")]


async def test_an_answer_to_a_question_is_never_queued(core, script):
    s = script("http://shop.test/", [{"do": "ask", "text": "Which colour?"}], [DONE])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "Read shop.test", "browse")
    while (e := await asyncio.wait_for(q.get(), 30))["type"] != "run" or e["status"] != "question":
        pass
    core.send(chat, "find something in green velvet", "auto")
    await _until(core)
    assert not core.queued and any("green velvet" in p for p in s.prompts) and len(_answers(core, chat)) == 1


async def test_a_new_request_while_the_user_drives_waits(core, slow):
    slow()
    asked = []
    _talk(core, asked)
    chat = await _during(core, [])
    await core.control("user")
    core.send(chat, "tell me a joke about penguins", "auto")
    assert core.queued[chat]
    await core.control("agent")
    await _until(core)
    assert [t for t, _ in _answers(core, chat)] == [None, "tell me a joke about penguins"]


async def test_the_screen_is_told_what_comes_next(core, slow):
    slow()
    _talk(core, [])
    q = asyncio.Queue()
    core.clients.add(q)
    await _during(core, ["tell me a joke about penguins"])
    await _until(core)
    items = [e["items"] for e in iter(lambda: q.get_nowait() if q.qsize() else None, None) if e["type"] == "queued"]
    assert items == [["tell me a joke about penguins"], []]


async def test_a_slow_cloud_model_gets_a_hint(core):
    core.keys.set("nvidia", "nvapi-abcdefghijklmnop1234")
    assert core._slow("nvidia", 70) == {"slow": 70, "who": "NVIDIA"} and core._slow("nvidia", 5) == {} and core._slow("local", 90) == {}


def test_the_newspaper_and_the_age_are_read_from_the_list():
    from errand.agent.loop import first_sentence, whose
    assert whose("Digit on MSN7h Apple data breach") == " (Digit, 7h ago)" and whose("India Today · 52m CCTV") == " (India Today, 52m ago)" and whose("CNN-News187h Nvidia") == " (CNN-News18, 7h ago)" and whose("4h She used her stipend") == ""
    assert first_sentence("The town turns 900. " + "It has a castle and a long wall. " * 9).endswith("wall.") and first_sentence("word " * 90).endswith("…")


async def test_a_link_under_an_empty_link_to_the_same_page_can_be_pressed(core, script, play, web):
    from errand.browser.session import Browser  # noqa: F401  (the page script is what is tested)
    await core.open_browser()
    page = core.browser.tab.page
    await page.set_content('<div style="position:relative;width:400px;height:90px"><a href="http://shop.test/x">A long title of a story</a><a href="http://shop.test/x" style="position:absolute;inset:0"></a></div>'
                           '<div style="position:relative;width:400px;height:90px"><a href="http://shop.test/y">Another story here</a><a href="http://shop.test/z" style="position:absolute;inset:0"></a></div>')
    snap = await core.browser.snapshot()
    gid = {t: g for g, t in snap.rows if g}
    first, other = (next(g for t, g in gid.items() if w in t) for w in ("A long title", "Another story"))
    assert not (await core.browser._point(first)).get("problem") and "in front" in (await core.browser._point(other))["problem"]


async def test_a_detail_goes_to_the_request_it_belongs_to(core, slow):
    """The news runs, a holiday waits. "Only in Europe" is about the holiday, "only shop.test prices" about the task."""
    slow()
    asked = []
    _talk(core, asked)
    chat = await _during(core, ["tell me a joke about penguins", "only in Europe", "only the prices of shop.test"])
    assert [a.text for a in core.queued[chat]] == ["tell me a joke about penguins", "only in Europe"] and core.run.heard == ["only the prices of shop.test"]
    await _until(core)
    said = [[m["content"] for m in x if m["role"] == "user" and "Note from the app" not in m["content"]] for x in asked if x[0]["role"] == "system" and len(x) > 2]
    assert [x[-1] for x in said][-2:] == ["tell me a joke about penguins", "only in Europe"]


async def test_a_detail_said_before_the_browser_is_open_counts(core, slow):
    s = slow()
    chat = core.send(None, "Read shop.test", "browse")
    core.send(chat, "only the steel ones", "auto")
    await _until(core)
    assert any("The user adds" in p and "only the steel ones" in p for p in s.prompts) and len(_answers(core, chat)) == 1


def _asked(core, text, n=1, **meta):
    for _ in range(n):
        cid = core.db.run("INSERT INTO chats(title,created,updated) VALUES(?,?,?)", text[:40], time.time(), time.time())
        core.add_message(cid, "user", text, **({"loop": 1} if meta.pop("loop", 0) else {}))
        core.add_message(cid, "assistant", "Here it is.", **meta)
    return cid


def test_the_start_page_knows_what_is_asked_often(core):
    _asked(core, "can u open my youtube studio", 2, run=1, status="done")
    _asked(core, "Open my YouTube Studio!", 1, run=2, status="done")
    _asked(core, "gold price today", 2, run=3, status="done")
    _asked(core, "tell me a joke")
    _asked(core, "log in with otp 482913", 3)
    _asked(core, "find a flight to goa", 3, run=4, status="unfinished")
    assert core.for_you()["usual"] == [{"text": "Open my YouTube Studio!", "mode": "auto"}, {"text": "gold price today", "mode": "browse"}]


def test_the_start_page_knows_what_was_left_unfinished(core):
    def run(cid, status, ago=60):
        core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,?,?,?)", cid, f"task {cid}", status, time.time() - ago)
    a, b, c = (_asked(core, f"look up thing {i}") for i in range(3))
    run(a, "unfinished")
    run(b, "failed")
    run(b, "done")  # it worked the second time
    run(c, "unfinished", 9 * 86400)
    assert core.for_you()["undone"] == [{"chat": a, "task": f"task {a}"}]


def test_a_news_box_with_two_stories():
    from errand.agent.loop import one_story, whose
    row = "NDTV · 23m Himachal Earthquake: 4.8-Magnitude Earthquake Hits Himachal 15+ news Hindustan Times · 4h HC stays the schemes ahead of polls"
    head, mine, by = one_story("NDTV · 23m Himachal Earthquake: 4.8-Magnitude Earthquake Hits Himachal 15+ news", row)
    assert head == "Himachal Earthquake: 4.8-Magnitude Earthquake Hits Himachal" and "HC stays" not in mine and whose(mine) == " (NDTV, 23m ago)"
    head, mine, by = one_story("wionews · Russian Army accuses Ukraine of breaking Christmas ceasefire 9+ news", "Mint · 3h Drought-hit rural households get 50 extra days wionews · Russian Army accuses Ukraine of breaking Christmas ceasefire 9+ news")
    assert head.startswith("Russian Army") and "Mint" not in mine and not whose(mine) and by == "wionews"
    plain = ("Apple data breach hits thousands", "Digit on MSN7h Apple data breach hits thousands. The company says ...")
    assert one_story(*plain) == (*plain, "") and whose(plain[1]) == " (Digit, 7h ago)"
