"""Things to do once, later: reminders, timers, alarms and other work."""
import asyncio
import datetime as dt
import time

import pytest

from errand import once
from errand.agent.loop import maker_of, page_name, priced
from errand.agent.tools import ABOUT_IT
from errand.core import Core
from errand.models.base import Reply

NOW = dt.datetime(2026, 12, 23, 15, 20).timestamp()  # a Wednesday


@pytest.mark.parametrize("text,when,task", [
    ("remind me in 1 minute to drink water", "at 15:21:00", "remind me to drink water"), ("remind me to call mom at 6", "at 18:00", "remind me to call mom"), ("remind me tomorrow at 9 to pay rent", "tomorrow at 09:00", "remind me to pay rent"),
    ("remind me on friday at 5 to submit the form", "on Friday 25 December at 17:00", "remind me to submit the form"), ("remind me on 2 jan to wish ravi", "on Saturday 2 January at 09:00", "remind me to wish ravi"),
    ("in half an hour remind me to check the oven", "at 15:50", "remind me to check the oven"), ("remind me in 2 hours and 30 minutes to leave", "at 17:50", "remind me to leave"), ("set a timer for 5 minutes", "at 15:25", "remind me that the timer for 5 minutes is over"),
    ("set a 10 minute timer for eggs", "at 15:30", "remind me that the timer for eggs is over"), ("set an alarm for 6 am", "tomorrow at 06:00", "remind me that it is time"), ("wake me up at 6:30", "tomorrow at 06:30", "remind me that it is time to get up"),
    ("set a reminder for tomorrow evening to buy milk", "tomorrow at 18:00", "remind me to buy milk"), ("at 6 pm tell me the news", "at 18:00", "tell me the news"), ("tomorrow at 8 send me the weather", "tomorrow at 08:00", "send me the weather"),
    ("remind me tonight to lock the door", "at 21:00", "remind me to lock the door")])
def test_when_and_what(text, when, task):
    x = once.read(text, NOW)
    assert (once.spoken(x["next"], NOW), x["task"]) == (when, task)


@pytest.mark.parametrize("text", ["find trains tomorrow at 9", "remind me every day at 9 to run", "tomorrow is my birthday", "weather tomorrow", "in 2019 who won the world cup", "at 18 can i vote", "what did i ask you to remind me", "tonight show timings in pune",
                                  "in 5 minutes i have a meeting, give me tips", "remind me what a noun is", "book a table for 4 at 8"])
def test_nothing_to_do_later(text):
    assert once.read(text, NOW) is None


@pytest.fixture
async def c(tmp_path, monkeypatch):
    c = Core(tmp_path)
    c.told = []

    async def none(*a, **k):
        raise AssertionError("no model is needed")

    async def tell(title, text, ring=False):
        c.told.append((title, text, ring))
    monkeypatch.setattr(c.router, "call", none)
    monkeypatch.setattr(c.router, "structured", none)
    monkeypatch.setattr(c, "_tell", tell)
    yield c
    await c.close()


async def _say(c, text, chat=None):
    chat = c.send(chat, text)
    await asyncio.gather(*c.turns.values())
    return chat, c.messages(chat)[-1]["content"]


async def test_a_reminder_comes_once(c):
    chat, said = await _say(c, "remind me in 10 minutes to drink water")
    x = c.db.one("SELECT * FROM loops")
    assert said.startswith(("I will remind you **at ", "I will remind you **tomorrow at 00:0")) and "“drink water”" in said and 590 < x["next"] - time.time() <= 600 and c.tick() is None
    c.db.run("UPDATE loops SET next=?", time.time() - 1)
    c.tick()
    await asyncio.gather(*c.turns.values())
    assert c.told == [("Reminder: drink water", "", True)] and not c.db.one("SELECT * FROM loops") and c.tick() is None


