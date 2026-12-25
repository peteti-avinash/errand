"""Found in everyday conversations on 25 December 2026."""
import asyncio
import datetime as dt
import re

import pytest

from errand import holidays
from errand.agent import tools

DAY = dt.date(2026, 12, 25)
ROWS = [{"d": d, "name": n, "public": True, "maybe": False} for d, n in (("2027-01-26", "Republic Day"), ("2027-03-22", "Holi"), ("2027-03-26", "Good Friday"), ("2028-01-26", "Republic Day"))]


def test_the_next_indian_holiday_and_the_one_after_it():
    """A model said Holi on 12 March and Good Friday on 9 April 2027."""
    q = holidays.read("when is the next indian holiday", DAY)
    assert q["land"] == "in" and "Republic Day**, on Tuesday, 26 January 2027" in holidays.answer(q, ROWS, "in", DAY)
    q = holidays.read("and after that", DAY, q)
    assert holidays.answer(q, ROWS, "in", DAY).startswith("After that, the next public holiday in India is **Holi**, on Monday, 22 March 2027")
    q = holidays.read("what comes after that?", DAY, q)
    assert "Good Friday" in holidays.answer(q, ROWS, "in", DAY)
    assert holidays.read("next american holidays", DAY)["land"] == "us" and holidays.read("and after that", DAY) is None and holidays.read("indian food", DAY) is None


@pytest.mark.parametrize("text,back", [("how much does it cost", True), ("and how long does it take?", True), ("is it free", True), ("how long is it valid", True), ("what time is it", False), ("is it raining", False), ("how much does a passport cost", False), ("how much is 5 kg", False)])
def test_what_is_meant_by_it(text, back):
    assert bool(tools.IT_BACK.match(text)) is back


@pytest.mark.parametrize("text,one", [("which has the best screen", True), ("which is lightest", True), ("which has the best beaches in the whole of india", False), ("which is the capital of france", False)])
def test_one_of_the_list(text, one):
    assert tools.among(text) is one


async def test_how_much_does_it_cost_is_about_what_was_said(core, monkeypatch):
    """It was searched for in these very words."""
    ran = []

    async def browse(chat, task, said, *a, **k):
        ran.append(task)
        return "done"
    monkeypatch.setattr(core, "_browse", browse)

    async def structured(job, messages, *a, **k):
        return {"request": "how much does a passport cost in india"}, None
    core.router.structured = structured
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('x',1,1)")
    core.add_message(chat, "user", "how do i apply for a passport in india")
    core.add_message(chat, "assistant", "Go to the website, fill in the form and pay.")
    core.send(chat, "how much does it cost")
    await asyncio.wait_for(core.turns[chat], 20)
    assert ran == ["how much does a passport cost in india"]


async def test_a_bar_that_slides_away(core):
    """"something" was in front of Amazon's search box: it was above the window."""
    b = core.browser
    await b.start()
    await b.open("http://bazaar.test/slides")
    await b.settle(1)
    s = await b.snapshot()
    n = int(re.search(r"\[(\d+)\][^\n]*Search Bazaar", s.text)[1])
    await b._live().page.mouse.wheel(0, 900)
    await asyncio.sleep(.5)
    assert await b._live().page.evaluate("b.getBoundingClientRect().bottom") < 0
    p = await b._point(n)
    assert not p.get("problem") and 0 < p["y"] < 60, p


@pytest.mark.parametrize("text,look", [("is netflix free with any jio plan", True), ("which airtel plan has hotstar", True), ("how much is a spotify subscription", True), ("is netflix good", False), ("what is a recharge", False), ("can you plan my netflix evening", False), ("what is a vi editor", False)])
def test_plans_are_looked_up(text, look):
    assert tools.needs_looking_up(text) is look
