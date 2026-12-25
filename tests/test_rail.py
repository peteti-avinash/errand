"""Trains between two cities, from the railway's own enquiry page. No model takes part."""
import datetime as dt

import pytest

from errand import rail
from errand.agent import tools
from errand.agent.loop import Finished, Run
from tests import sites

DAY = dt.date(2026, 12, 24)  # a Thursday


@pytest.mark.parametrize("text, a, b, day, lo, hi, best", [
    ("train from hyderabad to tirupati tomorrow night", "hyderabad", "tirupati", "2026-12-25", 1080, 1439, ""),
    ("trains between hyderabad and new delhi", "hyderabad", "new delhi", "", 0, 1439, ""),
    ("hyderabad to bangalore trains on friday after 8 pm", "hyderabad", "bangalore", "2026-12-25", 1200, 1439, ""),
    ("train from hyderabad to tirupati before 10 am", "hyderabad", "tirupati", "", 0, 600, ""),
    ("fastest train from delhi to agra", "delhi", "agra", "", 0, 1439, "fast"),
    ("any train to vizag from hyderabad tonight", "hyderabad", "vizag", "2026-12-24", 1080, 1439, ""),
    ("last train from chennai to tirupati today", "chennai", "tirupati", "2026-12-24", 0, 1439, "last"),
    ("hyderabad nundi tirupati ki repu ratri trains", "hyderabad", "tirupati", "2026-12-25", 1080, 1439, ""),
    ("kal subah hyderabad se vizag tak train", "hyderabad", "vizag", "2026-12-25", 240, 719, ""),
])
def test_what_is_asked(text, a, b, day, lo, hi, best):
    assert rail.read(text, DAY) == {"a": a, "b": b, "day": day, "lo": lo, "hi": hi, "best": best, "cls": ""} and tools.for_the_browser(text)


@pytest.mark.parametrize("text", [
    "book a train from hyderabad to tirupati", "cheapest train from Bengaluru to Chennai on trains.test", "train my dog to sit", "who invented the train", "write an email about the train from pune to mumbai",
    "i missed my train from hyderabad to tirupati today", "convert train from hindi to english", "remind me about the train from pune to mumbai at 5 pm", "bus or train from hyderabad to tirupati", "flights from hyderabad to delhi", "is the train from hyderabad to pune running late",
])
def test_what_is_not_a_question_for_the_timetable(text):
    assert rail.read(text, DAY) is None


PAGE = "\n".join(f"{no}  {name}\n{days}\n\nSee Train Status >>\n{out}\n{off}\n--{takes} Hrs.--\n{cls}\n{at}\n{to}\n" for no, name, days, out, off, takes, cls, at, to in sites.RAIL)


def test_the_list_and_what_is_said_about_it():
    rows = rail.trains("NTES\n24-Dec 18:45\n" + PAGE + "\nCopyright 2013")
    assert [r["no"] for r in rows] == ["17406", "20701", "12734", "17438", "07481"]
    assert rows[2] == {"no": "12734", "name": "NARAYANADRI EXP", "days": set(), "kind": "Superfast", "out": 1095, "off": "Lingampalli", "takes": 690, "classes": "1A, 2A, 3A, SL, GEN", "at": 345, "to": "Tirupati"} and rows[3]["classes"] == ""
    ask = lambda t: rail.say(rail.read(t, DAY), rows, DAY)
    night = ask("train from hyderabad to tirupati tomorrow night")
    assert night.startswith("2 direct trains from Hyderabad to Tirupati on Friday, 25 December after 18:00:") and "| 12734 NARAYANADRI EXP | 18:15 Lingampalli | 05:45 Tirupati (+1 day) | 11 h 30 min | 1A, 2A, 3A, SL, GEN |" in night
    assert "2A, SL (special train)" in night and "Special trains do not always run." in night and "17438" not in night  # that one runs on Mondays
    fast = ask("fastest train from hyderabad to tirupati")
    assert fast.startswith("The fastest one is **20701 TPTY VANDEBHARAT**: 06:10 from Secunderabad Jn, there at 14:35, 8 h 25 min.") and "| Mon, Wed, Thu, Fri, Sat, Sun |" in fast and "| Daily |" in fast
    assert ask("last train from hyderabad to tirupati today").startswith("The last one is **12734")
    assert ask("trains from hyderabad to tirupati today after 11 pm").startswith("No direct train leaves Hyderabad for Tirupati on Thursday, 24 December after 23:00. The nearest one is **12734")
    assert rail.say({**rail.read("trains from hyderabad to goa", DAY)}, [], DAY) == "The railway's enquiry page lists no direct train from Hyderabad to Goa."


FIRST = "train from hyderabad to tirupati tomorrow night"


@pytest.mark.parametrize("text, whole", [
    ("and on sunday morning", "train from hyderabad to tirupati on sunday morning"), ("which one has 2A", f"{FIRST} with 2A"), ("which is the fastest", f"fastest {FIRST}"), ("and the way back?", "train from tirupati to hyderabad tomorrow"),
    ("return on sunday", "train from tirupati to hyderabad on sunday"), ("to vizag", "train from hyderabad to vizag tomorrow night"), ("after 9 pm", "train from hyderabad to tirupati tomorrow after 9 pm"), ("and tonight?", "train from hyderabad to tirupati today night"),
    ("book the second one", ""), ("how long does it take", ""), ("is it safe", ""), ("thanks", ""), ("open the first one", ""), ("how to go to vizag", ""), ("trains from pune to goa", ""),
])
def test_what_follows_a_question_about_trains(text, whole):
    assert rail.again(text, ["hello", FIRST], DAY) == whole and rail.again(text, ["hello"], DAY) == ""


def test_one_follow_up_after_the_other():
    assert rail.again("and evening", [FIRST, "and the way back?", "on sunday"], DAY) == "train from tirupati to hyderabad on sunday evening"
    rows = rail.trains(PAGE)
    ask = lambda t: rail.say(rail.read(rail.again(t, [FIRST], DAY), DAY), rows, DAY)
    assert ask("which one has 2A").startswith("2 direct trains from Hyderabad to Tirupati on Friday, 25 December after 18:00 with 2A:") and ask("only chair car").startswith("No direct train") and "20701" in ask("only chair car")
    assert "17438" not in (m := ask("sleeper on monday")) and "1 more train shows no classes, so I left it out." in m


async def test_the_browser_asks_the_railway_itself(core, monkeypatch):
    monkeypatch.setattr(rail, "URL", "http://enquiry.indianrail.test/mntes/")
    monkeypatch.setenv("TZ", "Asia/Kolkata")
    await core.browser.start()
    q = "fastest train from hyderabad to tirupati"
    one = Run(core, None, q, q, clean=False, words=q)
    with pytest.raises(Finished) as e:
        await one.by_rail(rail.read(q))
    assert e.value.text.startswith("The fastest one is **20701 TPTY VANDEBHARAT**") and "National Train Enquiry System" in e.value.text and one.usage["calls"] == 0
    # a city without such a station: the search goes on elsewhere, with a word about why
    assert await one.by_rail({**rail.read(q), "b": "atlantis"}) is None and "knows no station named atlantis" in one.history[-1]
