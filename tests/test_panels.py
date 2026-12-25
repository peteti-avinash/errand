"""The Home page: panels asked for in words, and cards that do something with one press."""
import asyncio
import json
import time

import pytest

from errand import panels
from errand.models.base import Reply


async def say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def calm(core):
    for _ in range(200):
        if not core.turns:
            return
        await asyncio.sleep(0.02)
    raise AssertionError("still busy")


def model(core, *texts):
    left = list(texts)

    async def call(job, messages, **kw):
        t = left.pop(0) if len(left) > 1 else left[0]
        if kw.get("on_text"):
            await kw["on_text"](t)
        return Reply(text=t, model="fake", provider="local")
    core.router.call = call


@pytest.mark.parametrize("text,kind,title,ask", [
    ("make a panel with the weather in Pune", "ask", "Weather in Pune", "the weather in Pune"), ("create a panel for my shopping list", "list", "Shopping list", None), ("panel: countdown to 14 March", "ask", "14 March", "how many days until 14 March"),
    ("make me a widget showing top 5 tech news every morning", "ask", "Top 5 tech news", "top 5 tech news"), ("add a gold price panel", "ask", "Gold price", "What is the gold price now?"), ("new panel: bitcoin price every hour", "ask", "Bitcoin price", "What is the bitcoin price now?"),
    ("build a panel to track my water", "count", "Water", None), ("make a water tracker", "count", "Water", None), ("put my reminders on my home page", "later", "Coming up", None), ("build a price tracker for iphone 17", "ask", "Price of iphone 17", "What is the price of iphone 17")])
def test_a_panel_in_words(text, kind, title, ask):
    p = panels.read(text)
    assert (p["kind"], p["title"]) == (kind, title) and (ask is None or p["ask"] == ask)


@pytest.mark.parametrize("text", ["add a contact panel to my website", "what is a solar panel", "find the best solar panels", "make a solar panel comparison", "add milk to my shopping list", "create a widget in react", "make a word counter", "track my order", "build a website for my shop", "put the milk in the fridge", "how do i pin a tab"])
def test_everything_else_goes_on(text):
    assert panels.read(text) is None


def test_goals_and_times():
    assert panels.read("make a panel to track glasses of water, 8 a day")["goal"] == 8
    assert panels.read("make me a widget showing top 5 tech news every morning")["often"] == {"every": 86400, "at": "08:00", "day": None} or panels.read("make me a widget showing top 5 tech news every morning")["often"]["at"]


async def test_a_question_becomes_a_panel_and_is_brought_up_to_date(core):
    model(core, "from the model")
    chat, m = await say(core, None, "make a panel for days until 1 January 2030")
    assert "is on your Home page" in m["content"] and m["meta"]["panel"]
    await calm(core)
    p = core.panels.all()[0]
    assert "days" in p["text"] and p["quick"] and p["title"] == "1 January 2030"
    assert p["chat"] != chat
    core.db.run("UPDATE messages SET created=created-90000 WHERE chat_id=?", p["chat"])
    core.panels.all(wake=True)  # Home is opened a day later
    await calm(core)
    assert time.time() - core.panels.all()[0]["at"] < 60
    for _ in range(5):
        core.panels.refresh(p["id"])
        await calm(core)
    assert len([m for m in core.messages(p["chat"]) if m["role"] == "user"]) <= 4  # its chat does not grow


async def test_with_a_model_it_is_asked_only_when_it_should(core):
    model(core, "first", "second")
    await say(core, None, "make a panel that shows a riddle for kids")
    await calm(core)
    p = core.panels.all()[0]
    assert p["text"] == "first" and not p["quick"] and p["often"] == ""
    core.db.run("UPDATE messages SET created=created-90000 WHERE chat_id=?", p["chat"])
    core.panels.all(wake=True)
    await calm(core)
    assert core.panels.all()[0]["text"] == "first"
    core.panels.refresh(p["id"])
    await calm(core)
    assert core.panels.all()[0]["text"] == "second"


async def test_every_morning_is_a_loop_without_messages_on_the_desktop(core):
    told = []

    async def tell(*a, **kw):
        told.append(a)
    core._tell = tell
    model(core, "a riddle")
    await say(core, None, "make a panel with a riddle for kids every morning")
    await calm(core)
    x = core.db.one("SELECT * FROM loops")
    p = core.panels.all()[0]
    assert x["chat_id"] == p["chat"] and p["often"] and p["text"] == "a riddle" and p["next"] > time.time()
    core.db.run("UPDATE loops SET next=?", time.time() - 1)
    assert core.tick()
    await calm(core)
    assert not told
    core.panels.delete(p["id"])
    assert not core.db.all("SELECT * FROM loops") and not core.db.one("SELECT 1 FROM chats WHERE id=?", p["chat"])


