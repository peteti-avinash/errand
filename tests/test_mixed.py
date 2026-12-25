"""Reminders in Hindi and Telugu, a reminder before each of several days, and "he" after a debt."""
import asyncio
import datetime as dt

import pytest

from errand import loops, mixed, once, owed
from errand.agent.tools import NO_SEARCHING
from errand.models.base import Reply

NOW = dt.datetime(2026, 12, 24, 14, 0).timestamp()


@pytest.mark.parametrize("text,at,task", [
    ("mujhe kal subah 6 baje utha dena", "25 06:00", "it is time to get up"), ("repu poddunna 6 gantalaku lepu", "25 06:00", "it is time to get up"), ("कल सुबह 6 बजे उठा देना", "25 06:00", "it is time to get up"),
    ("రేపు ఉదయం 6 గంటలకు లేపు", "25 06:00", "it is time to get up"), ("10 minute baad yaad dilana ki gas band karna hai", "24 14:10", "gas band karna hai"), ("aadhe ghante baad yaad dila do", "24 14:30", "it is time"),
    ("saade 7 baje ka alarm laga do", "24 19:30", "it is time"), ("shaam ko 5 baje yaad dila dena doodh lena hai", "24 17:00", "doodh lena hai"), ("rendu gantala tarvata gurthu cheyyi amma ki call cheyyali", "24 16:00", "amma ki call cheyyali"),
    ("somvar ko 10 baje yaad dilana meeting hai", "28 10:00", "meeting hai")])
def test_a_reminder_in_hindi_or_telugu(text, at, task):
    x = once.read(mixed.later(text), NOW)
    assert dt.datetime.fromtimestamp(x["next"]).strftime("%d %H:%M") == at and x["task"].endswith(task)


def test_every_day_in_hindi():
    a = loops.read(mixed.later("roz raat 9 baje yaad dilana dawai leni hai"))
    assert (a["every"], a["at"], a["task"]) == (86400, "21:00", "remind me that dawai leni hai")


@pytest.mark.parametrize("text", ["kya tumhe yaad hai", "kal ka match kaisa tha", "remind me at 6 to call mom", "yaad rakhna ki meri behen ka naam Asha hai", "sort my photos lepakshi trip", "tumne mujhe yaad dilaya tha", "mujhe subah uthna pasand nahi hai"])
def test_other_words_are_left_alone(text):
    assert mixed.later(text) == ""


def test_one_day_before_each():
    told = "make a timetable for my exams: maths 5 jan, physics 8 jan, chemistry 11 jan"
    got = once.before_each("remind me one day before each", told, NOW)
    assert [dt.datetime.fromtimestamp(x["next"]).strftime("%d %b %H:%M") for x in got] == ["04 Jan 09:00", "07 Jan 09:00", "10 Jan 09:00"]
    assert got[0]["task"] == "remind me that Maths is tomorrow, on Tuesday 5 January"
    assert dt.datetime.fromtimestamp(once.before_each("remind me 2 days before each exam at 8 pm", told, NOW)[0]["next"]).strftime("%d %b %H:%M") == "03 Jan 20:00"
    assert once.before_each("remind me one day before each", "my exams are soon", NOW) == [] and once.before_each("remind me tomorrow", told, NOW) == []


def test_he_is_the_person_of_the_last_line():
    assert owed.named("how much does he owe me", "Kiran") == "how much does Kiran owe me" and owed.named("he paid back 200", "Kiran") == "Kiran paid back 200" and owed.named("i gave him 100", "Kiran") == "i gave Kiran 100"
    assert owed.named("what did ravi say", "Kiran") == "what did ravi say"


async def test_in_the_chat(core):
    async def call(job, msgs, **kw):
        await kw["on_text"]("Fine.")
        return Reply(text="Fine.", model="m", provider="p")
    core.router.call = call

    async def say(text, chat=None):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat, core.messages(chat)[-1]["content"]
    _, m = await say("mujhe kal subah 6 baje utha dena")
    x = core.db.one("SELECT * FROM loops ORDER BY id DESC")
    assert "remind you" in m and dt.datetime.fromtimestamp(x["next"]).strftime("%H:%M") == "06:00"
    chat, _ = await say("i lent 500 to kiran")
    await say("kiran paid back 200", chat)
    assert "300" in (await say("how much does he owe me", chat))[1] and "100" in (await say("he paid back 200", chat))[1]
    chat, _ = await say("my exams are maths 5 jan 2099, physics 8 jan 2099")
    _, m = await say("remind me one day before each", chat)
    assert m.startswith("2 reminders are set") and "Maths is tomorrow" in m and "Physics is tomorrow" in m
    assert core.db.one("SELECT COUNT(*) AS n FROM loops")["n"] == 3
    chat, _ = await say("wake me up tomorrow at 6 am")
    for words, at in (("actually 6:30", "06:30"), ("no, 7", "07:00"), ("5:45 instead", "05:45")):  # one alarm that moves, and no second one
        assert (await say(words, chat))[1].startswith("Changed.")
        assert [dt.datetime.fromtimestamp(x["next"]).strftime("%H:%M") for x in core.db.all("SELECT next FROM loops WHERE chat_id=?", chat)] == [at]


@pytest.mark.parametrize("text", ["compare a bus and a train to vijayawada, from what you know", "top 5 phones, don't search", "best biryani places in hyderabad without looking it up", "whats the price of gold, no need to google"])
def test_no_browser_when_the_user_wants_none(text):
    assert NO_SEARCHING.search(text)


@pytest.mark.parametrize("text", ["search for a mouse, don't search on amazon", "i don't know, search it", "what do you know about the web", "don't open the file"])
def test_these_words_do_not_forbid_the_browser(text):
    assert not NO_SEARCHING.search(text)
