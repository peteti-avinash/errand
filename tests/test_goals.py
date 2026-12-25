"""Goals with a number, counted by the program."""
import asyncio
import datetime as dt

import pytest

from errand import goals

DAY = dt.date(2026, 12, 24)


@pytest.mark.parametrize("text,verb,n,unit,start,until,per", [
    ("set a goal to read 12 books this year", "read", 12, "books", "2026-12-24", "2026-12-31", ""), ("set a goal to read 12 books in 2027", "read", 12, "books", "2027-01-01", "2027-12-31", ""), ("my goal is to save 50000 by march", "save", 50000, "", "2026-12-24", "2027-03-01", ""),
    ("make a goal to run 100 km this month", "run", 100, "km", "2026-12-24", "2026-12-31", ""), ("set a goal: practise guitar 5 hours a week", "practise", 5, "hours of guitar", "2026-12-24", "", "week"), ("set a goal to lose 5 kg by 1 june", "lose", 5, "kg", "2026-12-24", "2027-06-01", ""),
    ("set a goal to save rs 2 lakh in 6 months", "save", 200000, "", "2026-12-24", "2027-06-24", ""), ("set a goal to finish 3 courses by the end of january", "finish", 3, "courses", "2026-12-24", "2027-01-31", ""), ("set a goal to upload 4 videos a month", "upload", 4, "videos", "2026-12-24", "", "month"),
    ("set a goal to run 20 km next week", "run", 20, "km", "2026-12-28", "2027-01-03", ""), ("set a goal to write one letter every day", "write", 1, "letter", "2026-12-24", "", "day")])
def test_set(text, verb, n, unit, start, until, per):
    q = goals.read(text, DAY)
    assert (q["do"], q["verb"], q["n"], q["unit"], q["start"], q["until"], q["per"]) == ("set", verb, n, unit, start, until, per)


@pytest.mark.parametrize("text,do", [("set a goal to learn guitar", "vague"), ("my goals", "show"), ("how is my reading goal going", "show"), ("am i on track", "show"), ("delete my reading goal", "drop"), ("show my goals", "show")])
def test_other_words(text, do):
    assert goals.read(text, DAY)["do"] == do


@pytest.mark.parametrize("text", ["who scored the winning goal", "what is a smart goal", "set an alarm", "goal difference of arsenal", "my goal in life", "career goals for interview", "what are your goals", "i want to read 12 books", "how many goals did messi score"])
def test_something_else(text):
    assert goals.read(text, DAY) is None


def test_counting(core):
    day = [DAY]
    g = lambda: goals.Goals(core.db, "INR", day[0])

    def say(text):
        q = goals.read(text, day[0]) or g().meant(text)
        return g().do(q) if q else None
    assert "Read 12 books by 31 December 2027" in say("set a goal to read 12 books in 2027") and "It starts on 1 January 2027" in say("my goals")
    say("set a goal to save 50000 by 24 june"), say("set a goal to practise guitar 5 hours a week")
    day[0] = dt.date(2027, 1, 2)
    assert "1 of 12 books (8%)" in say("i finished one book") and "You are ahead" in say("i read another book") and "₹5,000 of ₹50,000 (10%)" in say("i saved 5000") and "2 of 5 hours of guitar (40%)" in say("i practised guitar for 2 hours")
    assert say("i read 20 pages") is None and say("i finished lunch") is None and say("i saved the file") is None and say("i ate 2 books") is None and say("i called mom 3 times") is None
    assert "4 of 12 books" in say("i have read 4 books so far") and "3 of 12 books" in say("remove 1 from my reading goal") and "4 of 12 books" in say("add one to my reading goal")
    assert "behind" not in say("my goals")
    day[0] = dt.date(2027, 9, 1)
    assert "4 of 12 books (33%). 122 days left: that takes about 2 books a month. You are behind." in say("my reading goal") and "The time was up on 24 June" in say("my goals") and "0 of 5 hours of guitar" in say("my goals")
    assert "**Done!**" in say("i read 8 books") and "Which goal" in say("delete my goal") and "Deleted: Read 12 books" in say("delete my reading goal") and "Read" not in say("my goals")
    assert "Give the goal a number" in say("set a goal to learn guitar")


async def _say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def test_in_the_chat(core, monkeypatch):
    async def call(*a, **k):
        raise AssertionError("no model is needed for this")
    monkeypatch.setattr(core.router, "call", call)
    chat, m = await _say(core, None, "set a goal to run 100 km in 3 months")
    assert m["meta"]["private"] and m["meta"]["tries"] == ["Put my goals on my home page"]
    _, m = await _say(core, chat, "i ran 5 km")
    assert "5 of 100 km (5%)" in m["content"] and core.db.one("SELECT count(*) n FROM log")["n"] == 1  # in the log and for the goal
    _, m = await _say(core, chat, "add 3 km to my running goal")
    assert "8 of 100 km" in m["content"]
    _, m = await _say(core, chat, "undo that")
    assert "Taken back" in m["content"] and "5 of 100 km" in m["content"]
    await _say(core, None, "put my goals on my home page")
    p = core.db.one("SELECT title, ask FROM panels")
    assert p == {"title": "My goals", "ask": "show my goals"}
    _, m = await _say(core, None, "my goals")
    assert "Run 100 km" in m["content"] and "tries" not in m["meta"]


async def test_without_goals_the_question_is_an_ordinary_one(core, monkeypatch):
    asked = []

    async def call(job, msgs, **k):
        asked.append(1)
        await k["on_text"]("With what?")
        from errand.models.base import Reply
        return Reply(text="With what?", model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    await _say(core, None, "am i on track")
    assert asked


@pytest.mark.parametrize("text,by", [("how much more per month", "month"), ("how much is that a week?", "week"), ("and per day", "day"), ("weekly?", "week"), ("how much should i save every month", "month"), ("how much is left", "all"), ("am i on track?", "all"), ("how many more to go", "all"), ("how much do i need to save per week", "week")])
def test_what_is_needed(text, by):
    assert goals.needs(text) == by


@pytest.mark.parametrize("text", ["how much does netflix cost per month", "how many calories per day", "how much water should i drink a day", "what is the time", "how much is gold", "per diem", "what happens every month", "how many people are left handed"])
def test_not_about_the_goal(text):
    assert not goals.needs(text)


async def test_a_question_right_after_a_goal(core):
    async def say(chat, text):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat, core.messages(chat)[-1]
    chat, _ = await say(None, "set a goal to save 20000 in 100 days")
    _, m = await say(chat, "i saved 2000")
    assert m["meta"]["goal"]
    _, m = await say(chat, "how much more per week")
    assert "a week" in m["content"] and "2,000 of" in m["content"] and m["meta"]["private"] and m["meta"]["goal"] == "need"
    _, m = await say(chat, "and per day?")
    assert "a day" in m["content"]