async def test_an_answer_that_fails_keeps_the_one_before(core):
    from errand.models.base import ModelError
    model(core, "good")
    await say(core, None, "make a panel that shows a riddle for kids")
    await calm(core)

    async def call(*a, **kw):
        raise ModelError("network", "No connection.")
    core.router.call = call
    core.panels.refresh(1)
    await calm(core)
    p = core.panels.all()[0]
    assert p["text"] == "good" and p["trouble"]


async def test_pin_an_answer(core):
    model(core, "Paris is the capital.", "again")
    chat, m = await say(core, None, "pin this")
    assert "no answer above" in m["content"] and not core.panels.all()
    chat, _ = await say(core, None, "tell me about paris")
    _, m = await say(core, chat, "pin this")
    p = core.panels.all()[0]
    assert "**About paris**" in m["content"] or "**Paris**" in m["content"] or p["title"] in m["content"]
    assert p["text"] == "Paris is the capital." and not p["busy"]  # not asked again


async def test_notes_are_not_pinned(core):
    core.db.run("INSERT INTO memories(text,created) VALUES('I am allergic to peanuts',1)")
    chat, _ = await say(core, None, "what do you know about me")
    await say(core, chat, "pin this")
    assert not core.panels.all()


async def test_lists_counters_and_what_is_next(core):
    await say(core, None, "add milk and eggs to my shopping list")
    await say(core, None, "make a panel for my shopping list")
    await say(core, None, "make a panel for my shopping list")
    await say(core, None, "remind me in 2 hours to call mom")
    await say(core, None, "put my reminders on my home page")
    await say(core, None, "make a panel to track glasses of water, 2 a day")
    got = {p["kind"]: p for p in core.panels.all()}
    assert len(core.panels.all()) == 3 and [i["text"] for i in got["list"]["items"]] == ["Milk", "Eggs"] and "call mom" in got["later"]["later"][0]["text"]
    i = got["count"]["id"]
    core.panels.tick(i, -1)
    assert core.panels.one(i)["week"][-1]["n"] == 0
    for _ in range(2):
        core.panels.tick(i, 1)
    t = time.localtime()
    for d in (1, 2):
        core.db.run("INSERT INTO ticks VALUES(?,?,2)", i, time.strftime("%Y-%m-%d", time.localtime(time.mktime((t[0], t[1], t[2] - d, 12, 0, 0, 0, 0, -1)))))
    assert core.panels.one(i)["week"][-1]["n"] == 2 and core.panels.one(i)["streak"] == 3
    core.panels.tick(i, -1)
    assert core.panels.one(i)["streak"] == 2  # today is not over yet
    with pytest.raises(ValueError):
        core.panels.tick(got["list"]["id"], 1)


async def test_cards_say_what_waits_and_can_be_put_away(core):
    now = time.time()
    assert core.panels.cards() == []
    core.db.run("INSERT INTO features(title,what,wish,phrases,examples,code,created,changed) VALUES('Fuel cost','Petrol for a trip.','x','[]','[]','',1,1)")
    c = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Shoes',1,1)")
    core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,?,'unfinished',?)", c, "find red shoes", now)
    core.add_message(c, "assistant", "I got stuck.")
    s = core.db.run("INSERT INTO chats(title,created,updated) VALUES('My orders',1,1)")
    core.add_message(s, "assistant", "Please sign in.", signin={"account": 1, "name": "Main", "address": "www.shop.test"})
    w = core.db.run("INSERT INTO chats(title,created,updated) VALUES('Phone',1,1)")
    x = core.db.run("INSERT INTO loops(chat_id,task,mode,every,next,created,active,until) VALUES(?,'price of iPhone 17','browse',3600,1,1,0,'below 70000')", w)
    core.add_message(w, "assistant", "It costs 69,000.", links=[{"name": "iPhone", "url": "https://shop.test/iphone"}])
    core.add_message(w, "assistant", "**It has happened: x.** What I found: “₹69,000”. I stopped looking.", loop=x)
    cards = {c["kind"]: c for c in core.panels.cards()}
    assert set(cards) == {"feature", "watch", "signin", "undone"}
    assert cards["undone"]["do"][0] == {"label": "Try again", "chat": c, "say": "find red shoes"} and cards["watch"]["text"] == "₹69,000" and cards["watch"]["do"][0]["url"] == "https://shop.test/iphone"
    assert cards["signin"]["title"] == "Waiting for your sign-in at shop.test"
    core.panels.put_away(cards["undone"]["key"])
    core.db.run("INSERT INTO signed(account,host,at) VALUES(1,'www.shop.test',?)", time.time() + 1)
    core.builder.switch(1, True)
    assert {c["kind"] for c in core.panels.cards()} == {"watch"}
    core.add_message(c, "assistant", "Stuck again.")
    assert "undone" in {c["kind"] for c in core.panels.cards()} and json  # something new happened there


