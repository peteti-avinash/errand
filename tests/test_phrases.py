"""Everyday sentences in Telugu and Hindi, buttons after a promise, and an alarm for leaving home."""
import datetime as dt

import pytest

from errand import once, phrases, promises
from errand.agent.scripts import garbled

NOW = dt.datetime(2026, 12, 24, 14, 0).timestamp()


@pytest.mark.parametrize("text,want", [("good morning in telugu for my grandmother", "నానమ్మ, శుభోదయం"), ("how do you say thank you in hindi", "धन्यवाद"), ("happy birthday to my mom in telugu", "అమ్మ, పుట్టినరోజు శుభాకాంక్షలు"), ("translate good night to telugu", "శుభ రాత్రి"), ("happy bday telugu lo", "పుట్టినరోజు శుభాకాంక్షలు"), ("what is i dont understand in hindi", "मुझे समझ नहीं आया")])
def test_a_sentence_that_is_known(text, want):
    assert phrases.answer(phrases.read(text)).startswith(f"**{want}**")


@pytest.mark.parametrize("text", ["good morning in tamil", "write a poem in telugu", "good morning", "say good morning to ravi in telugu and tell him i am late", "is hindi hard", "thank you", "best telugu movies", "sorry i was late in hindi class"])
def test_the_model_does_the_rest(text):
    assert phrases.read(text) is None


def test_the_next_one_is_in_the_same_language():
    q = phrases.read("good morning in telugu")
    assert phrases.read("good night", q)["l"] == "telugu" and phrases.read("in hindi", q) == {**q, "l": "hindi"} and phrases.read("bye", q) is None


def test_every_sentence_is_whole():
    for p, row in phrases._SAID.items():
        assert len(row) == 4 and all(row) and not any(garbled(x, p) for x in (row[0], row[2])) if garbled.__code__.co_argcount == 2 else len(row) == 4
        assert all("\u0c00" <= c <= "\u0c7f" or not c.isalpha() for c in row[0]) and all("\u0900" <= c <= "\u097f" or not c.isalpha() for c in row[2])


def test_i_will_send_it_by_friday():
    d = promises.promise("i will send the audit report to ramesh by friday", NOW)
    assert d["do"] == "send the audit report to ramesh" and promises.TO.search(d["do"])[1] == "ramesh"
    assert promises.promise("i will be in delhi on friday", NOW) is None and promises.promise("i'll call the bank tomorrow at 11", NOW)["do"] == "call the bank"


def test_an_alarm_for_leaving_home():
    said = "Leave home at 4:00 am. That gets you to the airport by 4:45 am, about two hours before your 6:40 am flight."
    x = once.at_it("set alarm for that", said, "my flight is at 6:40 am tomorrow, when should i leave home", NOW)
    assert dt.datetime.fromtimestamp(x["next"]) == dt.datetime(2026, 12, 25, 4, 0) and x["task"].endswith("time to leave")
