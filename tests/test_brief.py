"""The morning brief: weather, what is on today and what was left, all put together by code, then the news."""
import asyncio
import time
from datetime import datetime

import httpx
import pytest

from errand.agent.tools import BRIEF
from errand.core import Core
from tests.test_weather import server


@pytest.fixture
async def brief(tmp_path, monkeypatch):
    c = Core(tmp_path, transport=httpx.MockTransport(server))
    c.asked = []

    async def browse(chat_id, task, said, **k):
        c.asked.append((task, k.get("skill") and k["skill"]["name"]))
        c.add_message(chat_id, "assistant", "The news.", run=1, status="done", **({"loop": 1} if k.get("fresh") and c.looping else {}))
        return "done"
    c.looping = False
    monkeypatch.setattr(c, "_browse", browse)

    async def no_model(*a, **k):
        raise AssertionError("a brief needs no AI before the news")
    monkeypatch.setattr(c.router, "call", no_model)
    yield c
    await c.close()


async def ask(c, text, chat=None):
    chat = c.send(chat, text)
    await asyncio.gather(*c.turns.values())
    return [m["content"] for m in c.messages(chat) if m["role"] == "assistant"], chat


async def test_the_whole_brief(brief):
    now = time.time()
    brief.db.run("INSERT INTO memories(text,created) VALUES('I live in Hyderabad',1)")
    old = brief.db.run("INSERT INTO chats(title,created,updated) VALUES('x',?,?)", now, now)
    brief.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,'find a quiet hotel','unfinished',?)", old, now - 60)
    old = brief.db.run("INSERT INTO chats(title,created,updated) VALUES('y',?,?)", now, now)
    late = datetime.now().replace(hour=23, minute=58, second=0).timestamp()
    for task, every, nxt, on in (("pay the rent", 86400, late, 1), ("tell me the time", 300, late, 1), ("next week", 86400, now + 9 * 86400, 1), ("switched off", 86400, late, 0)):
        brief.db.run("INSERT INTO loops(chat_id,task,mode,every,next,active,created) VALUES(?,?,'auto',?,?,?,1)", old, task, every, nxt, on)
    (first, news), _ = await ask(brief, "Give me my morning brief")
    assert first.startswith("**Good ") and "Hyderabad" in first and "- 23:58: pay the rent" in first and "- Not finished: find a quiet hotel" in first
    assert not any(x in first for x in ("tell me the time", "next week", "switched off")) and news == "The news." and brief.asked == [("What are the main news stories today?", "news-brief")]


async def test_it_does_not_know_where_the_user_lives(brief):
    (first, _), _ = await ask(brief, "morning brief")
    assert "Tell me once where you live" in first and "**Today**" not in first


async def test_the_weather_service_is_away(brief):
    brief.db.run("INSERT INTO memories(text,created) VALUES('I live in Nowhereville',1)")
    out, _ = await ask(brief, "my brief")
    assert len(out) == 2 and "wrong" not in out[0]


async def test_every_morning(brief):
    _, chat = await ask(brief, "morning brief")
    out, _ = await ask(brief, "do this every morning at 8", chat)
    x = brief.db.one("SELECT * FROM loops")
    assert x["task"] == "morning brief" and x["at"] == "08:00" and "every day at 08:00" in out[-1]
    told, brief.looping = [], True

    async def tell(title, text, ring=False):
        told.append((title, text))
    brief._tell = tell
    brief.db.run("UPDATE loops SET next=1")
    brief.tick()
    await asyncio.gather(*brief.turns.values())
    assert told == [("Errand: morning brief", "The news.")] and "morning brief" not in brief.messages(chat)[-2]["content"]


@pytest.mark.parametrize("text,yes", [("give me my morning brief", 1), ("brief me", 1), ("what did i miss today?", 1), ("can u give me the daily briefing", 1), ("todays brief", 1),
    ("news brief", 0), ("write a brief for my designer", 0), ("give me a brief summary of this page", 0), ("brief history of india", 0), ("brief me on quantum computing", 0)])
def test_who_asks_for_it(text, yes):
    assert bool(BRIEF.match(text)) == bool(yes)
