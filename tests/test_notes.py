"""What is saved about the user is answered here, stays here, and guards what is suggested. Reminders really change."""
import asyncio
import datetime as dt
import time

import pytest

from errand import notes, once
from errand.core import Core

ROWS = [{"id": 1, "text": "I live in Pune"}, {"id": 2, "text": "The user is allergic to peanuts."}, {"id": 3, "text": "My sister's birthday is 4 March"}]


@pytest.mark.parametrize("text,has,gone", [
    ("what do you know about me", "- I live in Pune", []), ("What do you remember about me?", "allergic", []), ("show my notes", "4 March", []),
    ("forget that i am allergic to peanuts", "I deleted this note", [2]), ("delete the note about my sister's birthday", "4 March", [3]), ("forget about my car", "no note about that", []),
    ("forget everything about me", "delete all notes", []), ("delete all notes", "Deleted all 3 notes.", [1, 2, 3]), ("when is my sister's birthday", "You told me", []), ("am i allergic to anything", "peanuts”.", [])])
def test_answers(text, has, gone):
    said, ids = notes.about(text, ROWS, True)
    assert has in said and ids == gone


@pytest.mark.parametrize("text", ["what do you know about cricket", "forget it", "forget the last message", "how do i forget my ex", "suggest a snack for me", "what should i eat in pune", "remove the background", "when is diwali", "who is my prime minister", "don't forget to call me"])
def test_everything_else_goes_on(text):
    assert notes.about(text, ROWS, True) is None


def test_without_a_cloud_model_it_can_answer_itself():
    assert notes.about("when is my sister's birthday", ROWS, False) is None


@pytest.mark.parametrize("fact,answer,word", [
    ("The user is allergic to peanuts.", "How about a banana with peanut butter?", "peanut"), ("I am vegetarian", "Try a chicken wrap.", "chicken"), ("allergic to milk and eggs", "An omelette is quick.", "omelette"), ("lactose intolerant", "Have paneer tikka.", "paneer"),
    ("allergic to peanuts", "Roasted chana or an apple.", ""), ("allergic to peanuts", "Pick a bar without peanuts.", ""), ("I am vegetarian", "Paneer tikka with rice.", ""), ("allergic to dust", "A banana with peanut butter", ""), ("allergic to milk", "Coconut milk curry", ""), ("I live in Pune", "Peanut butter toast", "")])
def test_careful(fact, answer, word):
    got = notes.careful(answer, "suggest a snack", [fact])
    assert (word in got and fact in got) if word else got == ""


def test_not_outside_food():
    assert notes.careful("Peanut is a comic by Schulz; the chicken joke is old.", "tell me about comics", ["allergic to peanuts"]) == ""


NOW = dt.datetime(2026, 12, 23, 22, 0).timestamp()
SIX = dt.datetime(2026, 12, 24, 6, 0).timestamp()
at = lambda h, m=0, d=24: dt.datetime(2026, 12, d, h, m).timestamp()


@pytest.mark.parametrize("text,new", [("change it to 6:30", at(6, 30)), ("make it 7", at(7)), ("move it to 5 pm", at(17)), ("no change the alarm to 5:45 am", at(5, 45)), ("push it by 10 minutes", at(6, 10)), ("make it 15 minutes earlier", at(5, 45)), ("change it to friday", at(6, 0, 25)), ("change it to tomorrow at 6:30", at(6, 30)), ("change it to tomorrow at 5 pm", at(17)), ("make it tomorrow evening", at(18)), ("change it to half past six", 0), ("change the alarm to blue", 0)])
def test_moved(text, new):
    assert once.moved(text, SIX, NOW) == (True, new)


@pytest.mark.parametrize("text", ["make it shorter please?", "change it to blue", "make it every 5 minutes", "thanks", "change my password"])
def test_not_moved(text):
    assert once.moved(text, SIX, NOW) == (False, 0)


def test_before_it():
    said = "Your second meeting tomorrow is at 12:00."
    assert once.before_it("remind me 15 minutes before it", said, NOW)["next"] == at(11, 45)
    assert once.before_it("remind me 15 minutes before it", "Your meetings are at 10:00 and at 12:00.", NOW) is None
    assert once.before_it("remind me to call mom", said, NOW) is None
    for t, e in (("12 noon tomorrow.", ""), ("It is at 12.", "i have meetings tomorrow at 10, 12 and 4"), ("Your second meeting is at 12 pm.", "Got it, tomorrow")):
        assert once.before_it("remind me 15 minutes before it", t, NOW, e)["next"] == at(11, 45), t
    assert once.before_it("remind me 1 hour before", "It is at 12.", NOW, "on friday or on monday") is None


async def say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 10)
    return chat, core.messages(chat)[-1]


