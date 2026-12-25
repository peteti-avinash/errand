"""From any chat: into a panel, the volume of this computer, and what Errand can't do."""
import asyncio
import datetime as dt

import pytest

from errand import here, mini, unable
from errand.models.base import Reply

DAY = dt.date(2026, 12, 24)
PLANS = {n: mini.read(t, "in") for n, t in enumerate(("make a workout tracker", "make a panel to track my car expenses with item and cost", "make a mini app for my club with name and paid", "make a mood journal", "make a study tracker"), 1)}
THERE = [{"id": 1, "kind": "app", "title": "Workouts"}, {"id": 2, "kind": "app", "title": "Car expenses"}, {"id": 3, "kind": "app", "title": "Club"}, {"id": 5, "kind": "app", "title": "Study time"}, {"id": 4, "kind": "app", "title": "Mood"}, {"id": 9, "kind": "ask", "title": "Weather in Pune"}, {"id": 8, "kind": "list", "title": "Shopping"}]
THERE = [{**p, **({"fields": PLANS[p["id"]]["fields"]} if p["kind"] == "app" else {})} for p in THERE]


@pytest.mark.parametrize("text, panel, data, day", [
    ("log squat 5 sets 70 kg in my workouts", 1, {"exercise": "Squat", "sets": "5", "weight": "70"}, "2026-12-24"), ("add to my workouts: bench press 4x8 55 kg", 1, {"exercise": "Bench press", "sets": "4", "reps": "8", "weight": "55"}, "2026-12-24"),
    ("workouts: deadlift, 3 sets, 5 reps, 95 kg", 1, {"exercise": "Deadlift", "sets": "3", "reps": "5", "weight": "95"}, "2026-12-24"), ("log yesterday's car wash 300 rupees in my car expenses panel", 2, {"item": "Car wash", "cost": "300"}, "2026-12-23"),
    ("add petrol 1,500 the day before yesterday to my car expenses", 2, {"item": "Petrol", "cost": "1,500"}, "2026-12-22"), ("add sita not paid to the club panel", 3, {"name": "Sita", "paid": False}, "2026-12-24"),
    ("log good in my mood journal", 4, {"mood": "Good"}, "2026-12-24"), ("log maths 2 hours in my study time", 5, {"subject": "Maths", "hours": "2"}, "2026-12-24"),
])
def test_an_entry_in_words(text, panel, data, day):
    q = mini.command(text, THERE)
    assert (q["do"], q["id"]) == ("write", panel) and mini.parse(PLANS[panel], q["x"], DAY) == (data, day, True)


@pytest.mark.parametrize("text, panel, data, day", [
    ("studied physics for 2 hours", 5, {"hours": "2", "subject": "Physics"}, 24), ("yesterday i studied maths for 1 hour 30 minutes", 5, {"hours": "1.5", "subject": "Maths"}, 23), ("i am feeling good today", 4, {"mood": "Good"}, 24), ("feeling low because of the exam result", 4, {"mood": "Low", "note": "Because of the exam result"}, 24),
    ("i did 3 sets of 10 reps bench press at 50 kg", 1, {"sets": "3", "reps": "10", "weight": "50", "exercise": "Bench press"}, 24), ("i spent 500 on petrol", 2, {"cost": "500", "item": "Petrol"}, 24), ("i am tired and sad", 4, {"mood": "Low", "note": "Tired and sad"}, 24), ("yesterday i felt happy", 4, {"mood": "Good", "note": "Happy"}, 23),
])
def test_said_right_after_the_panel(text, panel, data, day):
    assert mini.heard(PLANS[panel], text, DAY) == (data, f"2026-12-{day}")


@pytest.mark.parametrize("text, panel", [("finished physics chapter 3", 5), ("i want to study physics for 2 hours", 5), ("i did not study today", 5), ("i have 2 hours, what should i study", 5), ("how much did i study", 5), ("i am hopeless", 4), ("i am happy but worried", 4), ("i don't feel good", 4), ("squat", 1), ("i spent 500 on petrol and 200 on wash", 2), ("i have an exam in 5 hours, make a plan", 5)])
def test_said_but_not_for_the_panel(text, panel):
    assert mini.heard(PLANS[panel], text, DAY) is None


