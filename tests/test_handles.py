"""What is said in the chat about Errand itself is really done."""
import asyncio
import io
import zipfile

import httpx
import pytest

from errand import handles
from errand.app import create_app, token
from errand.browser.sites import site_of


@pytest.mark.parametrize("text,do,v", [("dark mode", "theme", "dark"), ("switch to dark mode please", "theme", "dark"), ("turn off dark mode", "theme", "light"), ("go back to light mode", "theme", "light"), ("use my computer's look", "theme", "auto"), ("use google as my search engine", "search", "Google"), ("change search engine to bing", "search", "Bing"),
                                       ("always search with duckduckgo", "search", "DuckDuckGo"), ("stop the notifications", "quiet", False), ("turn off desktop notifications", "quiet", True), ("stop sending me notifications", "quiet", False), ("turn on desktop messages", "loud", True), ("rename this chat to Trip to Goa", "rename", "Trip to Goa"), ('call this chat "Physics notes"', "rename", "Physics notes"),
                                       ("export this chat", "file", "docx"), ("save this conversation as a word file", "file", "docx"), ("save this chat as text", "file", "md"), ("pin this chat", "pin", ""), ("unpin this chat", "unpin", ""), ("delete this chat", "delete", ""), ("clear chat history", "deleteall", ""), ("yes, delete this chat", "sure", "")])
def test_understood(text, do, v):
    q = handles.read(text)
    assert (q["do"], q["v"]) == (do, v)


@pytest.mark.parametrize("text", ["make a dark mode for my website", "is dark mode better for eyes", "search google for shoes", "use google maps", "turn off notifications on youtube", "how to delete a chat in whatsapp", "save this", "call mom", "delete the milk from my list", "light bulb", "open bing", "google", "stop", "rename the file", "day", "chat"])
def test_something_else(text):
    assert handles.read(text) is None


async def _say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, (core.messages(chat) or [None])[-1]


async def test_it_is_done(core, monkeypatch):
    async def call(*a, **k):
        raise AssertionError("no model is needed for this")
    monkeypatch.setattr(core.router, "call", call)
    core.db.set("desktop_messages", True)
    core.walled[site_of("https://www.google.com/search?q=%s")] = 9e12
    chat, _ = await _say(core, None, "dark mode")
    assert core.db.get("theme") == "dark"
    await _say(core, chat, "use google as my search engine")
    assert "google.com" in core.db.get("search_url") and not [k for k in core.walled if "google" in k]
    await _say(core, chat, "stop the notifications")
    assert core.db.get("desktop_messages") is False
    await _say(core, chat, "rename this chat to Trip to Goa")
    await _say(core, chat, "pin this chat")
    assert core.db.one("SELECT title, pinned FROM chats WHERE id=?", chat) == {"title": "Trip to Goa", "pinned": 1}


async def test_right_after_a_website_its_own_settings_are_meant(core, monkeypatch):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
    before = [{"meta": {"run": 1}, "role": "assistant", "content": "YouTube is open."}]
    assert not core._handle(chat, handles.read("dark mode"), before) and not core._handle(chat, handles.read("turn off notifications"), before) and core._handle(chat, handles.read("turn off desktop notifications"), before)


async def test_the_whole_chat_as_a_file(core):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        chat, m = await _say(core, None, "save this chat")
        assert "nothing in this chat" in m["content"]
        await _say(core, chat, "add milk to my shopping list")
        _, m = await _say(core, chat, "rename this chat to A/B: test")
        for kind in ("word", "text"):
            _, m = await _say(core, chat, f"save this chat as {kind}")
            r = await h.get(f"/api/files/{m['id']}/{m['meta']['file']['kind']}")
            text = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode() if kind == "word" else r.text
            assert r.status_code == 200 and "add milk to my shopping list" in text and "Here is this chat" not in text and "/" not in m["meta"]["file"]["name"]


async def test_deleting_asks_first(core):
    events, real = [], core.emit
    core.emit = lambda type_, **d: (events.append(type_), real(type_, **d))[1]
    chat, _ = await _say(core, None, "add milk to my shopping list")
    other, _ = await _say(core, None, "flip a coin")
    await _say(core, chat, "yes, delete this chat")  # nobody asked
    assert core.messages(chat)
    _, m = await _say(core, chat, "delete this chat")
    assert "can't be brought back" in m["content"] and m["meta"]["tries"] == ["Yes, delete this chat"] and core.db.one("SELECT 1 FROM chats WHERE id=?", chat)
    core.send(chat, "yes, delete this chat")
    await asyncio.wait_for(core.turns[chat], 20)
    await asyncio.wait_for(core.burying, 5)
    assert not core.db.one("SELECT 1 FROM chats WHERE id=?", chat) and not core.db.all("SELECT 1 FROM messages WHERE chat_id=?", chat) and "deleted" in events
    assert core.messages(other) and core.db.one("SELECT 1 FROM items WHERE lower(text)='milk'")
    _, m = await _say(core, other, "delete all my chats")
    assert "one at a time" in m["content"] and core.messages(other)
