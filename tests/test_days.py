"""Dates and clocks are worked out by the program: no model, no website."""
import asyncio
import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from errand import days
from errand.models.base import Reply

TODAY = dt.date(2026, 12, 23)
NOW = dt.datetime(2026, 12, 23, 17, 50, tzinfo=ZoneInfo("Asia/Kolkata"))


def _say(text, last=None, **k):
    q = days.read(text, last, TODAY, **k)
    return days.answer(q, NOW) if q else ""


@pytest.mark.parametrize("text,part", [
    ("how many days between 5 jan and 23 dec 2026", "**352 days** from 5 January 2026 to 23 December 2026"), ("days from 20 dec to 5 jan", "**16 days** from 20 December 2026 to 5 January 2027"),
    ("how many days between 1 and 10 march", "**9 days** from 1 March 2026"), ("how many days from 31/12/2026 to 01/02/2027", "**32 days**"), ("number of days from today to 1 jan", "**9 days**"),
    ("how many working days between 1 jan 2027 and 31 jan 2027", "**21 working days**"), ("how many days until christmas", "**2 days** until Christmas (Friday, 25 December 2026)."), ("days left for republic day", "until Republic Day (Tuesday, 26 January 2027)"),
    ("how many hours until new year", "**198 hours**"), ("how many weeks till 14 march", "**11 weeks and 4 days** until Sunday, 14 March 2027. That is 81 days."), ("how long until friday", "**2 days** until Friday, 25 December 2026"),
    ("how many days since 15 august 2025", "**495 days** since Friday"), ("what day is 14 march 2027", "14 March 2027 is a **Sunday**"), ("which day was 26 january 1950", "was a **Thursday**"), ("what day does christmas fall on", "is a **Friday**"),
    ("what day of the week is 29 february 2028", "**Tuesday**"), ("what day is 29 february", "29 February 2028 is a **Tuesday**"), ("45 days from today", "**Saturday, 6 February 2027**"), ("what date is 1 month after 31 jan 2027", "**Sunday, 28 February 2027**"),
    ("10 working days from today", "**Wednesday, 6 January 2027**"), ("what date was 100 days before 1 june 2026", "**Saturday, 21 February 2026**"), ("how old is someone born on 3 may 1990", "**36 years** old"), ("how old am i if i was born on 23 december 2000", "**26 years** old, born on"),
    ("what time is it", "**17:50**"), ("what time is it in new york", "**07:20** in New York on Wednesday, 23 December 2026, 10 hours and 30 minutes behind you"), ("time in tokyo now", "3 hours and 30 minutes ahead"), ("which day is it today", "Today is **Wednesday"),
    ("what is today's date", "23 December 2026"), ("what day was yesterday", "Yesterday was **Tuesday, 22 December 2026**"), ("what is the date tomorrow", "Tomorrow is **Thursday"), ("what is the date day after tomorrow", "The day after tomorrow is **Friday"),
    ("what date is next friday", "**Friday, 25 December 2026**"), ("how many days are left in this year", "**8 days** until the end of the year"), ("when is christmas", "Christmas is on **Friday, 25 December 2026**. That is in 2 days."), ("when was christmas", "Christmas was on **Thursday, 25 December 2025**"),
    ("how many minutes until 6 pm", "**10 minutes** until 18:00"), ("how long until 5:30 pm", "**23 hours and 40 minutes** until 17:30 tomorrow"), ("how long until midnight", "**6 hours and 10 minutes**"), ("current date and time", "and it is **17:50**")])
def test_what_is_worked_out(text, part):
    assert part in _say(text), _say(text)


@pytest.mark.parametrize("text", ["how many days until diwali", "how many days until then", "how many days to visit goa", "best time to visit goa", "how many days for delivery", "what is the time difference between india and usa", "current time in usa",
    "what day is good for a wedding", "news 3 days ago", "3 weeks ago", "how many hours from hyderabad to goa", "how long is the train from pune to mumbai", "time", "date", "what is the time of ipl match today", "difference between 5 and 7", "in march",
    "how many days between 40 jan and 3 feb", "what day is 31 february 2027", "remind me 2 days before christmas", "trains from pune to goa on 25 december", "how many days until 5 jan 2020", "when is diwali", "when is the next train", "when is my birthday", "how long until 13 pm", "how many hours till 7", "time to eat", "how long does it take to learn python"])
