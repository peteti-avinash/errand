"""Entries for the user's own calendar: a file, and a filled-in page of Google Calendar."""
import asyncio
import datetime as dt
import re
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from errand import agenda
from errand.app import create_app, token
from errand.core import Core

NOW = dt.datetime(2026, 12, 24, 20, 0).timestamp()  # a Thursday


@pytest.mark.parametrize("text, title, at, end", [
    ("add dentist appointment on 28 december at 11 am to my calendar", "Dentist appointment", "28 11:00", "28 12:00"), ("put lunch with ravi tomorrow from 1 to 2 pm in my calendar", "Lunch with ravi", "25 13:00", "25 14:00"),
    ("create a calendar event for team meeting on friday at 4 pm for 2 hours", "Team meeting", "25 16:00", "25 18:00"), ("add dentist to my calendar on 28 december at 11 am", "Dentist", "28 11:00", "28 12:00"),
    ("schedule a call with sita on monday at 10 am on my google calendar", "Call with sita", "28 10:00", "28 11:00"), ("add movie night today at 9 pm to calender", "Movie night", "24 21:00", "24 22:00"),
    ("add to my calendar: workshop on 30 december 11 to 1 pm", "Workshop", "30 11:00", "30 13:00"),
])
def test_what_goes_into_the_calendar(text, title, at, end):
    e, f = agenda.read(text, NOW), lambda x: dt.datetime.fromtimestamp(x).strftime("%d %H:%M")
    assert (e["title"], f(e["at"]), f(e["end"]), e["all_day"]) == (title, at, end, False)


def test_a_day_without_a_time():
    e = agenda.read("add mom's birthday on 5 january to my calendar", NOW)
    assert e["title"] == "Mom's birthday" and e["all_day"] and e["yearly"] and "Tuesday, 5 January 2027, all day and every year" in agenda.said(e)
    assert "dates=20270105%2F20270106" in agenda.google(e) and b"DTSTART;VALUE=DATE:20270105\r\nDTEND;VALUE=DATE:20270106\r\n" in agenda.ics(e, "1") and b"RRULE:FREQ=YEARLY" in agenda.ics(e, "1") and not agenda.offer(e, NOW)
    assert agenda.read("add gym to my calendar", NOW) == {"title": "Gym", "when": True}


@pytest.mark.parametrize("text", ["what is on my calendar", "add it to my calendar", "add milk to my shopping list", "make a calendar for january 2027", "add gym to my calendar every monday", "add all of them to my calendar", "remind me to call mom at 5", "how do i add an event to google calendar"])
def test_what_is_something_else(text):
    assert agenda.read(text, NOW) is None


