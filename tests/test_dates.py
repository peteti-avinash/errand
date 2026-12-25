import datetime as dt

import pytest

from errand.agent.dates import calendar, days_before, mentioned

TUE = dt.date(2026, 12, 22)


@pytest.mark.parametrize("text,want", [
    ("on 2 January 2027", {"2027-01-02"}), ("Dec 27th", {"2026-12-27"}), ("3rd of March", {"2027-03-03"}), ("2026-12-24", {"2026-12-24"}), ("tomorrow at 8 pm", {"2026-12-23"}),
    ("next Friday", {"2026-12-25", "2027-01-01"}), ("a table for 4 at 20:15", set()), ("30 February 2027", set()), ("maybe 12 marbles", set()), ("today", {"2026-12-22"})])
def test_mentioned(text, want):
    assert mentioned(text, TUE) == want


def test_the_calendar_is_added_only_when_a_date_matters():
    from errand.agent.dates import when
    assert all(when(t) for t in ("Book it for next Friday", "a hotel this weekend", "on 2 January", "tomorrow")) and not any(when(t) for t in ("Find the cheapest USB-C cable", "How long is the Kaveri?"))


def test_calendar():
    assert "Tue 2026-12-22 (today), Wed 2026-12-23 (tomorrow)" in calendar(TUE) and "Fri 2026-12-25" in calendar(TUE)


def test_a_plan_gets_no_date_the_user_did_not_give():
    from errand.agent.dates import undated
    plan = ["Locate the electricity bill for December 2026.", "Read the price in 2026", "You may compare both on 22 December 2026"]
    assert undated(plan, "What is higher: my electricity bill or the lamp?") == ["Locate the electricity bill.", "Read the price", "You may compare both"]
    assert undated(plan, "my electricity bill for December") == plan and undated(plan, "a train tomorrow") == plan and undated(plan, "a train next week") == plan


def test_what_the_user_named_stays_when_a_model_mixes_up_the_day(monkeypatch):
    import datetime as dt
    import errand.agent.dates as dates
    from errand.agent.tools import right_days

    class Now(dt.date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 22)  # a Tuesday
    monkeypatch.setattr(dates.dt, "date", Now)
    wrong = "Find flights to Goa on Friday, 26 December 2026"
    assert right_days(wrong, "flights to goa next friday") == "Find flights to Goa on Friday"
    assert right_days(wrong, "flights to goa on 26 december") == "Find flights to Goa on 26 December 2026"  # never another date than the one the user gave
    assert right_days("on Friday, December 26th, one way", "dec 26 one way") == "on December 26th, one way"
    assert right_days(wrong, "and to goa?", "flights to pune on 26 dec") == "Find flights to Goa on 26 December 2026"  # said earlier in the chat
    assert right_days(wrong, "on 26 december", "what about friday") == "Find flights to Goa on 26 December 2026"  # the newest words count
    assert right_days(wrong, "flights to goa") == wrong and right_days(wrong, "friday 26 december") == wrong
    for ok in ("on Friday, 25 December 2026", "on Friday 25 Dec 2026", "Friday the 25th of December 2026", "on 26 December 2026", "Monday, 31 February 2027", "every Monday"):
        assert right_days(ok, "on 26 december") == ok


async def test_a_date_from_a_follow_up_survives(core, script):
    import datetime as dt
    from errand.models.base import Reply, ToolCall
    s = script("http://trains.test/", [{"do": "done", "text": "Found."}])
    day = dt.date.today() + dt.timedelta(40)
    other = (day + dt.timedelta(1)).strftime("%A")  # the wrong weekday

    async def call(job, messages, **k):
        if len([m for m in messages if m["role"] == "user" and "Note from the app" not in m["content"]]) == 1:
            return Reply(text="Hello.", model="fake", provider="local")
        return Reply(text="", tool_calls=[ToolCall(id="1", name="browse_web", args={"task": f"Find trains on trains.test on {other}, {day.day} {day:%B} {day.year}"})], model="fake", provider="local")
    core.router.call = call
    chat = core.send(None, "hello")
    await core.turns[chat]
    core.send(chat, f"are there trains on {day.day} {day:%B}")
    await core.turns[chat]
    task = core.db.one("SELECT task FROM runs ORDER BY id DESC")["task"]
    assert f"{day.day} {day:%B} {day.year}" in task and other not in task


def test_every_day_until_the_exam():
    t = dt.date(2026, 12, 24)
    s = days_before("i have an exam on 2 january, make me a study plan for physics and maths", t)
    assert "there are 9 days: Thu 24 Dec, Fri 25 Dec" in s and s.count("Jan,") + s.count("Jan.") == 1 and "Saturday, 2 January" in s
    assert not days_before("my exam is on 2 january", t) and not days_before("make a study plan", t) and not days_before("plan my trip on 5 march", t)