async def test_one_step_ahead(core):
    import datetime as dt
    day = lambda n: (lambda d: f"{d.day} {d:%B}")(dt.date.today() + dt.timedelta(n))
    for t in (f"My exam is on {day(4)}", f"Mom's birthday is {day(2)}", f"My flight to Goa is on {day(30)}", f"I was born on {day(1)} 1990", "I am allergic to peanuts", "I work tomorrow"):
        core.db.run("INSERT INTO memories(text,created) VALUES(?,1)", t)
    a, b = core.panels.cards()
    assert a["title"] == f"In 2 days: Mom's birthday is {day(2)}" and a["do"][0]["label"] == "Write a message" and b["do"][0]["label"] == "Make a study plan"
    r = b["do"][1]["remind"]
    assert dt.datetime.fromtimestamp(r["at"]) == dt.datetime.combine(dt.date.today() + dt.timedelta(3), dt.time(19))
    core.panels.remind(r["at"], r["text"])
    x = core.db.one("SELECT * FROM loops")
    assert x["every"] == 0 and x["next"] == r["at"] and x["task"] == f"remind me My exam is on {day(4)}"
    with pytest.raises(ValueError):
        core.panels.remind(time.time() - 5, "x")
    core.db.run("DELETE FROM memories")
    c = core.db.run("INSERT INTO chats(title,created,updated) VALUES('w',1,1)")
    core.add_message(c, "assistant", "**Pune**\n\n- Today, Wednesday: sunny, 19 to 29 °C, 0% chance of rain\n- Tomorrow, Thursday: rain, 19 to 24 °C, 85% chance of rain\n- Friday: rain, 90% chance of rain", weather={"place": "Pune"})
    w, = core.panels.cards()
    assert w["title"] == "Rain is likely tomorrow: 85%" and w["do"][0]["remind"]["text"] == "to take an umbrella"


@pytest.mark.parametrize("text,title,goal", [("track my water, 8 glasses a day", "Water", 8), ("keep track of my push-ups", "Push-ups", 0), ("count how many cups of coffee i drink a day", "Cups of coffee", 0), ("log my workouts", "Workouts", 0)])
def test_a_counter_without_the_word_panel(text, title, goal):
    assert panels.read(text) == {"kind": "count", "title": title, "goal": goal}


@pytest.mark.parametrize("text", ["track my order", "track my expenses daily", "count my words", "track my flight every day", "count the pages in this pdf", "track my phone", "how many glasses of water should i drink a day"])
def test_what_is_no_counter(text):
    assert panels.read(text) is None


async def test_the_list_that_was_spoken_about(core):
    """"Put the list on my home page" made a panel that asked a model "What is the list"."""
    chat, _ = await say(core, None, "add eggs, bread to my shopping list")
    _, m = await say(core, chat, "put the list on my home page")
    assert "**Shopping list**" in m["content"] and [(p["kind"], p["title"]) for p in core.panels.all()] == [("list", "Shopping list")]


async def test_pinning_never_repeats_what_was_done(core):
    """A pinned "add eggs to my list" would add them each time that the panel is brought up to date."""
    chat, _ = await say(core, None, "add eggs to my shopping list")
    await say(core, chat, "pin this")
    chat, _ = await say(core, None, "remind me tomorrow at 9 to call mom")
    await say(core, chat, "pin this")
    assert sorted(p["kind"] for p in core.panels.all()) == ["later", "list"]


@pytest.mark.parametrize("text,ask", [("put my expenses on my home page", "chart my expenses"), ("pin my weight chart to my home page", "chart my weight"), ("show my spending on the home page", "chart my spending"), ("make a panel that shows my spending this month", "chart my spending this month"), ("put my sleep log on my home page", "chart my sleep"),
                                      ("make a panel with who owes me money", "who owes me money")])
def test_a_tile_of_what_the_program_keeps(text, ask):
    assert panels.read(text)["ask"] == ask


async def test_such_a_tile_follows_at_once(core):
    async def say(text, chat=None):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        for t in list(core.turns.values()):
            await asyncio.wait_for(t, 20)
        return core.messages(chat)[-1]
    await say("i spent 250 on lunch")
    await say("put my spending on my home page")
    await say("i weigh 72 kg")
    tile = lambda: core.panels.all()[0]
    assert "₹250" in tile()["text"] and tile()["chart"] == "bar" and tile()["quick"]
    await say("i spent 1000 on petrol")
    assert "₹1,250" in tile()["text"]
    assert "write it down" in (await say("track my expenses"))["content"] and "I weigh 72 kg" in (await say("track my weight"))["content"]
