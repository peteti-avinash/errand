"""Panels to write into: made from words, checked and added up by code."""
import asyncio
import datetime as dt
import json

import httpx
import pytest

from errand import mini
from errand.app import create_app, token
from errand.models.base import Reply

DAY = dt.date(2026, 12, 24)
kinds = lambda p: {f["label"]: f["kind"] for f in p["fields"]}


@pytest.mark.parametrize("text, title, fields", [
    ("make a panel to track my workouts with exercise, sets and weight", "Workouts", {"Exercise": "text", "Sets": "number", "Weight": "number"}), ("make a mood journal", "Mood", {"Mood": "choice", "Note": "text"}),
    ("start a log of my headaches with pain 1 to 10, medicine and note", "Headaches", {"Pain": "number", "Medicine": "text", "Note": "text"}), ("make a homework planner", "Homework", {"Subject": "text", "Task": "text", "Due": "date", "Done": "check"}),
    ("make a panel for books with title, author, rating (1-5) and finished", "Books", {"Title": "text", "Author": "text", "Rating": "number", "Finished": "check"}),
])
def test_a_plan_without_a_model(text, title, fields):
    p = mini.read(text, "in")
    assert (p["title"], kinds(p)) == (title, fields)


@pytest.mark.parametrize("text", ["make a panel with the weather in Pune", "make a water tracker", "make a panel to track glasses of water, 8 a day", "make an expense tracker", "make a weight tracker", "build a price tracker for iphone 17", "create a widget in react", "make a panel for my shopping list",
                                  "track record of dhoni", "show my workout log", "delete the workout tracker", "make a journal", "workout tracker", "what is a solar panel", "add a contact panel to my website"])
def test_what_is_something_else(text):
    assert mini.read(text, "in") is None


def test_more_ways():
    assert mini.read("workout tracker", box=True)["title"] == "Workouts" and kinds(mini.read("expense tracker with shop, amount and category (food / travel)", "in", box=True)) == {"Shop": "text", "Amount": "number", "Category": "choice"}
    assert mini.read("make a panel to track my plants and when i watered them") == {"wish": "make a panel to track my plants and when i watered them"}
    assert mini.field("price", "in")["unit"] == "₹" and mini.field("distance (km)")["unit"] == "km" and mini.field("paid or not")["kind"] == "check"


def test_a_plan_of_a_model_is_put_right():
    p = mini.clean({"title": "Club " * 20, "fields": [{"label": "Name", "id": "Name"}, {"label": "Name", "id": "name"}, {"label": "Fee", "id": "fee", "kind": "number", "unit": "₹"}, {"label": "Status", "id": "s", "kind": "choice", "options": ["Paid"]}, {"label": "", "kind": "text"}, {"label": "X", "kind": "script"}],
                    "figures": [{"of": "total", "label": "All", "span": "ever", "field": "fee"}, {"of": "total", "label": "Bad", "field": "name"}, {"of": "share", "label": "Bad", "field": "fee"}, {"of": "run code", "label": "Bad"}], "chart": {"by": "gone", "of": "total", "how": "bars"}})
    assert [(f["id"], f["kind"]) for f in p["fields"]] == [("name", "text"), ("fee", "number"), ("s", "text"), ("x", "text")] and len(p["title"]) <= 40
    assert [(g["label"], g["span"]) for g in p["figures"]] == [("All", "all")] and p["chart"] is None
    with pytest.raises(ValueError, match="note down each time"):
        mini.clean({"fields": []})


PLAN = mini.read("make a panel to track my workouts with exercise, sets, weight and done", "in")


def row(day, **data):
    return {"id": 1, "day": day, "data": data}


def test_the_sums():
    rows = [row("2026-12-24", exercise="Squat", sets=5, weight=65, done=True), row("2026-12-23", exercise="squat", sets=4, weight=55.5, done=False), row("2026-12-22", exercise="Row | x", sets=3, weight=60), row("2026-11-30", exercise="Row | x", sets=9, weight=90)]
    f = lambda of, span="all", field="", goal=0: mini.figure(PLAN, {"of": of, "label": "x", "span": span, "field": field, "goal": goal}, rows, DAY)
    assert [f(*a)["text"] for a in (("count", "week"), ("days",), ("streak",), ("total", "month", "sets"), ("average", "week", "weight"), ("best", "all", "weight"), ("lowest", "all", "weight"), ("last", "all", "weight"), ("change", "all", "weight"), ("open", "all", "done"), ("share", "all", "done"), ("last",))] == ["3", "4", "3", "12", "60.2 kg", "90 kg", "55.5 kg", "65 kg", "-25 kg", "3", "25%", "24 Dec"]
    assert f("count", "week", "", 4) == {"label": "x", "text": "3 of 4", "share": .75} and mini.figure(PLAN, {"of": "best", "label": "x", "span": "all", "field": "weight", "goal": 5}, [], DAY)["text"] == "–"
    c = mini.chart(PLAN, rows, DAY)
    assert c["how"] == "bar" and "| Row \\| x | 90 |\n| Squat | 65 |" in c["table"]  # "squat" and "Squat" are one
    by_day = mini.chart({**PLAN, "chart": {"by": "sets", "of": "total", "how": "line", "field": ""}}, rows, DAY)
    assert by_day["how"] == "line" and by_day["table"].endswith("| 30 Nov | 9 |\n| 22 Dec | 3 |\n| 23 Dec | 4 |\n| 24 Dec | 5 |") and mini.chart(PLAN, rows[:1], DAY) is None
    note = mini.note(PLAN, rows, DAY)
    assert "Weight, the last 7 days: total 180.5 kg" in note and "2026-12-24: Exercise Squat, Sets 5, Weight 65 kg, Done yes" in note