async def test_errand_was_closed_at_that_time(c):
    await _say(c, "remind me in 10 minutes to drink water")
    c.db.run("UPDATE loops SET next=?", time.time() - 7200)
    c.tick()
    await asyncio.gather(*c.turns.values())
    assert c.told[0][0] == "Reminder: drink water" and c.told[0][1].startswith("(this was for")


async def test_the_time_is_missing_or_over(c):
    chat, said = await _say(c, "remind me to drink water")
    assert said.startswith("When?") and not c.db.one("SELECT * FROM loops")
    _, said = await _say(c, "in 10 minutes", chat)
    assert "remind you" in said and "drink water" in said and c.db.one("SELECT task FROM loops")["task"] == "remind me to drink water"
    _, said = await _say(c, "cancel the reminder", chat)
    assert said.startswith("Stopped") and not c.db.one("SELECT active FROM loops")["active"]


def test_questions_about_the_open_page():
    """"What is the return policy", asked on a product page, went off to search the web, and came back with the number of days for something else."""
    assert all(ABOUT_IT.search(q) for q in ("what is the return policy", "whats the price", "what are the sizes and colours", "is there any warranty", "tell me the author", "what sizes are available", "which colours do they have", "is cash on delivery available"))
    assert not any(ABOUT_IT.search(q) for q in ("what is the price of iphone 17", "what is the capital of france", "what is the menu bar in linux", "what is available in pune", "which phones have the best camera", "is delivery free on amazon"))


def test_names_as_people_say_them():
    assert page_name("Sparx SM 414 Running Shoes For Men - Buy Sparx SM 414 Running Shoes For Men Online at Best") == "Sparx SM 414 Running Shoes For Men" and page_name("Hacker News") == "Hacker News" and page_name("Buy Milk Online") == "Milk Online"
    assert maker_of("Running Shoes For Men", "Sparx Running Shoes For Men ₹644") == "Sparx" and maker_of("FIRST Shoes", "Sponsored CAMPUS FIRST Shoes ₹1,279") == "CAMPUS"
    assert not any(maker_of(n, f) for n, f in (("HP 15 laptop", "Add to Compare HP 15 laptop ₹50,000"), ("Pen", "Bestseller 4.2 Pen ₹5"), ("Pen", "More Pen ₹5"), ("Sparx shoes", "Sparx Sparx shoes ₹5")))
    row = lambda *m: [n for n, *_ in priced([(i, f"Running Shoes {i}", f"{x} Running Shoes {i} ₹50{i}") for i, x in enumerate(m)], "")]
    assert row("Sparx", "asian", "Nivia") == ["Sparx Running Shoes 0", "asian Running Shoes 1", "Nivia Running Shoes 2"] and row("Open", "Open", "Open")[0] == "Running Shoes 0"  # a button above every name


@pytest.mark.parametrize("text,when,task", [
    ("remind me tomorrow at 7 pm that my exam is on 5 January", "24 19:00", "remind me my exam is on 5 January"), ("remind me tomorrow at 7 pm: my exam is on 5 January", "24 19:00", "remind me my exam is on 5 January"), ("remind me on Friday about the flight on 5 January", "25 09:00", "remind me the flight on 5 January"),
    ("remind me to book the ticket for 5 January tomorrow at 10", "24 10:00", "remind me to book the ticket for 5 January"), ("remind me tomorrow to call mom at 5 pm", "24 17:00", "remind me to call mom"), ("remind me to pay the rent on 5 January at 9 am", "05 09:00", "remind me to pay the rent"),
    ("remind me tomorrow at 6 pm about the morning meeting", "24 18:00", "remind me the morning meeting"), ("tomorrow at 9 send me the weather for 5 January", "24 09:00", "send me the weather for 5 January"), ("remind me in 2 hours that the match is tomorrow at 7 pm", "23 12:00", "remind me the match is tomorrow at 7 pm")])
