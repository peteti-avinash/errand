"""Reading an answer aloud, with a voice of this computer."""
import asyncio
import io
import wave

import httpx
import pytest

from errand import aloud
from errand.app import create_app, token


@pytest.mark.parametrize("text", ["read it aloud", "read this out loud", "read this to me", "please read the answer aloud", "say it aloud", "speak it", "read out loud", "read it for me", "can you read the story to me"])
def test_asked(text):
    assert aloud.read(text) == "aloud"


@pytest.mark.parametrize("text", ["read this", "read the news", "read https://example.com aloud and summarise", "play it", "i read it", "read my mail", "speak english", "what does aloud mean", "stop", "stop the loop", "read 2 books"])
def test_not_asked(text):
    assert not aloud.read(text)


def test_stop():
    assert all(aloud.read(t) == "stop" for t in ("stop reading", "be quiet", "stop talking please", "stop reading aloud"))


def test_what_is_said():
    said = aloud.plain("## Plan\n\n- **Day 1**: see [Hampi](https://hampi.in/x?y=1) 🙂\n\n| Item | Price |\n|---|---|\n| Rice | ₹60 |\n\n```py\nprint(1)\n```\nMore at https://www.example.com/a/b?c=d. 9–10 am")
    assert said == "Plan.\nDay 1: see Hampi.\nItem, Price.\nRice, 60 rupees.\nHere stands a piece of code.\nMore at example.com 9 to 10 am." and not aloud.plain("---\n\n***")


def test_pieces():
    text = " ".join(f"This is sentence number {i} of a long answer." for i in range(100))
    p = aloud.parts(text)
    assert len(p[0]) <= 260 and all(len(x) <= aloud.PART + 60 for x in p) and " ".join(p) == text and aloud.parts("") == []
    assert all(len(x) <= aloud.PART for x in aloud.parts("a" * 5000)) and "".join(aloud.parts("a" * 5000)).startswith("a" * 4000)


def test_language():
    assert aloud.language("నమస్కారం, ఎలా ఉన్నారు") == "te" and aloud.language("आप कैसे हैं") == "hi" and aloud.language("Hello, how are you") == "en" and aloud.language("In Telugu, hello is నమస్కారం and that is said everywhere") == "en" and aloud.language("") == "en"


async def test_the_sound(core):
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('t',1,1)")
    m = core.add_message(chat, "assistant", "Hello Ravi. This is a test.")
    mid = m if isinstance(m, int) else m["id"]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        r = (await h.get(f"/api/speak/{mid}")).json()
        assert r["parts"] == ["Hello Ravi. This is a test."] and r["lang"] == "en"
        assert (await h.get(f"/api/speak/{mid}/5")).status_code == 400 and (await h.get("/api/speak/999")).status_code == 400
        if not r["voice"]:
            pytest.skip("no voice program here")
        r = await h.get(f"/api/speak/{mid}/0")
        w = wave.open(io.BytesIO(r.content))
        assert r.headers["content-type"] == "audio/wav" and 1 < w.getnframes() / w.getframerate() < 10 and max(w.readframes(w.getnframes())) > 0
        for lang, text in (("te", "నమస్కారం"), ("hi", "नमस्ते")):
            if "espeak" in aloud.voice(lang):
                assert len(await aloud.speak(text, lang)) > 5000


async def test_without_a_voice_program(core, monkeypatch):
    monkeypatch.setattr(aloud.shutil, "which", lambda x: None)
    assert aloud.voice("en") == ""
    with pytest.raises(ValueError):
        await aloud.speak("Hello", "en")


async def test_in_the_chat(core):
    async def say(chat, text):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat, core.messages(chat)[-1]
    chat, m = await say(None, "read it aloud")
    assert "nothing to read" in m["content"] and "aloud" not in m["meta"]
    chat, first = await say(None, "flip a coin")
    _, m = await say(chat, "read it aloud")
    assert m["meta"]["aloud"] == first["id"]
    _, m = await say(chat, "read it aloud")
    assert m["meta"]["aloud"] == first["id"]  # the answer, not "I am reading it aloud"
    _, m = await say(chat, "stop reading")
    assert m["meta"]["aloud"] == 0