def test_an_entry_is_checked():
    assert mini.entry(PLAN, {"exercise": " Squat ", "sets": "1,200", "weight": 62.5, "done": "yes", "other": 1}) == {"exercise": "Squat", "sets": 1200, "weight": 62.5, "done": False}
    for bad, why in (({"sets": "many"}, "has to be a number"), ({"sets": "nan"}, "number"), ({}, "at least one"), ({"done": False}, "at least one")):
        with pytest.raises(ValueError, match=why):
            mini.entry(PLAN, bad)
    with pytest.raises(ValueError, match="from 1 to 5"):
        mini.entry(mini.read("make a log of films with title and rating (1-5)"), {"rating": 9})
    assert b"'=1+1" in mini.as_csv(PLAN, [row("2026-12-24", exercise="=1+1", sets=-3)]) and b",-3," in mini.as_csv(PLAN, [row("2026-12-24", exercise="=1+1", sets=-3)])


def test_changes_in_words():
    p = mini.change(PLAN, "add notes and place (home / gym)")
    assert list(kinds(p).items())[-2:] == [("Notes", "text"), ("Place", "choice")]
    p = mini.change(mini.change(mini.change(p, "remove weight"), "rename it to Gym"), "goal 4")
    assert p["title"] == "Gym" and "Weight" not in kinds(p) and p["chart"] and p["figures"][0]["goal"] == 4 and all(g["field"] != "weight" for g in p["figures"])
    assert mini.change(p, "rename sets to rounds")["fields"][1] == {**p["fields"][1], "label": "Rounds"} and mini.change(p, "remove chart")["chart"] is None
    assert mini.change(p, "show the average by week") is None and mini.change(p, "remove colour") is None


async def test_from_words_to_an_answer(core):
    asked = []

    async def call(job, messages, **kw):
        asked.append(messages)
        text = json.dumps({"title": "Club fees", "fields": [{"id": "name", "label": "Name", "kind": "text"}, {"id": "paid", "label": "Paid", "kind": "check"}], "figures": [{"of": "open", "label": "Not paid", "span": "all", "field": "paid"}], "chart": {}}) if kw.get("schema") else "Ravi has not paid."
        if kw.get("on_text"):
            await kw["on_text"](text)
        return Reply(text=text, model="fake", provider="local")
    core.router.call = call
    chat = core.send(None, "a mini app for my cricket club to keep who paid the fees")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert m["content"].startswith("**Club fees** is on your Home page now. Fill in Name and Paid") and len(asked) == 1
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787") as c:
        c.cookies.set("errand", token(core.home))
        at = f"/api/panels/{m['meta']['panel']}"
        post = lambda **b: c.post(at, json=b, headers={"Origin": "http://127.0.0.1:8787"})
        for name, paid in (("Ravi", False), ("Sita", True)):
            r = await post(do="write", data={"name": name, "paid": paid})
        assert r.json()["figures"] == [{"label": "Not paid", "text": "1", "share": None}] and [x["data"]["name"] for x in r.json()["rows"]] == ["Sita", "Ravi"]
        assert (await post(do="write", data={})).status_code == 400 and (await post(do="write", data={"name": "x"}, day="1800-01-01")).status_code == 400 and (await post(do="tick")).status_code == 400
        gone = (await post(do="drop", row=r.json()["rows"][0]["id"])).json()
        assert gone["data"]["name"] == "Sita" and (await post(do="write", **gone)).json()["n"] == 2
        assert (await post(do="change", text="add a phone field")).json()["plan"]["fields"][-1]["label"] == "Phone" and len(asked) == 1
        assert (await c.get(at + "/csv")).text.splitlines()[0].endswith("Day,Name,Paid,Phone")
        talk = (await post(do="ask", text="how much did I spend, and who has not paid?")).json()["chat"]
        await asyncio.wait_for(core.turns[talk], 20)
        assert core.messages(talk)[-1]["content"] == "Ravi has not paid." and "Name Ravi, Paid no" in asked[-1][0]["content"]  # not from the list of what was spent
        assert (await post(do="delete")).status_code == 200 and not core.db.all("SELECT * FROM entries")
