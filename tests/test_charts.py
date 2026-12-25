"""Charts from numbers that are there."""
import asyncio

import pytest

from errand import charts
from errand.models.base import Reply


@pytest.mark.parametrize("text,kind", [("show it as a chart", ""), ("make a bar chart", "bar"), ("plot this", ""), ("in a line graph please", "line"), ("can you show the table as a graph", ""), ("compare them in a chart", ""), ("make a pie chart of this", "bar"), ("chart it", "")])
def test_about_what_is_above(text, kind):
    w = charts.wants(text)
    assert w and w["kind"] == kind and not w["rows"] and not w["ask"]


def test_numbers_in_the_message():
    w = charts.wants("make a chart of my expenses: rent 8000, food 6,000, travel 3000 and savings ₹5,000")
    assert w["rows"] == [("Rent", "8000"), ("Food", "6,000"), ("Travel", "3000"), ("Savings", "₹5,000")] and w["name"] == "my expenses"
    assert charts.wants("bar graph showing sales in jan 100, feb 120, mar 90")["rows"] == [("Jan", "100"), ("Feb", "120"), ("Mar", "90")]
    assert charts.wants("draw a pie chart of marks:\nmaths: 90\nscience: 85.5\nenglish: 70%")["rows"] == [("Maths", "90"), ("Science", "85.5"), ("English", "70%")]
    assert charts.wants("chart of population of top 5 countries") == {"kind": "", "rows": [], "ask": "population of top 5 countries", "name": ""}


@pytest.mark.parametrize("text", ["what is a chart", "make a diet chart for 7 days", "draw a flow chart of photosynthesis", "graph of y = x^2", "how to make a chart in excel", "diagram of the heart", "make a chart in python", "org chart of my company", "show me top charts", "chart", "make a birth chart"])
def test_other_charts(text):
    w = charts.wants(text)
    assert w is None or text == "chart"


def test_the_table_of_an_answer():
    assert charts.above("Spending:\n- Rent: ₹8,000\n- Food: ₹6,000 (20%)\n- Travel: 3000") == "| Item | Amount |\n|---|---|\n| Rent | ₹8,000 |\n| Food | ₹6,000 |\n| Travel | 3000 |"
    assert "Earth" in charts.above("## Planets\n\n| Planet | Moons |\n|---|---|\n| Earth | 1 |\n| Mars | 2 |\n\nMore.") and charts.above("| a | b |\n|---|---|\n| x | y |\n| z | w |") == "" and charts.above("Just words.") == ""


def test_only_numbers_that_were_said():
    t = "| Year | Rain |\n|---|---|\n| 2024 | 1,200 |\n| 2025 | 900 |"
    assert charts.known(t, "In 2024 it rained 1200 mm and in 2025 900 mm.") and not charts.known(t, "In 2024 it rained 1200 mm.") and not charts.known("no table", "1200")


def model(core, *said):
    asked = []

    async def call(job, messages, **kw):
        asked.append(messages)
        t = said[min(len(asked), len(said)) - 1]
        await kw["on_text"](t)
        return Reply(text=t, model="m", provider="p")
    core.router.call = call
    return asked


async def say(core, text, chat=None):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def test_own_numbers_need_no_model(core):
    asked = model(core, "x")
    _, m = await say(core, "make a bar chart of my expenses: rent 8000, food 6000, travel 3000")
    assert not asked and m["meta"]["chart"] == "bar" and "| Rent | 8000 |" in m["content"] and "| Item | My expenses |" in m["content"] and "chip" not in m["meta"]
    _, m = await say(core, "make a pie chart of marks: maths 90, science 85")
    assert "Drawn as bars" in m["meta"]["chip"]


async def test_the_answer_above(core):
    asked = model(core, "| City | Rain (mm) |\n|---|---|\n| Pune | 700 |\n| Goa | 2900 |\n\nGoa gets the most.")
    chat, _ = await say(core, "write a table of rain in two cities")
    _, m = await say(core, "show it as a chart", chat)
    assert len(asked) == 1 and m["meta"]["chart"] == "" and "| Goa | 2900 |" in m["content"]


async def test_a_model_may_not_invent_numbers_for_what_was_said(core):
    model(core, "Pune got 700 mm and Goa got 2900 mm of rain.", "| City | Rain |\n|---|---|\n| Pune | 700 |\n| Goa | 9999 |", "| City | Rain |\n|---|---|\n| Pune | 700 |\n| Goa | 2900 |")
    chat, _ = await say(core, "tell me about rain in two cities")
    _, m = await say(core, "make a chart of it", chat)
    assert "chart" not in m["meta"] and "9999" not in m["content"]
    _, m = await say(core, "make a chart of it", chat)
    assert m["meta"]["chart"] == "" and "2900" in m["content"]


async def test_nothing_to_draw(core):
    asked = model(core, "x")
    _, m = await say(core, "show it as a chart")
    assert not asked and "no numbers" in m["content"].lower()
