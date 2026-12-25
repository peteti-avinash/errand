"""The log of weight, steps, sleep and the like."""
import asyncio
import datetime as dt

import pytest

from errand import logbook

DAY = dt.date(2026, 12, 24)


@pytest.mark.parametrize("text,what,n", [("i weigh 72 kg today", "weight", 72), ("log my weight 72.5", "weight", 72.5), ("my weight is 158 lbs", "weight", 71.67), ("i walked 5 km today", "walk", 5), ("i ran 3 miles", "run", 4.83), ("i did 8000 steps", "steps", 8000), ("I walked 8,000 steps", "steps", 8000),
                                         ("i slept 7 hours last night", "sleep", 7), ("i studied maths for 90 minutes", "study", 1.5), ("i drank 3 glasses of water", "water", 3), ("sugar 110", "sugar", 110), ("my pulse is 72", "pulse", 72), ("i read 20 pages of harry potter", "pages", 20), ("gym 45 minutes", "gym", 45)])
def test_an_entry(text, what, n):
    q = logbook.read(text)
    assert (q["do"], q["what"], q["n"]) == ("add", what, n)


@pytest.mark.parametrize("text,what,when", [("show my weight", "weight", ""), ("chart my weight", "weight", ""), ("how much did i walk this week", "walk", "this week"), ("my weight history", "weight", ""), ("how has my weight changed", "weight", ""), ("how much water did i drink today", "water", "today"),
                                            ("how many steps did i do today", "steps", "today"), ("show my sleep last week", "sleep", "last week"), ("how long did i sleep this week", "sleep", "this week")])
def test_a_question(text, what, when):
    q = logbook.read(text)
    assert (q["do"], q["what"], q["when"]) == ("show", what, when)


@pytest.mark.parametrize("text", ["i weigh 72 kg and i am 170 cm", "i weigh 72 kg, is that ok?", "my weight is too high", "i got 5 hours", "show my reminders", "i walked home", "i want to weigh 60 kg", "i read 3 books", "sugar 2 spoons", "my weight loss plan", "how much water should i drink", "i slept badly", "i walked 500 km",
                                  "how much does a car weigh", "show my reading list", "undo", "how many steps are in a mile", "how much water is in the sea", "bp"])
def test_something_else(text):
    assert logbook.read(text) is None


def test_over_time(core):
    say = lambda t, day=DAY, last="": logbook.Log(core.db, day).do(logbook.read(t, last))
    assert "nothing about weight written down yet" in say("show my weight")
    say("i weigh 74 kg", dt.date(2026, 12, 1))
    assert "That is 1.5 kg less than on 1 December 2026." in say("i weigh 72.5 kg")
    got = say("chart my weight")
    assert "72.5 kg on 24 December 2026, 1.5 kg less than on 1 December 2026." in got and "| 1 Dec | 74 |\n| 24 Dec | 72.5 |" in got
    say("i walked 3 km", dt.date(2026, 12, 21))
    assert "This week: 5 km." in say("i walked 2 km") and "That makes 6 km that day. This week: 9 km." in say("i walked 4 km")
    assert "9 km in 2 days, 4.5 km a day on average." in say("how much did i walk this week") and "nothing about walking written down last week" in say("how much did i walk last week")
    assert "Taken back: Walking 4 km." in say("undo", last="walk") and "| 24 Dec | 2 |" in say("my walking log")
    say("my bp is 130/85", dt.date(2026, 12, 20))
    assert "On 20 December 2026 it was 130/85." in say("bp 120/80") and "| 24 Dec | 120 | 80 |" in say("show my bp")
    assert "It had 2 entries" in say("delete my weight log") and not logbook.Log(core.db).rows("weight")


@pytest.mark.parametrize("text,now,word", [("my bp is 190/100", True, "very high"), ("bp 150/85", True, "That is high"), ("bp 85/55", True, "low side"), ("bp 118/76", False, "normal range"), ("bp 128/76", False, "a little above"), ("sugar 60", True, "quick sugar"), ("sugar 320", True, "very high"), ("sugar 210", True, "checked by a doctor"),
                                           ("fasting sugar 130", True, "checked by a doctor"), ("sugar 130", False, "Usual values"), ("my pulse is 135", True, "medical help"), ("my pulse is 72", False, "usual for adults")])
def test_what_a_value_means(core, text, now, word):
    said = logbook.Log(core.db, DAY).do(logbook.read(text))
    assert (word in said) == now
    assert word in logbook.Log(core.db, DAY).do(logbook.read("is that high?", logbook.read(text)["what"])) or text.startswith("fasting")


def test_a_question_after_a_high_value(core):
    log = logbook.Log(core.db, DAY)
    log.do(logbook.read("my sugar is 210"))
    assert log.about("sugar", "what should i eat?") == "what should i eat with high blood sugar?" and "210" not in log.about("sugar", "can i eat rice")
    assert log.about("sugar", "tell me a joke") == log.about("", "what should i eat") == log.about("weight", "what should i eat") == ""
    log.do(logbook.read("my sugar is 100"))
    assert log.about("sugar", "what should i eat") == ""


async def test_in_the_chat(core):
    chat = core.send(None, "i weigh 72 kg today")
    await asyncio.wait_for(core.turns[chat], 20)
    core.send(chat, "chart it")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)
    assert m[1]["meta"]["private"] and m[-1]["meta"]["chart"] == "line" and "| Day | Weight (kg) |" in m[-1]["content"]
