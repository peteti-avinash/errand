"""Watching: a loop that looks quietly until something has happened, tells the user once, and stops."""
import asyncio

import pytest

from errand import loops, watch
from errand.core import Core
from errand.models.base import ModelError, Reply


@pytest.mark.parametrize("text,task,until", [
    ("keep checking the price of iphone 17 until it is under 50000, then tell me", "price of iphone 17", "it is under 50000"),
    ("tell me when the iphone 17 drops below 50,000", "price of iphone 17", "it drops below 50,000"),
    ("let me know when the ps6 is back in stock on amazon", "check whether the ps6 is back in stock on amazon", "it is back in stock on amazon"),
    ("alert me if gold rate goes above 1.3 lakh", "gold rate", "it goes above 1.3 lakh"), ("tell me when it drops below 50000", "price of pixel 11", "it drops below 50000"),
    ("let me know when gta 6 is released", "check whether gta 6 is released", "it is released"), ("watch the ssc result page until it is declared", "ssc result page", "it is declared"),
    ("keep looking for a flat in pune until you find one under 20000", "a flat in pune under 20000", "there is one under 20000")])
def test_what_is_watched(text, task, until):
    assert watch.read(text, "price of pixel 11?") == {"task": task, "until": until}


@pytest.mark.parametrize("text", ["tell me when the match starts", "tell me when gta 6 is released", "keep playing music until i say stop", "check the news until 6 pm", "tell me when the next train to mumbai leaves", "tell me if it will rain tomorrow",
                                  "let me know what you think", "write a story about a man who waits until it is under 5 degrees", "is iphone 17 under 50000?", "keep checking the news until tomorrow", "tell me when to use a comma"])
def test_what_is_not(text):
    assert watch.read(text, "price of pixel 11") is None


def test_it_needs_to_know_what_it_is():
    assert watch.read("tell me when it drops below 50000") is None


@pytest.mark.parametrize("until,answer,value", [("it drops below 50,000", "₹82,900 at Apple. EMI ₹3,450, ₹5,000 off", None), ("it is under 50000", "₹49,999 on Flipkart, ₹62,900 on Amazon", 49999), ("it is under 50000", "It costs ₹50,000", None),
    ("it falls to 60000", "₹60,000 now", 60000), ("it crosses 100000", "Bitcoin is at $1,02,500", 102500), ("it goes above 1.3 lakh", "₹1,25,250 per 10 g", None), ("it rises above 110", "112.4 per litre on 23 December 2026", 112.4), ("it is declared", "₹5", None)])
def test_the_figures_decide(until, answer, value):
    assert watch.reached(until, answer) == value


def test_the_proof_has_to_stand_in_the_answer():
    assert watch.shown("in stock again", "The PS6 is **in stock** again at Amazon.") and not watch.shown("in stock now", "Out of stock.") and not watch.shown("", "x")


@pytest.fixture
async def c(tmp_path, monkeypatch):
    c = Core(tmp_path)
    c.found, c.judged, c.told = ["₹82,900 on Amazon."], {"happened": True, "words": "₹49,999 on Flipkart"}, []

    async def browse(chat_id, task, said, **k):
        assert k["fresh"]
        text = c.found.pop(0) if len(c.found) > 1 else c.found[0]
        if isinstance(text, Exception):
            raise text
        c.add_message(chat_id, "assistant", text, run=1, status="done" if "₹" in text or "stock" in text else "unfinished")
        return "done"
    monkeypatch.setattr(c, "_browse", browse)

    async def structured(job, messages, schema, **k):
        c.asked = getattr(c, "asked", 0) + 1
        return c.judged, Reply(model="m", provider="local")
    monkeypatch.setattr(c.router, "structured", structured)

    async def tell(title, text, ring=False):
        c.told.append((title, text))
    monkeypatch.setattr(c, "_tell", tell)
    yield c
    await c.close()


