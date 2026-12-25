"""The user's own changes to an answer."""
import asyncio
import time

import httpx
import pytest

from errand.app import create_app, token


@pytest.fixture
def m(core):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('x',?,?)", time.time(), time.time())
    return core.add_message(chat, "assistant", "# Plan\n\nFirst text.", model="m")


def test_the_first_version_is_kept(core, m):
    assert core.edit(m["id"], "# Plan\n\nMine.")["meta"]["first"] == "# Plan\n\nFirst text."
    core.edit(m["id"], "# Plan\r\n\r\nMine, again.  ")
    now = core.messages(m["chat_id"])[-1]
    assert now["content"] == "# Plan\n\nMine, again." and now["meta"]["first"] == "# Plan\n\nFirst text." and now["meta"]["model"] == "m"
    core.edit(m["id"], None)
    now = core.messages(m["chat_id"])[-1]
    assert now["content"] == "# Plan\n\nFirst text." and "first" not in now["meta"]
    assert core.edit(m["id"], None)["content"] == "# Plan\n\nFirst text."  # nothing to undo
    core.edit(m["id"], "Other")
    assert "first" not in core.edit(m["id"], "# Plan\n\nFirst text.")["meta"]


async def test_what_can_not_be_changed(core, m):
    mine = core.add_message(m["chat_id"], "user", "hello")
    for mid, text in ((mine["id"], "x"), (99999, "x"), (m["id"], "  \n "), (m["id"], "x" * 100_001)):
        with pytest.raises(ValueError):
            core.edit(mid, text)
    core.turns[m["chat_id"]] = asyncio.create_task(asyncio.sleep(9))
    with pytest.raises(ValueError, match="still writing"):
        core.edit(m["id"], "x")
    core.turns.pop(m["chat_id"]).cancel()
    assert core.messages(m["chat_id"])[0]["content"] == "# Plan\n\nFirst text."


async def test_from_the_screen_and_into_a_file(core, m):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        assert (await h.put(f"/api/messages/{m['id']}", json={"content": "# Plan\n\nMy own words."})).json()["content"] == "# Plan\n\nMy own words."
        assert "My own words." in (await h.get(f"/api/files/{m['id']}/md")).text
        for bad in ({}, {"content": 5}, {"first": "yes"}):
            assert (await h.put(f"/api/messages/{m['id']}", json=bad)).status_code == 400
        assert (await h.put(f"/api/messages/{m['id']}", json={"first": True})).json()["content"] == "# Plan\n\nFirst text."
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787") as h:
        assert (await h.put(f"/api/messages/{m['id']}", json={"content": "x"})).status_code == 403