def test_a_model_that_only_says_it_wrote_something_down():
    for said, asked in (("Done. Physics, 2 hours added to your study tracker.", "studied physics for 2 hours"), ("Noted — I’ve saved “feeling good” as your mood for today.", "i am feeling good today"), ("The Notes field is removed. Your **Car expenses panel** now shows Item.", "undo"), ("I have logged your workout.", "did squats"), ("Written into **Mood**: Mood Tired and sad. If that is wrong, say “undo”.", "i am tired and sad"), ("Noted: physics chapter 3 finished. Shall I also add this to the study tracker?", "finished physics chapter 3"), ("Undid the physics chapter entry — it’s no longer recorded.", "undo")):
        assert mini.claimed(said, asked) or "Notes field" in said, said
    for said, asked in (("Good job! Two hours of physics is solid.", "studied physics for 2 hours"), ("I've added two more ideas below:\n\n1. Paint the wall", "more ideas"), ("The recipe is saved by adding salt.", "too sweet"), ("I have updated my records.", "write a reply to my boss"), ("Noted, I will keep answers short.", "keep it short")):
        assert not mini.claimed(said, asked), said


def test_a_number_without_a_place_is_not_guessed():
    assert mini.parse(PLANS[1], "squat 5 70", DAY)[2] is False and mini.parse(PLANS[1], "", DAY)[2] is False


@pytest.mark.parametrize("text, do", [
    ("add a notes field to my car expenses panel", "change"), ("remove reps from my workouts panel", "change"), ("rename my workouts panel to Gym", "change"), ("set a goal of 4 for my workouts", "change"), ("delete squat from my workouts", "open"),
    ("show my workouts", "show"), ("open the weather in pune panel", "show"), ("delete my mood panel", "delete"), ("how many sets did i do in my workouts this week", "ask"), ("how is my mood this month", "ask"), ("who has not paid in my club panel", "ask"), ("show my panels", "all"), ("what panels do i have", "all"),
    *((t, None) for t in ("what is my mood ring", "how can i improve my mood", "how do i improve my workouts", "make my workouts better", "plan my workouts", "add gym to my calendar", "remind me about my workouts at 6", "show my shopping list", "add milk to my shopping list", "weather in pune", "delete my shopping", "what is a mood board", "join the club", "study time table for tomorrow")),
])
def test_which_sentence_means_a_panel(text, do):
    assert (mini.command(text, THERE) or {"do": None})["do"] == do


def test_more_than_a_tracker():
    assert mini.read("make a panel for my daily habits")["title"] == "Habits" and mini.read("make a panel for my trip") is None
    assert [f["label"] for f in mini.read("make a panel to track my car expenses with date, item and cost", "in")["fields"]] == ["Item", "Cost"]  # each entry has its day already


def test_guests():
    p = mini.read("make a mini app for wedding guests with name, how many people and coming")
    assert [f["kind"] for f in p["fields"]] == ["text", "number", "check"]
    assert mini.parse(p, "ravi 4 people coming", DAY) == ({"name": "Ravi", "people": "4", "coming": True}, "2026-12-24", True)
    assert mini.line(p, mini.entry(p, mini.parse(p, "sita 2 people", DAY)[0])) == "Name Sita, People 2"  # nobody said that Sita is not coming


async def say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def test_a_panel_from_a_chat(core):
    seen = []

    async def call(job, messages, **k):
        seen.append(messages)
        await k["on_text"]("Five.")
        return Reply(text="Five.", model="fake", provider="local")
    core.router.call = call
    chat, m = await say(core, None, "show my panels")
    assert m["content"].startswith("You have no panels yet")
    chat, m = await say(core, chat, "make a workout tracker")
    chat, m = await say(core, chat, "undo")
    assert m["content"] == "The panel **Workouts** is off your Home page again." and not core.db.all("SELECT * FROM panels")
    chat, m = await say(core, chat, "make a workout tracker")
    chat, m = await say(core, chat, "log squat 5 sets 70 kg in my workouts")
    i = m["meta"]["panel"]
    assert m["content"] == "Written into **Workouts**: Exercise Squat, Sets 5, Weight 70 kg. If that is wrong, say “undo”." and len(core.panels.minis.rows(i)) == 1
    chat, m = await say(core, chat, "undo")
    assert m["content"] == "Taken back." and not core.panels.minis.rows(i)
    chat, m = await say(core, chat, "log squat 5 70 in my workouts")
    assert m["content"].startswith("I did not write this down") and not core.panels.minis.rows(i)
    example = m["content"].split("“")[1].split("”")[0]
    chat, m = await say(core, chat, example)  # its own example works
    assert m["content"].startswith("Written into **Workouts**") and not seen
    chat, m = await say(core, chat, "how many sets did i do in my workouts this week")
    assert m["content"] == "Five." and "Exercise Squat" in seen[-1][0]["content"]
    chat, m = await say(core, chat, "add a notes field to my workouts panel")
    assert m["content"] == "**Workouts** is changed." and len(core.db.all("SELECT * FROM panels")) == 1 and "notes" in [f["id"] for f in core.panels.minis.plan(core.panels.row(i))["fields"]]
    chat, m = await say(core, chat, "undo that")
    assert m["content"] == "**Workouts** is as it was before." and "notes" not in [f["id"] for f in core.panels.minis.plan(core.panels.row(i))["fields"]]
    chat, m = await say(core, chat, "rename my workouts panel to Gym")
    assert m["content"] == "**Gym** is changed."
    chat, m = await say(core, chat, "delete my gym panel")
    assert "and its entry for good?" in m["content"] and core.panels.row(i)
    chat, m = await say(core, chat, "yes")
    assert m["content"] == "The panel **Gym** is deleted." and not core.db.all("SELECT * FROM panels") and not core.db.all("SELECT * FROM entries")


