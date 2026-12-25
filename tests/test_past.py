"""Looking back at what was asked, and writing without the browser."""
import asyncio
import datetime as dt

import pytest

from errand import notes
from errand.agent.tools import from_the_head, learns
from errand.models.base import Reply


def _ask(core, when: dt.date, text: str, meta: str = "{}"):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
    core.db.run("INSERT INTO messages(chat_id,role,content,meta,created) VALUES(?,'user',?,?,?)", chat, text, meta, dt.datetime.combine(when, dt.time(12)).timestamp())


def test_what_was_asked(core):
    today, day = dt.date.today(), dt.timedelta(1)
    monday = today - dt.timedelta(today.weekday())
    _ask(core, monday - 7 * day, "best mixer")
    _ask(core, monday - 5 * day, "poem on rain")
    _ask(core, monday - 5 * day, "check the price", '{"loop": 3}')
    _ask(core, today, "flip a coin")
    say = lambda t: notes.of_day(t, core.db, 0)
    last = say("what did i ask you last week")
    assert last.index("best mixer") < last.index("poem on rain") and "**Monday, " in last and "**Wednesday, " in last and "coin" not in last and "check the price" not in last
    assert "flip a coin" in say("what did i ask you this week") and "flip a coin" in say("what did we talk about today") and "flip a coin" in say("what did i ask this month")
    assert "nothing" in say("what did i ask you yesterday") or today.weekday() in (3, 0)
    name = f"{today - 7 * day:%A}"  # the day of this name before today, not today itself
    assert "coin" not in say(f"what did i ask you on {name}") and say("what did i ask my teacher") == "" and say("what did i ask you to do") == ""


def test_nothing_asked(core):
    say = lambda t: notes.of_day(t, core.db, 0)
    assert say("what did i ask you yesterday") == "You asked me nothing yesterday." and say("what did i ask you today") == "You asked me nothing else today." and say("what did i ask you last week") == "Last week you asked me nothing."


@pytest.mark.parametrize("text", ["i want to learn guitar, make a weekly plan", "make a study timetable for my exams", "write a poem about rain", "give me a workout routine", "teach me how to juggle", "create a diet plan for weight loss", "write a leave letter to my teacher", "suggest birthday gift ideas"])
def test_written_from_the_head(text):
    assert from_the_head(text)


@pytest.mark.parametrize("text", ["find free guitar courses online and make a plan", "make a budget plan with hotel prices", "write a message to ravi on whatsapp and send it", "plan a trip to goa", "what is the plan of the government", "make a list of the latest phones", "give me ideas from youtube for my channel", "who won the match", "make a plan with flights from hyderabad", "check amazon.in and write a list"])
def test_this_may_need_the_web(text):
    assert not from_the_head(text)


async def test_the_browser_is_not_offered_for_a_plan(core, monkeypatch):
    offered = []

    async def call(job, msgs, tools=None, **k):
        offered.append([t["name"] for t in tools or []])
        await k["on_text"]("Week 1: chords.")
        return Reply(text="Week 1: chords.", model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    for text in ("i want to learn guitar, make a weekly plan", "teach me python", "write a poem about rain", "tell me something about guitars"):
        await asyncio.wait_for(core.turns[core.send(None, text)], 20)
    assert ["browse_web" in o for o in offered] == [False, False, False, True] and all("remember" in o for o in offered)


def test_courses_are_looked_up_when_they_are_asked_for():
    assert learns("i want to learn guitar") and learns("teach me python") and not learns("i want to learn guitar, find free courses") and not learns("learn about jobs near me") and not learns("teach me python with youtube videos")


def test_ages_and_birthdays_come_from_the_notes():
    import datetime as dt
    from errand import notes
    day, rows = dt.date(2026, 12, 24), [{"text": "Wife's birthday is 3 March"}, {"text": "My brother Ravi was born on 1 January 1999"}, {"text": "The user was born on 5 May 2001."}]
    say = lambda t, on=day: notes.birthday(t, rows, on)
    assert say("how old am i?") == "You are **25**, born on 5 May 2001." == say("what is my age") and "**26**" in say("how old am i", dt.date(2027, 5, 5)) and "Happy birthday" in say("how old am i", dt.date(2027, 5, 5))
    assert say("when is my birthday") == "Your birthday is **in 132 days**, on Wednesday, 5 May 2027. You turn 26." and "**in 69 days**" in say("how many days until my wife's birthday")
    assert say("how old is my brother") == "Your brother is **27**, born on 1 January 1999."
    for t in ("how old is my wife", "when is my mom's birthday", "how old is my phone", "when is my flight", "my birthday is 5 may"):
        assert not say(t), t
    assert not notes.birthday("how old am i", rows[:2], day)