def test_the_time_of_the_reminder_is_not_the_time_of_the_thing(text, when, task):
    import datetime as dt
    got = once.read(text, dt.datetime(2026, 12, 23, 10).timestamp())
    assert dt.datetime.fromtimestamp(got["next"]).strftime("%d %H:%M") == when and got["task"] == task


def test_a_date_after_by_is_not_a_clock():
    now = dt.datetime(2026, 12, 24, 10, 0).timestamp()
    assert dt.datetime.fromtimestamp(once.read("remind me to book the hall by 30 december", now)["next"]) == dt.datetime(2026, 12, 30, 9, 0)


EVE = dt.datetime(2026, 12, 24, 19, 30).timestamp()
SIX = dt.datetime(2026, 12, 25, 6, 0).timestamp()


@pytest.mark.parametrize("text, when", [("and on saturday too", ["26 06:00"]), ("saturday also", ["26 06:00"]), ("and at 10 am tomorrow also", ["25 10:00"]), ("same on sunday and monday", ["27 06:00", "28 06:00"]), ("one more at 6:30", ["25 06:30"]), ("another one on 28 december", ["28 06:00"]),
                                        ("at 7 and 8 also", ["25 07:00", "25 08:00"]), ("and in 2 hours", ["24 21:30"]), ("again in half an hour", ["24 20:00"]), ("wake me up on saturday too", ["26 06:00"]),
                                        ("thanks", []), ("and tell ravi too", []), ("and on saturday what is the weather", []), ("and every saturday", []), ("saturday", []), ("make it 7", [])])
def test_the_same_reminder_once_more(text, when):
    rows = once.another(text, "remind me to get up", SIX, EVE)
    assert [dt.datetime.fromtimestamp(x["next"]).strftime("%d %H:%M") for x in rows] == when and all(x["task"] == "remind me to get up" for x in rows)


@pytest.mark.parametrize("reply, asked, yes", [("I will remind you on Saturday too.", "and on saturday too", True), ("I've set a reminder for 10 am.", "also at 10", True), ("Your alarm is set for 6:00.", "alarm pls", True), ("Done! I'll wake you at 6.", "get me up at six", True),
                                               ("Dear Ravi, I will remind you tomorrow.", "write a message to ravi that i will remind him", False), ("Set the oven to 180 degrees.", "how to bake a cake", False), ("You can ask me for a reminder.", "what can you do", False)])
def test_a_promise_that_nobody_keeps(reply, asked, yes):
    assert once.promised(reply, asked) == yes


async def test_a_second_alarm_is_really_there(tmp_path):
    core = Core(tmp_path)

    async def call(job, messages, **k):
        text = "Sure! I will remind you on Sunday as well."
        await k["on_text"](text)
        return Reply(text=text, model="m", provider="local")
    core.router.call = call
    chat = core.send(None, "wake me up at 6 tomorrow")
    await asyncio.wait_for(core.turns[chat], 20)
    for t in ("and at 7 too", "and maybe when the sun is up"):
        core.send(chat, t)
        await asyncio.wait_for(core.turns[chat], 20)
    rows = core.db.all("SELECT * FROM loops WHERE active=1 ORDER BY next")
    assert [dt.datetime.fromtimestamp(x["next"]).strftime("%H:%M") for x in rows] == ["06:00", "07:00"] and rows[0]["task"] == rows[1]["task"]
    assert "I have not set anything yet" in core.messages(chat)[-1]["content"]
    await core.close()


@pytest.mark.parametrize("text, when", [("in 3 days at 11 am", "27 11:00"), ("in a week at 6 pm", "31 18:00"), ("in 2 days at 7:30", "26 07:30"), ("book a hotel for 2 days at 9 pm", "24 21:00"), ("in 3 days", "27 19:30"), ("in 2 hours", "24 21:30")])
def test_some_days_ahead_and_a_time(text, when):
    assert dt.datetime.fromtimestamp(once.moment(text, EVE)[0]).strftime("%d %H:%M") == when
