"""Public holidays and festivals from the calendar of a country."""
import asyncio
import datetime as dt
import json
import os
import time

import httpx
import pytest

from errand import holidays
from errand.core import Core

T = dt.date(2026, 12, 24)
_ROWS = [("20261108", "Diwali/Deepavali", 1), ("20261224", "Christmas Eve", 0), ("20261225", "Christmas", 1), ("20270101", "New Year's Day", 0), ("20270126", "Republic Day", 1), ("20270310", "Ramzan Id (tentative)", 1), ("20270322", "Holi", 1), ("20270322", "Holika Dahana", 0), ("20270326", "Good Friday", 1), ("20270415", "Rama Navami", 1), ("20270817", "Raksha Bandhan", 0), ("20271029", "Diwali/Deepavali", 1), ("20281017", "Diwali/Deepavali", 1)]
ICS = "BEGIN:VCALENDAR\r\n" + "".join(f"BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:{d}\r\nDESCRIPTION:{'Public holiday' if p else 'Observance'}\\nTo hide observances\\, go to Settings\r\n  > Holidays\r\nSUMMARY:{n}\r\nEND:VEVENT\r\n" for d, n, p in _ROWS) + "END:VCALENDAR\r\n"
ROWS = holidays.events(ICS)


def say(text, last=None):
    q = holidays.read(text, T, last)
    return holidays.answer(q, ROWS, q.get("land") or "in", T) if q else None


def test_the_calendar():
    assert len(ROWS) == len(_ROWS) and ROWS[5] == {"d": "2027-03-10", "name": "Ramzan Id", "public": True, "maybe": True} and [r["name"] for r in ROWS if r["d"] == "2027-03-22"] == ["Holi", "Holika Dahana"]


@pytest.mark.parametrize("text,want", [
    ("is tomorrow a holiday", "**Yes.** Tomorrow, Friday, 25 December 2026 is **Christmas**"), ("is 26 january a public holiday?", "**Republic Day**"), ("is there a holiday on monday", "**No**, Monday, 28 December 2026 is not a public holiday in India. The next one is **Republic Day** on 26 January 2027."),
    ("is today a holiday", "It is Christmas Eve, when most offices stay open."), ("when is diwali 2027", "**Diwali** is on **Friday, 29 October 2027**, in 309 days."), ("diwali date", "29 October 2027"), ("when was deepavali 2026", "**Diwali** was on **Sunday, 8 November 2026**, 46 days ago."), ("when is eid", "it depends on the moon"),
    ("how many days until holi", "**88 days** until Holi"), ("next holiday", "**Christmas**, on Friday, 25 December 2026, tomorrow."), ("next 2 holidays", "2 public holidays in India, the next ones"), ("holidays in january 2027", "1 public holiday in India in January 2027:"), ("holidays in february 2027", "There are no public holidays in India in February 2027."),
    ("long weekends in 2027", "- **23–26 January**, 4 days: Republic Day on Tuesday, if you take Monday off"), ("next long weekend", "**25–27 December**, 3 days: Christmas on Friday"), ("festivals in january 2027", "New Year's Day"), ("is holi a holiday", "**Yes**, Holi is a public holiday"), ("is rakhi a public holiday", "**No**, Raksha Bandhan is not")])
def test_answers(text, want):
    assert want in (say(text) or ""), (text, say(text))


@pytest.mark.parametrize("text", ["when is my birthday", "when is the match", "plan a holiday in goa", "holiday packages", "holidays in goa", "is it a good holiday", "when is lunch", "how many days until payday", "holiday homework", "is this a holiday", "write a holiday wish", "book a holiday home", "is goa a good place", "when is diwali 2040"])
def test_something_else(text):
    assert not say(text)


def test_going_on():
    when, on, some = {"do": "when", "x": "diwali", "y": 0}, {"do": "is", "d": "2026-12-25"}, {"do": "list", "what": "public", "from": "2026-12-01", "to": "2026-12-31", "n": 60, "name": "December 2026"}
    assert "17 October 2028" in say("and in 2028?", when) and "22 March 2027" in say("what about holi", when) and "28 December" in say("and monday?", on) and "in India in 2027:" in say("and next year", some)
    assert not say("what about lunch", when) and not say("and why", when) and not say("and in 2028?")


def test_other_countries():
    assert holidays.read("holidays in the uk next month", T)["land"] == "co.uk" and holidays.read("when is thanksgiving in the usa", T)["land"] == "us" and holidays.of("in") == "in" and set(holidays._NAMES.values()) == set(holidays.LANDS)


