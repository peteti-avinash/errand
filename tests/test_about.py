"""What Errand says about itself, and whether it is true."""
import asyncio
import json

import pytest

from errand import about
from errand.models.base import Reply


@pytest.mark.parametrize("text,what", [("what model are you", "model"), ("which ai model do you use", "model"), ("are you chatgpt", "model"), ("are you made by google", "model"), ("what llm is this", "model"), ("what model is this", "model"), ("are you sending my data anywhere", "data"), ("do you store my chats", "data"), ("where does my data go", "data"),
                                       ("is my data safe", "data"), ("who can see my messages", "data"), ("can nvidia read my chats", "data"), ("do you work offline", "data"), ("who are you", "who"), ("who made you", "who"), ("what's your name", "who"), ("are you human", "who"), ("tell me about yourself", "who")])
def test_questions_about_itself(text, what):
    assert about.read(text) == what


@pytest.mark.parametrize("text", ["what model is this car", "what is the best ai model", "which model of iphone should i buy", "is it safe", "who is the president", "are you sure", "what is claude", "what are you doing", "are you free tomorrow", "is chatgpt safe", "compare chatgpt and claude", "send my data to ravi", "who made the taj mahal", "what is data", "save my notes"])
def test_other_questions(text):
    assert not about.read(text)


def test_in_the_middle_of_a_chat_about_cars():
    assert not about.read("what model is this", first=False) and about.read("what model are you", first=False) == "model"


def test_it_says_what_is_set(core):
    core.router.label = {"nvidia": "NVIDIA", "groq": "Groq", "local": "This computer"}.get
    core.router.is_local = lambda p: p == "local"
    say = lambda w, last=None: about.answer(w, core.router, core.db, last)
    core.db.set("local_model", "qwen3.5:9b")
    core.db.set("cloud_fallback", False)
    core.db.set("backup", [{"provider": "groq", "model": "big"}])
    core.db.set("jobs", {})
    assert "**qwen3.5:9b** on this computer" in say("model") and "step in" not in say("model") and "Your chats stay here" in say("data") and "Groq" not in say("data") and "Without internet" in say("data")
    core.db.set("cloud_fallback", True)
    assert "**big** from Groq, over the internet can step in" in say("model") and "stay here" not in say("data") and "the same goes to Groq, because you allowed that" in say("data")
    core.db.set("jobs", {"chat": {"provider": "nvidia", "model": "huge"}})
    core.db.set("cloud_fallback", False)
    assert "answered by **huge** from NVIDIA" in say("who") and "To NVIDIA: what you write in a chat" in say("data") and "Groq, because you chose it as a backup" in say("data") and "came from **small**" in say("model", {"model": "small"})
    core.db.set("jobs", {"browse": {"provider": "nvidia", "model": "huge"}})
    core.db.set("backup", [])
    assert "Your chats stay here" in say("data") and "To NVIDIA: what you ask for in the browser" in say("data") and "in the browser are done by **huge** from NVIDIA" in say("model")
    assert "your goals, your records of spending" in say("data")
    core.db.set("keep_private_local", False)
    assert "What I keep from every AI company" not in say("data") and "may go along" in say("data")


async def test_records_never_reach_a_cloud_model(core, monkeypatch, tmp_path):
    """Everything that is sent, in the chat and in a browser task, is looked through."""
    from pathlib import Path
    (tmp_path / "Zorawar divorce papers.txt").write_text("x")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    sent, tasks = [], []

    class Cloud:
        local = False

        async def chat(self, model, messages, **k):
            sent.append(json.dumps(messages))
            if k.get("on_text"):
                await k["on_text"]("Fine.")
            return Reply(text="Fine.", model=model, provider="nvidia")
    real = core.router._prepare
    monkeypatch.setattr(core.router, "is_local", lambda p: False)

    async def call(job, messages, **k):
        return await Cloud().chat("m", real(messages, False), **k)

    async def structured(job, messages, schema, **k):
        sent.append(json.dumps(real(messages, False)))
        return {"request": "", "kind": "chat", "ask": "", "thing": ""}, Reply(text="{}", model="m", provider="nvidia")

    async def browse(chat, task, said, **k):
        tasks.append(f"{task} {said}")
        core.add_message(chat, "assistant", "Done.", run=1, status="done")
        return "done"
    monkeypatch.setattr(core.router, "call", call)
    monkeypatch.setattr(core.router, "structured", structured)
    monkeypatch.setattr(core, "_browse", browse)
    chat = None
    for t in ("spent 731 on psoriasis cream", "my sugar was 263", "i owe zorawar 917", "find my zorawar divorce on this computer", "generate a password", "write a poem about rain", "and make it shorter", "search the web for rain boots", "what about its price", "open youtube and play rain sounds"):
        chat = core.send(chat, t)
        await asyncio.wait_for(core.turns[chat], 20)
    msgs = core.messages(chat)
    password = next(m["content"] for a, m in zip(msgs, msgs[1:]) if a["content"] == "generate a password")
    secret = max(password.replace("*", "").replace("`", "").split(), key=len)
    everything = " ".join(sent + tasks).lower()
    assert sent and "poem about rain" in everything
    for word in ("731", "psoriasis", "263", "zorawar", "917", "divorce", secret.lower()):
        assert word not in everything, word


def test_what_a_browser_task_is_told():
    from errand.core import kept_back, spoken
    m = lambda i, role, content, **meta: {"id": i, "role": role, "content": content, "meta": meta}
    chat = [m(1, "user", "open youtube"), m(2, "assistant", "Open."), m(3, "user", "my sugar was 263"), m(4, "assistant", "Noted.", private=True), m(5, "user", "play music")]
    assert kept_back(chat) == {3, 4}
    assert spoken([{"role": "user", "content": "a"}, {"role": "user", "content": "b", "private": True}, {"role": "assistant", "content": "c"}]) == "a"


def test_help_in_parts():
    from errand.agent.tools import ABOUT_ME, HELP_TRY, MORE_ABOUT, helps_with
    assert len(ABOUT_ME) < 1500 and [helps_with(t) for t in HELP_TRY] == ["websites", "files", "money", "learning", "computer"]
    assert helps_with("what can panels do") == helps_with("how do panels work?") == helps_with("what can you do with panels") == "panels" and not helps_with("what are solar panels")
    for text, part in (("what can you do with my files", "files"), ("what else can you do on the web", "websites"), ("how can you help me with exams", "learning"), ("what can you do about reminders", "reminders"), ("what can you do for my health", "health"), ("what can i do with powerpoint and word", "files")):
        assert helps_with(text) == part and MORE_ABOUT[part].startswith("**")
    for text in ("what can you do", "what can i do with old jeans", "help me with my essay", "tell me more about money", "what can i do in goa", "more about files", "what do you do for a living"):
        assert not helps_with(text), text
