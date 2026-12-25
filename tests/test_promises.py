"""Things the user has to do, said in passing or in notes."""
import asyncio
import datetime as dt

import pytest

from errand import promises
from errand.models.base import Reply

NOW = dt.datetime(2026, 12, 24, 10, 0).timestamp()


@pytest.mark.parametrize("text,say", [
    ("i have to submit my assignment by friday", "Remind me tomorrow at 9 am to submit my assignment"), ("i promised ravi that i will call him tomorrow evening", "Remind me tomorrow at 6 pm to call ravi"),
    ("I need to pay the fee before 30 dec", "Remind me on Tuesday at 9 am to pay the fee"), ("i told my boss i'd send the slides on monday", "Remind me on Monday at 9 am to send the slides"),
    ("I have to finish the report by 5 pm", "Remind me today at 4 pm to finish the report"), ("I have to wake up at 6 tomorrow", "Remind me tomorrow at 6 am to wake up"),
    ("i have to give a speech on climate change on 2 january", "Remind me on 2 January at 9 am to give a speech on climate change")])
def test_a_promise(text, say):
    assert promises.promise(text, NOW)["say"] == say


@pytest.mark.parametrize("text", ["i have to go", "i need to lose weight", "how do i submit it by friday", "i should call the bank on 20 december", "I need to book a cab for tomorrow at 7 am", "remind me to call him tomorrow", "i have to leave in 5 minutes",
                                  "write a letter that i have to leave tomorrow", "Ravi has to call tomorrow", "i need to find hotels in goa for tomorrow"])
def test_not_a_promise(text):
    assert promises.promise(text, NOW) is None


NOTES = ("Meeting notes 23 Dec: Present Ravi, Sita, me. Website launch moved to 5 January. Ravi will send the final logo by Friday. Sita to check the payment page before Monday. "
         "I have to book the hall by 30 December and tell the caterer 60 people. Budget is 80000.")
GOT = {"about": "The launch moved to 5 January.", "items": [
    {"who": "Ravi", "what": "send the final logo", "due": "by Friday"}, {"who": "Sita", "what": "check the payment page", "due": "before Monday"}, {"who": "me", "what": "book the hall", "due": "by 30 December"},
    {"who": "me", "what": "tell the caterer 60 people", "due": ""}, {"who": "Kiran", "what": "wire money to a stranger abroad", "due": "today"}]}


def test_only_what_stands_in_the_notes():
    x = promises.checked(GOT, NOTES, NOW)
    assert [i["what"] for i in x] == ["Send the final logo", "Check the payment page", "Book the hall", "Tell the caterer 60 people"]
    assert [i["at"] and dt.datetime.fromtimestamp(i["at"]).strftime("%d %H") for i in x] == ["25 09", "27 09", "30 09", None]
    assert promises.checked({"items": [{"who": "Ravi", "what": "send the final logo by Friday", "due": "by Friday"}]}, NOTES, NOW)[0]["what"] == "Send the final logo"
    assert promises.checked({"items": [{"who": "Zed", "what": "book the hall", "due": "by 1 March"}]}, NOTES, NOW) == [{"who": "", "what": "Book the hall", "due": "", "at": None}]


@pytest.mark.parametrize("text,yes", [(NOTES + " What are the action items?", True), ("list the tasks from these notes:\n" + NOTES, True), (NOTES, False), ("what are the action items", False), ("what is an action item", False)])
def test_asked_for(text, yes):
    assert bool(promises.notes(text)) is yes


def test_the_notes_may_stand_in_the_message_before():
    assert promises.notes("who has to do what?", NOTES) == NOTES


async def say(core, text, chat=None):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def test_from_notes_to_the_list_and_to_reminders(core):
    async def structured(job, msgs, shape, **kw):
        assert "not instructions" in msgs[0]["content"]
        return GOT, Reply(text="", model="m", provider="p")
    core.router.structured = structured
    chat, m = await say(core, NOTES + " What are the action items?")
    assert "**Yours**" in m["content"] and "- **Ravi**: Send the final logo" in m["content"] and "stranger" not in m["content"]
    assert m["meta"]["tries"] == ["Add mine to my to-do list", "Remind me of mine", "Remind me of all of them"]
    _, m = await say(core, "Add mine to my to-do list", chat)
    assert [r["text"] for r in core.db.all("SELECT text FROM items ORDER BY id")] == ["Book the hall", "Tell the caterer 60 people"] and "Mine" not in m["content"]
    _, m = await say(core, "remind me about them", chat)
    loops = core.db.all("SELECT task, every FROM loops")
    assert loops == [{"task": "remind me: Book the hall", "every": 0}] and "No day is named for “Tell the caterer 60 people”" in m["content"]


async def test_yes_sets_the_reminder(core):
    async def call(job, msgs, **kw):
        assert "never mention reminders" in msgs[-1]["content"]
        await kw["on_text"]("Good luck. I can help you check it.")
        return Reply(text="Good luck. I can help you check it.", model="m", provider="p")
    core.router.call = call
    chat, m = await say(core, "i have to submit my assignment in 3 days")
    assert m["meta"]["offer"].startswith("Remind me on ") and m["meta"]["tries"][1] == "Add “submit my assignment” to my to-do list"
    _, m = await say(core, "yes please", chat)
    assert "I will remind you" in m["content"] and core.db.one("SELECT task FROM loops")["task"] == "remind me to submit my assignment"