async def test_in_the_chat(core):
    async def none(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = none
    core.db.run("INSERT INTO memories(text,created) VALUES('allergic to peanuts',1)")
    a, m = await say(core, None, "what do you know about me")
    assert "allergic to peanuts" in m["content"] and m["meta"]["private"]
    sent = core.router._prepare(core._history(a), False)
    assert "peanuts" not in str(sent) and "what do you know" not in str(sent) and all(set(x) <= {"role", "content"} for x in sent)
    assert "peanuts" in str(core.router._prepare(core._history(a), True))
    a, m = await say(core, a, "forget that i am allergic to peanuts")
    assert not core.db.all("SELECT * FROM memories")
    _, m = await say(core, None, "what did i ask you today")
    assert "- what do you know about me" in m["content"] and "what did i ask" not in m["content"].split("\n", 1)[1]
    b, _ = await say(core, None, "remind me in 30 minutes to call mom")
    _, m = await say(core, b, "how much time is left")
    assert m["content"].startswith(("**30 minutes", "**29 minutes"))
    old = core.db.all("SELECT next FROM loops")[0]["next"]
    _, m = await say(core, b, "push it by 10 minutes")
    assert abs(core.db.all("SELECT next FROM loops")[0]["next"] - old - 600) < 1 and m["content"].startswith("Changed.")
    _, m = await say(core, None, "what reminders do i have")
    assert "call mom" in m["content"]
    await say(core, b, "cancel it")
    _, m = await say(core, None, "show my reminders")
    assert m["content"] == "No reminder, alarm or timer is set."


async def test_a_warning_beside_the_answer(core):
    core.db.run("INSERT INTO memories(text,created) VALUES('I am allergic to peanuts',1)")
    assert core._care("Try peanut butter toast.", "suggest a snack")["care"].startswith("Careful: this mentions peanut")
    assert core._care("Try an apple.", "suggest a snack") == {}
    hidden = str(core.router._prepare(core._memory("a snack"), False))
    assert "peanuts" not in hidden and "Never say that there are none" in hidden


@pytest.mark.parametrize("text,fact", [("note: spare key is with uncle ravi", "Spare key is with uncle ravi"), ("note that my locker number is 45", "My locker number is 45"), ("note down: gas booking number is 7718955555.", "Gas booking number is 7718955555"), ("keep in mind i am allergic to nuts", "I am allergic to nuts"),
                                       ("save this: car insurance ends on 5 march", "Car insurance ends on 5 march"), ("remember that my sister's name is asha", "My sister's name is asha"), ("make a note: ravi owes me nothing", "Ravi owes me nothing"), ("note: wifi password at home is on the router sticker", "Wifi password at home is on the router sticker"), ("remember my shoe size is 9", "My shoe size is 9")])
def test_an_order_to_note_something(text, fact):
    assert notes.told(text)[0] == fact and fact in notes.told(text)[1]


@pytest.mark.parametrize("text", ["remember to buy milk", "do you remember my name", "note: buy milk and eggs", "remember when we met", "write a note that says i am late", "what does note mean", "note that the meeting is on monday. write a mail about it", "remember me?", "i am vegetarian"])
def test_no_order_to_note_something(text):
    assert notes.told(text) == ("", "")


def test_a_password_is_no_note():
    for t in ("note: my gmail password is abc123", "remember that my atm pin is 4821"):
        fact, said = notes.told(t)
        assert not fact and "Accounts" in said and "abc123" not in said and "4821" not in said


async def test_a_note_is_there_in_the_next_chat_and_no_model_sees_it(tmp_path):
    core = Core(tmp_path)
    core.db.set("jobs", {j: {"provider": "nvidia", "model": "m"} for j in ("chat", "browse", "vision", "background")})

    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call

    async def say(text):
        chat = core.send(None, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return core.messages(chat)[-1]
    m = await say("note: the spare key is with uncle ravi")
    assert m["meta"]["private"] and [r["text"] for r in core.db.all("SELECT text FROM memories")] == ["The spare key is with uncle ravi"]
    assert "“The spare key is with uncle ravi”" in (await say("where is my spare key"))["content"] and "uncle ravi" in (await say("where is the spare key?"))["content"]
    await core.close()


async def test_it_after_a_note_is_the_note(tmp_path):
    core = Core(tmp_path)

    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call
    chat = core.send(None, "note: spare key is in the blue box")
    await asyncio.wait_for(core.turns[chat], 20)

    async def say(text):
        core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return core.messages(chat)[-1]
    for t in ("where is it", "so where was it again?"):
        m = await say(t)
        assert m["content"] == "You told me: “Spare key is in the blue box”." and m["meta"]["private"]
    assert (await say("forget it"))["content"] == "I deleted this note: “Spare key is in the blue box”." and not core.db.all("SELECT * FROM memories")
    await core.close()
