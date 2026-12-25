"""Several things in one message."""
import asyncio

import pytest

from errand import batch
from errand.models.base import Reply

heavy = lambda t: any(w in t for w in ("price", "weather", "hotel", "ppt"))


@pytest.mark.parametrize("text,items", [
    ("do these:\n1. gold price today\n2. weather in pune\n3. write a leave letter", ["gold price today", "weather in pune", "write a leave letter"]),
    ("please do these things for me\n- find hotels in goa\n- write a poem on rain", ["find hotels in goa", "write a poem on rain"]),
    ("gold price today\nweather in pune tomorrow", ["gold price today", "weather in pune tomorrow"]),
    ("1. gold price today 2. weather in pune", ["gold price today", "weather in pune"]),
    ("do these at the same time: gold price today; weather in pune; make a ppt on rain", ["gold price today", "weather in pune", "make a ppt on rain"]),
    ("Can you do these 3 things: check gold price, write a leave letter and tell me a joke", ["check gold price", "write a leave letter", "tell me a joke"]),
    ("my tasks for today:\n* compare jio and airtel plans\n* write a birthday wish", ["compare jio and airtel plans", "write a birthday wish"])])
def test_lists_of_tasks(text, items):
    assert batch.split(text, heavy) == {"items": items, "order": False}


@pytest.mark.parametrize("text", ["add to my list:\n- milk\n- eggs", "summarise these points:\n1. what is rain\n2. how it forms", "1. what is gravity\n2. who found it\n3. why do things fall", "write a letter:\nDear sir,\nI am ill", "gold price today", "what is 3.5 + 2. 4",
                                  "do this: write a poem", "translate these:\n- how are you\n- where is the station", "find hotels in goa\nunder 2000", "Recipe:\n1. boil water\n2. add tea", "do these:\n" + "\n".join(f"{i}. find thing {i}" for i in range(1, 12)), "", "- ", "remind me: call mom, buy milk"])
def test_one_task_stays_one(text):
    assert batch.split(text, heavy) is None


def test_one_needs_the_other():
    assert batch.split("do these:\n1. find hotels in goa under 2000\n2. then open the cheapest one", heavy)["order"]
    assert batch.split("1. find the weather in goa\n2. make a ppt about it", heavy)["order"]


def test_the_gist():
    assert batch.gist("# Title\n\nHere is the price:\n\n**₹12,500** for a gram, see [IBJA](https://x.y).\n\nMore.") == "**₹12,500** for a gram, see IBJA."
    assert len(batch.gist("word " * 200)) < 250 and batch.gist("") == "" and batch.gist("# Only a title") == "Only a title" and batch.gist("- one\n- two") == "one"
    assert batch.gist("**Hyderabad, India**\n\nTomorrow: cloudy, 18 to 28 °C.\n\nSource: x") == "Hyderabad, India: Tomorrow: cloudy, 18 to 28 °C." and batch.gist("**Done.**") == "Done"
    assert batch.gist("**bold " + "x " * 200).count("**") == 2


def model(core, slow=0.0):
    asked = []

    async def call(job, messages, **kw):
        q = next(m["content"] for m in reversed(messages) if m["role"] == "user" and not m["content"].startswith("(Note"))
        asked.append(q)
        await asyncio.sleep(slow)
        t = f"Here is the answer to {q}."
        if kw.get("on_text"):
            await kw["on_text"](t)
        return Reply(text=t, model="m", provider="p")
    core.router.call = call
    return asked


async def settled(core, chat):
    for _ in range(400):
        await asyncio.sleep(.02)
        if not core.turns and not core.batches:
            return core.messages(chat)
    raise AssertionError(core.turns)


async def test_side_by_side(core):
    asked = model(core, .1)
    chat = core.send(None, "do these:\n1. write a poem on rain\n2. explain gravity to a child\n3. write a birthday wish")
    await asyncio.wait_for(core.turns[chat], 5)
    m = core.messages(chat)[-1]
    rows = m["meta"]["batch"]
    assert [r["text"] for r in rows] == ["write a poem on rain", "explain gravity to a child", "write a birthday wish"] and len({r["chat"] for r in rows} | {chat}) == 4
    assert {r["state"] for r in core.batch_rows(rows)} == {"working"}
    end = (await settled(core, chat))[-1]
    assert end["content"].startswith("**All 3 are done.**") and "answer to write a poem on rain" in end["content"] and len(asked) == 3
    assert {r["state"] for r in core.batch_rows(rows)} == {"done"} and core.messages(rows[0]["chat"])[0]["content"] == "write a poem on rain"


async def test_the_chat_goes_on_meanwhile(core):
    model(core, .15)
    chat = core.send(None, "do these:\n1. write a poem on rain\n2. write a birthday wish")
    await asyncio.wait_for(core.turns[chat], 5)
    core.send(chat, "explain gravity")
    said = [m["content"] for m in await settled(core, chat) if m["role"] == "assistant"]
    assert "explain gravity" in said[1] and said[2].startswith("**All 2 are done.**")


async def test_one_that_fails_and_one_that_is_deleted(core):
    model(core, .3)
    chat = core.send(None, "do these:\n1. write a poem on rain\n2. write a birthday wish\n3. explain gravity to a child")
    await asyncio.wait_for(core.turns[chat], 5)
    rows = core.messages(chat)[-1]["meta"]["batch"]
    await core.stop(rows[0]["chat"])
    await core.stop(rows[1]["chat"])
    core.db.run("DELETE FROM chats WHERE id=?", rows[1]["chat"])
    end = (await settled(core, chat))[-1]["content"]
    assert end.startswith("**1 of 2 are done.**") and "birthday" not in end and "*(not finished)*" in end
    assert [r["state"] for r in core.batch_rows(rows)] == ["failed", "gone", "done"]


async def test_one_after_the_other_in_this_chat(core):
    asked = model(core)
    chat = core.send(None, "do these:\n1. write a poem on rain\n2. then translate it to telugu")
    msgs = await settled(core, chat)
    assert list(dict.fromkeys(asked)) == ["write a poem on rain", "then translate it to telugu"] and len(core.db.all("SELECT 1 FROM chats")) == 1  # the stand-in writes no Telugu, so it is asked twice
    assert [m["meta"].get("to") for m in msgs if m["role"] == "assistant"][1:] == ["write a poem on rain", "then translate it to telugu"]


async def test_a_list_in_a_file_question_or_chat_mode_stays_whole(core):
    asked = model(core)
    chat = core.send(None, "do these:\n1. write a poem on rain\n2. write a birthday wish", "chat")
    await settled(core, chat)
    assert len(asked) == 1 and len(core.db.all("SELECT 1 FROM chats")) == 1


async def test_a_file_among_them_can_be_downloaded_from_the_summary(core):
    model(core)
    chat = core.send(None, "do these:\n1. make a ppt about rain\n2. write a birthday wish")
    end = (await settled(core, chat))[-1]["content"]
    made = next(m for m in core.db.all("SELECT id, meta FROM messages WHERE role='assistant'") if '"pptx"' in m["meta"])
    assert f".pptx](/api/files/{made['id']}/pptx) is ready" in end
