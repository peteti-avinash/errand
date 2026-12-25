"""Lists are kept by the program, in every chat, and only what is there is said to be there."""
import asyncio

import pytest

from errand import lists


@pytest.mark.parametrize("text,do,key,x", [
    ("add milk and eggs to my shopping list", "add", "shopping", "milk and eggs"), ("Please add 2 kg rice, dal to the grocery list", "add", "shopping", "2 kg rice, dal"), ("add to my to-do list: call the bank", "add", "to-do", "call the bank"), ("put passport on my packing list", "add", "packing", "passport"),
    ("what's on my shopping list?", "show", "shopping", ""), ("show me my todo list", "show", "to-do", ""), ("my shopping list", "show", "shopping", ""), ("remove eggs from my shopping list", "drop", "shopping", "eggs"), ("cross milk off my shopping list", "drop", "shopping", "milk"),
    ("clear my shopping list", "clear", "shopping", ""), ("shopping list me doodh add karo", "add", "shopping", "doodh"), ("shopping list se doodh hatao", "drop", "shopping", "doodh"), ("meri shopping list dikhao", "show", "shopping", ""), ("show my lists", "all", "", "")])
def test_understood(text, do, key, x):
    assert lists.read(text) == {"do": do, "list": key, "x": x}


@pytest.mark.parametrize("text", ["make a shopping list for pasta", "add it to my amazon wish list", "add this song to my playlist", "add 5 to the list in python", "what is a linked list", "give me the full list", "add bread too", "remove eggs", "list the states of india", "add tamil nadu", "show the price list",
                                  "add a reminder for 6", "what is on the menu", "check the class list", "write a to do list for a wedding", "delete the first list"])
def test_everything_else_goes_on(text):
    assert lists.read(text) is None


def test_only_right_after_a_list():
    r = lambda t: (lists.read(t, "shopping") or {}).get("do")
    assert [r(t) for t in ("add bread too", "bread too", "remove eggs", "i bought the milk", "what's left", "clear it", "and add butter")] == ["add", "add", "drop", "drop", "show", "clear", "add"]
    assert not any(map(r, ("thanks", "what is the capital of france", "how much is milk", "add it to my calendar", "how do i make bread?", "search for bread")))


async def test_a_list_outlives_the_chat(core):
    async def none(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = none

    async def say(chat, text):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 10)
        return chat, core.messages(chat)[-1]["content"]
    a, m = await say(None, "add milk, eggs and 2 kg basmati rice to my shopping list")
    assert m == "Added **Milk**, **Eggs** and **2 kg basmati rice**. Your shopping list:\n\n- Milk\n- Eggs\n- 2 kg basmati rice"
    a, m = await say(a, "add bread and milk too")
    assert m.startswith("Added **Bread**. **Milk** was on it already.")
    b, m = await say(None, "what is on my shopping list")
    assert m.endswith("- Milk\n- Eggs\n- 2 kg basmati rice\n- Bread")
    b, m = await say(b, "i bought the rice and eggs")
    assert m.startswith("Removed **2 kg basmati rice** and **Eggs**.") and m.endswith("- Milk\n- Bread")
    b, m = await say(b, "remove cheese")
    assert m.startswith("I can't tell which one **Cheese** is.") and m.endswith("- Milk\n- Bread")
    b, m = await say(b, "clear it")
    assert m == "I emptied your shopping list. It had: Milk, Bread."
    b, m = await say(b, "add call mom and dad, pay rent to my to-do list")
    assert m.endswith("- Call mom and dad\n- Pay rent")
    c = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
    core.add_message(c, "user", "what do I need for pasta")
    core.add_message(c, "assistant", "You need:\n- **Pasta**\n- Tomatoes\n1. Garlic")
    _, m = await say(c, "add these to my shopping list")
    assert m.endswith("- Pasta\n- Tomatoes\n- Garlic")
    _, m = await say(None, "show my lists")
    assert "**Shopping**: 3 items" in m and "**To-do**: 2 items" in m


def test_one_thing_in_quotes():
    assert lists.parts("“send the report to ramesh and sita”", "to-do") == ["send the report to ramesh and sita"]