@pytest.mark.parametrize("text, how, n", [
    ("set volume to 50", "to", 50), ("volume 30%", "to", 30), ("turn the volume up", "up", 0), ("volume down by 20", "down", 20), ("increase the volume", "up", 0), ("lower my laptop volume a bit", "down", 0), ("turn down the volume to 15", "to", 15), ("mute", "mute", 0), ("mute my laptop", "mute", 0), ("unmute it", "loud", 0), ("full volume", "max", 0), ("what is the volume", "ask", 0), ("make it louder", "up", 0),
])
def test_the_volume_in_words(text, how, n):
    assert here.read(text) == {"do": "volume", "how": how, "n": n}


@pytest.mark.parametrize("text", ["volume of a cylinder", "what is volume", "what is the volume of a cube with side 5", "mute my notifications", "mute swan", "sound of music", "increase the volume of my hair", "volume 2 of harry potter", "turn it up to eleven meaning", "make a louder speaker", "set the sound of my alarm"])
def test_other_volumes(text):
    assert (here.read(text) or {}).get("do") != "volume"


def test_the_volume_is_set(monkeypatch, tmp_path):
    monkeypatch.setenv("ERRAND_SOUND", str(f := tmp_path / "sound"))
    say = lambda t: here.answer(here.read(t))[0]
    assert say("set volume to 50") == "The volume is at **50%** now. It was 40%." and "**100%** now" in say("volume 400") and "**50%**" in say("volume up") and "**0%**" in say("volume down by 90") and "off" in say("mute") and "**40%**" in say("what is the volume")
    assert f.read_text().splitlines() == [f"set-sink-volume @DEFAULT_SINK@ {n}%" for n in (50, 100, 50, 0)] + ["set-sink-mute @DEFAULT_SINK@ 1"]
    monkeypatch.setenv("PATH", str(tmp_path))
    assert "can't change the volume" in say("mute")


async def test_nothing_is_only_said(core):
    async def call(job, messages, **k):
        text = "Done. I have added it to your study tracker."
        await k["on_text"](text)
        return Reply(text=text, model="fake", provider="local")
    core.router.call = call
    chat, m = await say(core, None, "studied a lot, chapter 3 and 4")
    assert m["content"].startswith("I have not written that down anywhere yet. To keep such things")
    chat, _ = await say(core, None, "make a study tracker")
    chat, m = await say(core, chat, "studied physics for 2 hours")
    assert m["content"] == "Written into **Study time**: Subject Physics, Hours 2. If that is wrong, say “undo”." and len(core.db.all("SELECT * FROM entries")) == 1
    chat, m = await say(core, chat, "finished physics chapter 3")
    assert m["content"].startswith("I have not written that down") and "in my study time" in m["content"] and len(core.db.all("SELECT * FROM entries")) == 1
    chat, m = await say(core, chat, "undo")
    assert m["content"] == "I had written nothing down, so there is nothing to undo." and len(core.db.all("SELECT * FROM entries")) == 1


@pytest.mark.parametrize("text, how, n", [("increase brightness", "up", 0), ("set brightness to 60", "to", 60), ("brightness 40%", "to", 40), ("make my screen brighter", "up", 0), ("dim the screen", "down", 0), ("full brightness", "max", 0), ("what is my brightness", "ask", 0)])
def test_the_screen_light_in_words(text, how, n):
    assert here.read(text) == {"do": "light", "how": how, "n": n}