def test_the_brief():
    assert holidays.today(ROWS, T) == "Today is **Christmas Eve**. Tomorrow is **Christmas**, a public holiday." and holidays.today(ROWS, dt.date(2027, 3, 22)) == "Today is **Holi**, a public holiday." and not holidays.today(ROWS, dt.date(2027, 2, 2))


async def test_it_is_fetched_once_a_week(tmp_path):
    seen, up = [], [True]

    def net(req):
        seen.append(str(req.url))
        return httpx.Response(200, text=ICS) if up[0] else httpx.Response(500)
    t = httpx.MockTransport(net)
    assert await holidays.load(tmp_path, "in", t) == ROWS == await holidays.load(tmp_path, "in", t) and len(seen) == 1 and "indian" in seen[0]
    f, up[0] = tmp_path / "holidays-in.json", False
    os.utime(f, (time.time() - 8 * 86400,) * 2)
    assert await holidays.load(tmp_path, "in", t) == ROWS and len(seen) == 2  # the old one is better than none
    with pytest.raises(httpx.HTTPError):
        await holidays.load(tmp_path, "de", t)
    assert json.loads(f.read_text("utf-8")) == ROWS


async def test_in_the_chat(tmp_path, monkeypatch):
    monkeypatch.setattr("errand.core.home", lambda: "in")
    c = Core(tmp_path, transport=httpx.MockTransport(lambda r: httpx.Response(200, text=ICS) if r.url.host == "calendar.google.com" else httpx.Response(404)))
    try:
        chat = c.send(None, "when is diwali 2028")
        await asyncio.wait_for(c.turns[chat], 20)
        c.send(chat, "and in 2027?")
        await asyncio.wait_for(c.turns[chat], 20)
        a, b = [m["content"] for m in c.messages(chat) if m["role"] == "assistant"]
        assert "17 October 2028" in a and "29 October 2027" in b
    finally:
        await c.close()


@pytest.mark.parametrize("text,want", [("remind me on diwali to call my uncle", "remind me on 29 October 2027 to call my uncle"), ("remind me the day before holi to buy colours", "remind me on 21 March 2027 to buy colours"), ("remind me to call uncle on Diwali at 6 pm", "remind me to call uncle on 29 October 2027 at 6 pm"),
                                       ("remind me before republic day to iron my shirt", "remind me on 25 January 2027 to iron my shirt"), ("remind me to buy diwali lights at 6", ""), ("remind me tomorrow to send wishes on holi", ""), ("remind me on friday to buy it before holi", ""), ("remind me on my birthday to call", "")])
def test_a_reminder_on_a_festival(text, want):
    assert holidays.dated(text, ROWS, T) == (want or text)


def test_festivals_without_a_calendar():
    assert holidays.dated("remind me on christmas to call mom", [], T) == "remind me on 25 December 2026 to call mom" and holidays.dated("remind me on diwali to call mom", [], T) == "remind me on diwali to call mom"


async def test_the_reminder_is_set(tmp_path, monkeypatch):
    monkeypatch.setattr("errand.core.home", lambda: "in")
    (tmp_path / "holidays-in.json").write_text(json.dumps(ROWS + [{"d": f"{dt.date.today().year + 2}-10-20", "name": "Bigfest", "public": True, "maybe": False}]))
    c = Core(tmp_path, transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    try:
        chat = c.send(None, "remind me on bigfest to call my uncle")
        await asyncio.wait_for(c.turns[chat], 20)
        x = c.db.one("SELECT * FROM loops")
        at = dt.datetime.fromtimestamp(x["next"])
        assert (at.year, at.month, at.day, at.hour) == (dt.date.today().year + 2, 10, 20, 9) and x["task"] == "remind me to call my uncle" and str(at.year) in c.messages(chat)[-1]["content"]
    finally:
        await c.close()


def test_sankranti_is_on_the_day_of_pongal():
    row = lambda d, name: {"d": d, "name": name, "public": False, "maybe": False}
    rows = holidays.put_right([row("2026-01-14", "Makar Sankranti"), row("2026-01-14", "Pongal"), row("2027-01-14", "Makar Sankranti"), row("2027-01-15", "Pongal"), row("2028-01-14", "Makar Sankranti")])
    assert [r["d"] for r in rows if r["name"] == "Makar Sankranti"] == ["2026-01-14", "2027-01-15", "2028-01-14"] and [r["d"] for r in rows] == sorted(r["d"] for r in rows)
