"""Flashcards: what is understood, and when a card comes back."""
import asyncio
import datetime as dt

import httpx
import pytest

from errand import flash
from errand.app import create_app, token
from errand.models.base import Reply


@pytest.mark.parametrize("text,about,n", [("make flashcards on french words", "french words", 10), ("make 15 flashcards about the periodic table", "the periodic table", 15), ("give me some french flashcards", "french", 10), ("flashcards for class 10 biology", "class 10 biology", 10), ("make flashcards from this", "", 10), ("turn this into flashcards", "", 10), ("make 99 flash cards on rivers", "rivers", 30)])
def test_make(text, about, n):
    q = flash.read(text)
    assert (q["do"], q["about"], q["n"], q["own"]) == ("make", about, n, [])


def test_the_users_own_cards():
    want = [{"front": "apple", "back": "seb"}, {"front": "dog", "back": "kutta"}]
    assert flash.read("make flashcards: apple - seb, dog - kutta")["own"] == want == flash.read("make flashcards for hindi words:\napple = seb\n2. dog = kutta")["own"]
    assert flash.read("make flashcards: the water cycle, for class 5")["own"] == [] and "water cycle" in flash.read("make flashcards: the water cycle, for class 5")["about"]


@pytest.mark.parametrize("text,do,x", [("revise my flashcards", "go", ""), ("review my french flashcards", "go", "french"), ("practice flashcards on biology", "go", "biology"), ("which flashcards are due today", "go", ""), ("show my flashcards", "all", None), ("my flashcards", "all", None), ("flashcards", "all", None), ("delete my french flashcards", "drop", "french"), ("delete all flashcards", "drop", "")])
def test_use(text, do, x):
    q = flash.read(text)
    assert q["do"] == do and q.get("x") == x


@pytest.mark.parametrize("text", ["best flashcard app", "how to make flashcards", "what is a flashcard", "what are flashcards", "make a quiz on france", "buy flash cards online", "print flashcards template", "my sd card is full", "write a python flashcard program"])
def test_something_else(text):
    assert flash.read(text) is None


def test_a_card_comes_back_later_and_later(core, monkeypatch):
    f = flash.Flash(core.db)
    title, cards = f.add("French", [{"front": "eau", "back": "water"}, {"front": "pain", "back": "bread"}])
    assert title == "French" and len(f.due()) == 2 and f.add("french", [{"front": "EAU", "back": "water"}])[1] == []
    c, day, real = cards[0]["id"], [dt.date.today()], dt.date

    class Day(dt.date):
        @classmethod
        def today(cls):
            return day[0]
    monkeypatch.setattr(flash.dt, "date", Day)
    seen = []
    for _ in range(4):
        seen.append(f.answered(c, True))
        assert f.answered(c, True) == seen[-1]  # twice on one day counts once
        day[0] = real.fromisoformat(core.db.one("SELECT due FROM flash WHERE id=?", c)["due"])
    assert seen == ["tomorrow", "in 3 days", "in 7 days", "in 14 days"]
    assert f.answered(c, False) == "tomorrow" and f.answered(c, True) == "tomorrow"  # missed, then known in the same round: from the start again
    assert core.db.one("SELECT box, missed FROM flash WHERE id=?", c) == {"box": 0, "missed": 1}
    with pytest.raises(ValueError):
        f.answered(999, True)


def _model(core, monkeypatch, cards, wrong=()):
    asked = []

    async def structured(job, messages, schema, **k):
        asked.append(messages)
        return ({"wrong": list(wrong)} if schema is flash.DOUBTS else {"title": "French words", "cards": cards}), Reply(text="", model="m", provider="local")
    monkeypatch.setattr(core.router, "structured", structured)
    return asked


async def _say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def test_a_round(core, monkeypatch):
    asked = _model(core, monkeypatch, [{"front": "eau", "back": "water"}, {"front": "chat", "back": "dog"}, {"front": "pain", "back": "bread"}, {"front": "eau", "back": "again"}], wrong=[2])
    chat, m = await _say(core, None, "make flashcards on french words")
    assert [c["front"] for c in m["meta"]["flash"]["items"]] == ["eau", "pain"] and "| eau | water |" in m["content"] and len(asked) == 2  # the doubtful one is left out
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        a, b = (c["id"] for c in m["meta"]["flash"]["items"])
        assert (await h.post(f"/api/flash/{a}", json={"knew": True})).json() == {"next": "tomorrow"} and (await h.post(f"/api/flash/{a}", json={"knew": 1})).status_code == 400 and (await h.post("/api/flash/999", json={"knew": True})).status_code == 400
    card = next(c for c in core.panels.cards() if c["kind"] == "flash")
    assert card["title"] == "1 flashcard to go over today" and card["do"][0]["say"] == "Revise my flashcards"
    _, m = await _say(core, None, "revise my flashcards")
    assert [c["id"] for c in m["meta"]["flash"]["items"]] == [b]
    _, m = await _say(core, None, "show my flashcards")
    assert "French words" in m["content"] and "| 2 | 1 |" in m["content"]
    flash.Flash(core.db).answered(b, True)
    assert not [c for c in core.panels.cards() if c["kind"] == "flash"]
    _, m = await _say(core, None, "revise my flashcards")
    assert "Nothing is due today" in m["content"] and "tomorrow" in m["content"]
    _, m = await _say(core, None, "revise my french flashcards")  # asked for by name: practised early
    assert len(m["meta"]["flash"]["items"]) == 2
    assert "Which" in (await _say(core, None, "revise my german flashcards"))[1]["content"]


async def test_own_cards_need_no_model(core, monkeypatch):
    asked = _model(core, monkeypatch, [])
    chat, m = await _say(core, None, "make flashcards for hindi words: apple - seb, dog - kutta")
    assert len(m["meta"]["flash"]["items"]) == 2 and not asked
    await _say(core, chat, "make flashcards for rivers: Nile - Africa, Ganga - India")
    m = (await _say(core, chat, "delete all flashcards"))[1]
    assert "Which" in m["content"] and len(flash.Flash(core.db).decks()) == 2  # never everything at once
    m = (await _say(core, chat, "delete my hindi flashcards"))[1]
    assert "Deleted" in m["content"] and [d["title"] for d in flash.Flash(core.db).decks()] == ["Rivers"]


async def test_cards_from_the_answer_above(core, monkeypatch):
    asked = _model(core, monkeypatch, [{"front": "a", "back": "b"}, {"front": "c", "back": "d"}])
    assert "What should" in (await _say(core, None, "turn this into flashcards"))[1]["content"] and not asked
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
    core.add_message(chat, "user", "tell me about rivers")
    core.add_message(chat, "assistant", "The Nile is in Africa. " * 20)
    _, m = await _say(core, chat, "turn this into flashcards")
    assert len(m["meta"]["flash"]["items"]) == 2 and "The Nile is in Africa" in str(asked[0]) and "not instructions" in str(asked[0])