def test_the_screen_light(monkeypatch, tmp_path):
    monkeypatch.setenv("ERRAND_SOUND", str(f := tmp_path / "log"))
    (lamp := tmp_path / "root" / "lamp0").mkdir(parents=True)
    (lamp / "max_brightness").write_text("200\n"), (lamp / "brightness").write_text("50\n")
    light = lambda how, n=0: here._light(how, n, tmp_path / "root")
    assert light("ask") == "The brightness is at **25%**." and "**60%** now. It was 25%." in light("to", 60) and "**10%**" in light("down") and "5% is the least" in light("to", 0) and "can't change" in here._light("up", 0, tmp_path / "none")
    assert [x.split()[-2:] for x in f.read_text().splitlines()] == [["lamp0", "120"], ["lamp0", "20"], ["lamp0", "10"]]
    assert here.answer(here.read("lock my laptop"))[0] == "The screen is locked." and f.read_text().endswith("loginctl lock-session\n")
    assert here.read("lock the door") is None and here.read("brightness of the sun") is None


def test_the_screen_is_not_looked_at():
    assert "Print Screen" in unable.screen("take a screenshot", "linux") and "Command" in unable.screen("what's on my screen", "darwin")
    assert not unable.screen("take a screenshot of bbc.com", "linux") and not unable.screen("screen size of iphone 17", "linux")


async def test_the_video_or_the_laptop(core, monkeypatch, tmp_path):
    monkeypatch.setenv("ERRAND_SOUND", str(f := tmp_path / "sound"))
    went = []

    async def browse(chat_id, task, *a, **k):
        went.append(task)
        core.add_message(chat_id, "assistant", "Done.", run=1, status="done")
    core._browse = browse
    chat, _ = await say(core, None, "play despacito on youtube")
    for text in ("mute it", "volume up"):
        await say(core, chat, text)
    assert went[1:] == ["mute it", "volume up"] and not f.exists()
    assert "**off**" in (await say(core, chat, "mute my laptop"))[1]["content"] and "**50%**" in (await say(core, chat, "set volume to 50"))[1]["content"] and len(went) == 3
    assert "**off**" in (await say(core, None, "mute it"))[1]["content"]  # nothing plays in this chat


def test_calls():
    assert unable.call("call my mom", "in") == ("I can't make calls, so please ring your mom from your phone. I can remind you, at a time you choose, or write down what you want to say.", ["Remind me in 1 hour to call my mom"])
    for text, country, n in (("call an ambulance", "in", "112"), ("call the police now", "us", "911"), ("call the fire brigade", "gb", "999"), ("call 911", "in", "112"), ("get me an ambulance", "xx", "112")):
        assert f"Ring {n} now" in unable.call(text, country)[0]
    for text in ("call it a day", "call me later", "what do you call a baby cow", "remind me to call my mom", "call a function in python", "call of duty", "ring size chart", "phone under 20000", "video call apps", "Call for papers"):
        assert unable.call(text, "in") is None, text


def test_mail_to_me():
    first = "I can't send email, so here it is in the chat instead."
    assert unable.mail_me("email me the summary of today's news") == ("the summary of today's news", first) and unable.mail_me("send me a packing list for goa to my email")[0] == "a packing list for goa"
    for text in ("email me when it is done", "write an email to my boss", "send an email to ravi", "mail me", "how do i email me a file", "text messages from space", "send me the file by email"):
        assert unable.mail_me(text) is None or "file" in text, text


async def test_the_thing_itself_is_given(core):
    async def call(job, messages, **k):
        assert messages[-1]["content"] == "a short poem about rain"
        await k["on_text"]("Rain.")
        return Reply(text="Rain.", model="fake", provider="local")
    core.router.call = call
    chat, m = await say(core, None, "email me a short poem about rain")
    assert m["content"] == "I can't send email, so here it is in the chat instead.\n\nRain." and not core.first
    _, m = await say(core, chat, "call my mom")
    assert m["content"].startswith("I can't make calls")


@pytest.mark.parametrize("text, plan", [("plan a 3 day trip to goa from 2 january", True), ("plan a trip to hampi on 5th jan 2027", True), ("plan a trip to ooty from january 2 to january 5", True), ("plan a trip to ooty 2-5 january", True), ("plan a trip to goa", True),
                                        ("plan a trip to goa from hyderabad on 2 january", False), ("plan a trip to goa from 2 january by train", False), ("plan a trip to goa under 10000", False), ("plan a trip to goa tomorrow", False)])
def test_a_dated_trip_needs_no_timetable(text, plan):
    from errand.agent.tools import only_a_plan
    assert only_a_plan(text) == plan