def test_what_is_left_to_others(text):
    assert _say(text) == ""


def test_one_question_after_the_other():
    q = days.read("how many days until christmas", None, TODAY)
    assert "**9 days** until New Year" in _say("and new year?", q) and "**48 hours**" not in _say("in hours", q) and "hours**" in _say("in hours", q)
    assert "Tokyo" in _say("and in tokyo", days.read("time in london", None, TODAY)) and "Monday" in _say("what about 15 march 2027", days.read("what day is 14 march 2027", None, TODAY))
    assert _say("what is the date", first=False) == "" and _say("what is the time", first=False) == ""  # after "when does the match begin"
    assert _say("what is the date today", first=False)


def test_a_wrong_day_of_the_week_is_put_right():
    for wrong, right in (("That falls on a Saturday, 14 March 2027.", "That falls on a Sunday, 14 March 2027."), ("**14 March 2027** is a **Saturday**", "**14 March 2027** is a **Sunday**"), ("Monday, March 14, 2027", "Sunday, March 14, 2027"),
                         ("on 14 March 2027 (Saturday)", "on 14 March 2027 (Sunday)")):
        assert days.right_weekdays(wrong) == right
    for fine in ("Friday, 25 December 2026", "Saturday, 14 March", "It was a Monday. 14 March 2027 is far away", "Monday, 31 February 2027"):
        assert days.right_weekdays(fine) == fine


def test_an_age_is_counted_from_the_birthday():
    say = lambda s: days.right_age(s, TODAY)
    assert say("Emmanuel Macron was born on 21 December 1977, so he is 48 years old today.").endswith("so he is 49 years old today.") and "is **60** years old" in say("Born December 27, 1965, he is **61** years old.")
    for fine in ("He was born on 21 December 1977 and is 49 years old.", "Born on 21 December 1977, he became president at the age of 39.", "She was born on 1 May 1900 and died at 71 years old.", "Born on 21 December 1977. His wife, born on 13 April 1953, is 74 years old.", "He is 30 years old.",
                 "Born on 21 December 1977, he has a 12 years old dog."):
        assert say(fine) == fine
    assert say("Droupadi Murmu is **66 years old** (born 20 June 1958).") == "Droupadi Murmu is **68 years old** (born 20 June 1958)."
    assert say("Born 20 June 1958. She has a son, and he is 64 years old.").count("64") == 1


def test_nothing_is_said_twice():
    from errand.agent.tools import said_once
    letter = "Dear [name],\nI ask for two days of leave because of a family matter.\nYours, [name]"
    assert said_once([letter, letter]) == letter and said_once([letter, "Saved."]) == f"{letter}\n\nSaved." and said_once(["Saved. Your birthday is noted for 14 March.", "Saved. Your birthday is noted for 14 March. Anything else?"]).count("Saved") == 1
    assert said_once(["", "Yes."]) == "Yes." and said_once(["Let me work that out.", "It is 216."]) == "Let me work that out.\n\nIt is 216."


async def test_what_is_saved_needs_no_second_answer(core):
    from errand.models.base import ToolCall
    n = 0

    async def call(job, messages, **k):
        nonlocal n
        n += 1
        await k["on_text"](says)
        return Reply(text=says, model="m", provider="local", tool_calls=[ToolCall("1", "remember", {"fact": "The user's sister's birthday is on 14 March"})] if n == 1 else [])
    core.router.call = call
    says = "Noted: your sister's birthday is on 14 March."
    chat = core.send(None, "my sister's birthday is on 14 march")
    await asyncio.wait_for(core.turns[chat], 10)
    assert n == 1 and core.messages(chat)[-1]["content"] == says and core.db.one("SELECT 1 FROM memories")
    n = 0
    chat = core.send(None, "my sister's birthday is on 14 march, what should I give her?")
    await asyncio.wait_for(core.turns[chat], 10)
    assert n == 2 and core.messages(chat)[-1]["content"] == says


async def test_no_model_and_no_browser(core):
    async def never(*a, **k):
        raise AssertionError("asked a model")
    core.router.call = core.router.structured = core._browse = never
    chat = None
    for text, part in (("how many days between 5 jan 2026 and 23 dec 2026", "352 days"), ("in weeks", "50 weeks and 2 days"), ("what time is it in london", "in London")):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 10)
        assert part in core.messages(chat)[-1]["content"]