async def _look(c, chat):
    c.db.run("UPDATE loops SET next=1")
    c.tick()
    await asyncio.gather(*c.turns.values())
    return [m["content"] for m in c.messages(chat)]


async def test_quiet_until_it_happens_then_it_stops(c):
    chat = c.send(None, "keep checking the price of iphone 17 every 2 hours until it is under 50000, then tell me")
    await asyncio.gather(*c.turns.values())
    x = c.db.one("SELECT * FROM loops")
    assert (x["task"], x["until"], x["every"], x["mode"], loops.in_words(x)) == ("price of iphone 17", "it is under 50000", 7200, "browse", "every 2 hours, until it is under 50000")
    for _ in range(3):
        said = await _look(c, chat)
        assert len(said) == 5 and said[3] == "₹82,900 on Amazon." and said[4].startswith("Not yet. I look again")  # the chat does not fill up
    assert not c.told and not getattr(c, "asked", 0)  # the figures said no, so no model was asked
    c.found = ["₹49,999 on Flipkart, ₹62,900 on Amazon."]
    said = await _look(c, chat)
    assert said[-1].startswith("**It has happened: price of iphone 17: it is under 50000.**") and "₹49,999 on Flipkart" in said[-1]
    assert c.told == [("Errand: price of iphone 17", said[-1])] and not c.db.one("SELECT active FROM loops")["active"]
    assert await _look(c, chat) == said  # it is over


async def test_a_model_that_wants_to_please_is_not_believed(c):
    chat = c.send(None, "let me know when the ps6 is back in stock")
    await asyncio.gather(*c.turns.values())
    assert "I will check every 3 hours whether the ps6 is back in stock." in c.messages(chat)[-1]["content"]
    c.found, c.judged = ["Out of stock everywhere."], {"happened": True, "words": "back in stock at Croma"}
    assert (await _look(c, chat))[-1].startswith("Not yet")
    c.judged = {"happened": False, "words": "Out of stock"}
    assert (await _look(c, chat))[-1].startswith("Not yet")
    c.found, c.judged = ["It is back in stock at Croma."], {"happened": True, "words": "back in stock at Croma"}
    assert (await _look(c, chat))[-1].startswith("**It has happened: the ps6 is back in stock.**") and len(c.told) == 1


async def test_errors_and_the_end_of_patience(c):
    chat = c.send(None, "tell me when the iphone 17 drops below 50000")
    await asyncio.gather(*c.turns.values())
    c.db.run("UPDATE loops SET created=1")
    assert "30 days" in (await _look(c, chat))[-1] and not c.db.one("SELECT active FROM loops")["active"] and len(c.told) == 1
    c.db.run("UPDATE loops SET active=1, created=9e9")
    c.found = [ModelError("network", "No connection.")]
    for _ in range(3):
        await _look(c, chat)
    assert not c.db.one("SELECT active FROM loops")["active"] and "failed three times" in c.messages(chat)[-1]["content"]


async def test_an_older_program_kept_its_loops(tmp_path):
    from errand.db import DB
    d = DB(tmp_path / "x.db")
    d.run("ALTER TABLE loops DROP COLUMN until")
    d.run("INSERT INTO chats(title,created,updated) VALUES('x',1,1)")
    d.run("INSERT INTO loops(chat_id,task,mode,every,next,created) VALUES(1,'news','auto',3600,1,1)")
    d.conn.close()
    assert DB(tmp_path / "x.db").one("SELECT * FROM loops")["until"] is None


def test_keep_checking_is_an_order_to_repeat():
    a = loops.read("keep checking the price of gold every 2 hours")
    assert a["every"] == 7200 and a["task"] == "check the price of gold"
    assert loops.read("they keep checking my bag every day") is None


def test_the_morning_is_not_two_at_night():
    from errand.agent.dates import part_of_day
    assert "05:00 to 12:00" in part_of_day("train from pune to mumbai tomorrow morning") and part_of_day("good morning") == "" and part_of_day("train to pune") == ""
