"""A question that took a long search is answered from the page that had the answer, the next time."""
import datetime as dt
import time

import pytest

from errand.agent.loop import Run
from errand.learn.ways import Ways, key

WIKI = "http://wiki.test/kaveri"


def test_the_same_question_in_other_words():
    assert key("whats the gold rate in Hyderabad today?") == key("Gold price Hyderabad") == key("tell me today's gold prices in hyderabad")
    assert key("gold price in hyderabad") != key("gold price in chennai") and key("gold price yesterday in hyderabad") != key("gold price in hyderabad") and key("iphone price hyderabad") != key("gold price hyderabad")


@pytest.mark.parametrize("task,url,seconds,ok", [
    ("gold price in hyderabad", "https://www.goodreturns.in/gold-rates/hyderabad.html", 33, True), ("gold price in hyderabad", "https://www.goodreturns.in/gold-rates/", 5, False), ("gold price in hyderabad", "https://www.bing.com/search?q=gold", 33, False),
    ("gold price in hyderabad", "https://news.test/gold-price-on-24-december-2026", 33, False), ("gold price in hyderabad", "https://news.test/story/98234511", 33, False), ("where is my order", "https://shop.test/orders", 33, False), ("gold price in hyderabad", "https://a.test/x?token=abc", 33, False),
    ("status of 9876543210", "https://a.test/x", 33, False), ("weather", "https://a.test/x", 33, False), ("gold price in hyderabad", "file:///etc/passwd", 33, False)])
def test_what_is_kept(core, task, url, seconds, ok):
    assert core.ways.keep(task, url, "", seconds) is ok and len(core.ways.all()) == ok


def test_twice_in_a_row_wrong_and_it_is_forgotten(core):
    core.ways.keep("gold price in hyderabad", "https://g.test/gold", "", 30)
    for well, left in ((False, 1), (True, 1), (False, 1), (False, 0)):
        if w := core.ways.find("whats the gold rate in hyderabad"):
            core.ways.went(w, well)
        assert len(core.ways.all()) == left
    today = dt.date(2026, 12, 24)
    assert Ways.old("Gold rate on 20 December 2026", today) and not Ways.old("Gold Rate Today (24 December 2026)", today) and not Ways.old("Gold rate in Hyderabad", today)


def thinks(monkeypatch, *answers):
    asked, left = [], list(answers)

    async def think(self, messages, schema=None, most=0, **kw):
        asked.append(messages[-1]["content"])
        if not left:
            raise AssertionError("one question too many")
        return {"answer": left.pop(0)}
    monkeypatch.setattr(Run, "think", think)
    return asked


async def test_straight_to_the_page_that_had_it(core, play, monkeypatch, world):
    core.ways.keep("how long is the kaveri river", WIKI, "", 30)
    asked = thinks(monkeypatch, "The Kaveri is a river in southern India.")
    await play("how long is the river Kaveri?")
    m = core.messages(1)[-1]
    assert "wiki.test" in m["content"] and "last time" in m["content"] and len(asked) == 1 and core.ways.all()[0]["used"] == 1
    assert not any(r[1] == "search.test" for r in world.requests)


async def test_a_page_without_the_answer_falls_back_to_the_search(core, play, monkeypatch, world):
    core.ways.keep("how long is the kaveri river", WIKI, "", 30)
    thinks(monkeypatch, "NOT HERE", "The Kaveri is a river in southern India.")
    await play("how long is the river Kaveri?")
    assert any(r[1] == "search.test" for r in world.requests) and "last time" not in core.messages(1)[-1]["content"] and core.db.one("SELECT failed FROM ways")["failed"] == 1


async def test_a_long_search_leaves_a_way_and_a_thumbs_down_takes_it(core):
    b = core.browser
    await b.start()
    q = "how long is the kaveri river"
    run = Run(core, None, q, q, clean=True, words=q)
    await b.open(WIKI)
    await run.look_again()
    text = await b.read(60000)
    run.usage["calls"] = 5
    run.trusted.add("search.test")  # what it opened itself, not what the user named
    core.db.run("UPDATE runs SET started=? WHERE id=?", time.time() - 40, run.id)
    await run.note_way("Something that is written nowhere: crocodiles flying elsewhere.")
    assert not core.ways.all()
    await run.note_way(text[:200])
    assert core.ways.all()[0]["url"] == WIKI
    core.ways.forget("How long is the Kaveri river?")
    assert not core.ways.all()
    core.db.run("UPDATE runs SET started=? WHERE id=?", time.time() - 3, run.id)
    await run.note_way(text[:200])
    assert not core.ways.all()  # it was quick anyway