async def test_a_word_that_stands_for_something_is_filled_in_before_a_search(core):
    """"And its population", after "the capital of Australia", was searched as it stood and gave the population of the world."""
    went, asked = [], []

    async def browse(chat_id, task, *a, **k):
        went.append(task)
        core.add_message(chat_id, "assistant", "478,000", run=None)
        return "done"

    async def call(job, messages, **k):
        await k["on_text"]("Canberra is the capital of Australia.")
        return Reply(text="Canberra is the capital of Australia.", model="m", provider="local")

    async def structured(job, messages, schema, **k):
        asked.append(messages[-1]["content"])
        return {"request": says[0]}, Reply(model="m", provider="local")
    core._browse, core.router.call, core.router.structured = browse, call, structured
    for says, searched in ((["population of Canberra"], "population of Canberra"), (["population of Canberra Karachi Delhi"], None), ([""], None), (["its population Canberra"], None)):  # nothing that nobody said, and no "its" in a search
        chat = core.send(None, "what is the capital of australia")
        await asyncio.wait_for(core.turns[chat], 10)
        core.send(chat, "and its population")
        await asyncio.wait_for(core.turns[chat], 10)
        assert went == ([searched] if searched else []) and "Canberra is" in asked[-1]
        went.clear()
    core.send(chat, "tell me a joke")
    await asyncio.wait_for(core.turns[chat], 10)
    says = ["net worth of Canberra"]
    core.send(chat, "what is its net worth")
    await asyncio.wait_for(core.turns[chat], 10)
    assert "capital of australia" in asked[-1] and went.pop() == "net worth of Canberra"  # said two questions ago
    n = len(asked)
    chat = core.send(chat, "distance from pune to goa")
    await asyncio.wait_for(core.turns[chat], 10)
    assert len(asked) == n and went == ["distance from pune to goa"]


async def test_what_was_said_is_found(core):
    a = core.db.run("INSERT INTO chats(title,created,updated) VALUES('First',1,1)")
    b = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Second',1,1)")
    core.add_message(a, "assistant", "x " * 60 + "The **50%** discount ends on [Friday](http://shop.test/a_b).")
    core.add_message(b, "user", "50 percent of what")
    found = core.find("50% friday")
    assert [f["chat"] for f in found] == [a] and "The 50% discount ends on Friday" in " ".join(found[0]["bit"].replace("…", " ").split())
    assert core.find("50%") and len(core.find("50%")) == 1 and core.find("a") == [] == core.find("") and core.find("' OR 1=1 --") == [] and [f["chat"] for f in core.find("percent")] == [b]


def test_an_older_database_is_brought_up_to_date_by_two_copies_at_once(tmp_path):
    import sqlite3
    from concurrent.futures import ThreadPoolExecutor

    from errand.db import DB
    for n in range(6):
        p = tmp_path / f"{n}.db"
        old = sqlite3.connect(p)
        old.executescript("CREATE TABLE chats(id INTEGER PRIMARY KEY, title TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL); INSERT INTO chats VALUES(1,'Old',1,1);")
        old.close()
        with ThreadPoolExecutor(4) as pool:
            dbs = list(pool.map(lambda _: DB(p), range(4)))
        assert dbs[0].one("SELECT title, pinned, project, page FROM chats") == {"title": "Old", "pinned": 0, "project": None, "page": None}
        for d in dbs:
            d.close()


def test_weekdays_of_a_plan_without_a_year():
    import datetime as dt
    now = dt.date(2026, 12, 24)
    assert days.right_weekdays("Fri 2 Jan: Panaji\nSat 3 Jan: North Goa\n**Friday, 1 January**: rest", now) == "Sat 2 Jan: Panaji\nSun 3 Jan: North Goa\n**Friday, 1 January**: rest"
    for fine in ("Thu 24 Dec: Chapter 1\nFri 25 Dec: Chapter 2", "Only one: Fri 2 Jan", "In 1969 it was so: Sun 20 July and Mon 21 July", "Sun 1 and Mon 2", "Sat 30 Feb, Sat 31 Feb"):
        assert days.right_weekdays(fine, now) == fine