def test_the_file():
    e = agenda.read("add dentist, tooth; ok on 28 december at 11 am to my calendar", NOW)
    raw = agenda.ics({**e, "title": "పుట్టినరోజు " * 12 + "a, b; c"}, "7-1")
    assert all(len(x) <= 75 for x in raw.split(b"\r\n")) and raw.endswith(b"END:VCALENDAR\r\n")
    whole = raw.decode().replace("\r\n ", "")
    assert "SUMMARY:" + "పుట్టినరోజు " * 12 + r"a\, b\; c" in whole and "UID:7-1@errand" in whole
    start = dt.datetime.fromtimestamp(e["at"], dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    assert f"DTSTART:{start}" in agenda.ics(e, "1").decode() and parse_qs(urlsplit(agenda.google(e)).query)["dates"][0].startswith(start + "/")
    assert agenda.file_name({"title": "a/b: c?"}) == "a b c.ics"


async def test_in_a_chat_and_as_a_download(tmp_path):
    core = Core(tmp_path)

    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call
    chat = core.send(None, "add dentist appointment to my calendar")
    await asyncio.wait_for(core.turns[chat], 20)
    for t in ("in 3 days at 11 am", "make it 12 pm"):
        core.send(chat, t)
        await asyncio.wait_for(core.turns[chat], 20)
    blank, first, then = [m for m in core.messages(chat) if m["role"] == "assistant"]
    assert blank["content"].startswith("When is it?") and "11:00 to 12:00" in first["content"] and "12:00 to 13:00" in then["content"]
    assert then["meta"]["file"] == {"kind": "ics", "name": "Dentist appointment.ics"} and re.match(r"Remind me of dentist appointment on \d+ \w+ at 11:00 AM", then["meta"]["tries"][0])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787") as c:
        c.cookies.set("errand", token(core.home))
        r = await c.get(f"/api/files/{then['id']}/ics")
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar") and "SUMMARY:Dentist appointment" in r.text and "Dentist%20appointment.ics" in r.headers["content-disposition"]
        assert (await c.get(f"/api/files/{blank['id']}/ics")).status_code == 400
    await core.close()


PLAN = """Here is a study plan from Thursday, 24 December to Monday, 4 January. Tuesday, 5 January is your exam day.

Thu 24 Dec – Chapter 1
- **Sat 26 Dec**: Chapter 3
| 27–28 December | Revise | 2 hours |
|---|---|---|
### Day 5 (Tue, 29 Dec)
- Morning: practice
- Evening: rest
**30 Dec – 2 Jan:** Mock tests
4 January 2027: Light revision

I assumed you can study one chapter per day."""


def test_a_whole_plan():
    import datetime as dt
    es = agenda.plan(PLAN, dt.date(2026, 12, 24))
    day = lambda x: f"{dt.date.fromtimestamp(x + 7200):%d.%m.%y}"
    assert [(day(e["at"]), day(e["end"]), e["title"]) for e in es] == [("24.12.26", "25.12.26", "Chapter 1"), ("26.12.26", "27.12.26", "Chapter 3"), ("27.12.26", "29.12.26", "Revise, 2 hours"), ("29.12.26", "30.12.26", "Morning: practice; Evening: rest"), ("30.12.26", "03.01.27", "Mock tests"), ("04.01.27", "05.01.27", "Light revision")]
    raw = agenda.ics({**es[0], "all": es}, "7").decode()
    assert raw.count("BEGIN:VEVENT") == raw.count("END:VEVENT") == 6 and raw.count("END:VCALENDAR") == 1 and len(set(x for x in raw.split("\r\n") if x.startswith("UID"))) == 6 and "DTSTART;VALUE=DATE:20261230\r\nDTEND;VALUE=DATE:20270103" in raw
    assert agenda.plan("On 5 January there is a holiday. Nothing else.") == [] and agenda.plan("Buy milk\nCall Ravi") == []
    for text, is_it in (("put it on my calendar", True), ("add all of them to my calendar", True), ("add the study plan to my google calendar", True), ("make a calendar file for this", True), ("put the dentist on my calendar", False), ("what is on my calendar", False)):
        assert agenda.wants_all(text) == is_it, text


async def test_a_plan_in_a_chat(core):
    import asyncio
    from errand.models.base import Reply
    text = "Thu 24 Dec – Chapter 1\nFri 25 Dec – Chapter 2\nTue 5 Jan – Exam"

    async def call(job, messages, **k):
        await k["on_text"](text)
        return Reply(text=text, model="fake", provider="local")
    core.router.call = call
    chat = core.send(None, "make me a study plan for my exam")
    await asyncio.wait_for(core.turns[chat], 20)
    core.send(chat, "put it on my calendar")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert m["content"].startswith("**3 entries for your calendar**, from Thu 24 Dec to Tue 5 Jan") and m["meta"]["file"] == {"kind": "ics", "name": "Study plan.ics"}
    from errand.app import create_app, token
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787") as c:
        c.cookies.set("errand", token(core.home))
        assert (await c.get(f"/api/files/{m['id']}/ics")).text.count("SUMMARY:") == 3
