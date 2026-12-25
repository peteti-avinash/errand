"""Hundreds of random chats, played in seconds: messages at any moment, stops, slow answers, errors. Whatever happens, every message is answered or named as not started,
and the chat is never stuck. The model and the websites are stand-ins, the handling of messages is the real one."""
import asyncio
import random
import re
import time

import pytest

import errand.core as coremod
from errand.browser.session import BrowserError
from errand.core import Core
from errand.models.base import ModelError, Reply

TOPIC = re.compile(r"\b(?:cats|dogs|birds|goats|sheep|horses|tigers|lions|bears|foxes|snakes|whales)[a-z]{4}\b")
KINDS = "cats dogs birds goats sheep horses tigers lions bears foxes snakes whales".split()


class Task:
    """Stands in for a browser task: some steps, which hear what the user says, and then an answer, an error or a crash."""
    dice: random.Random
    seen: list
    told: list

    def __init__(self, core, chat_id, task, said, **k):
        self.core, self.chat_id, self.task, self.words, self.answer = core, chat_id, task, k.get("words") or task, None
        self.links, self.heard, self.unread, self.used, self.decisions, self.stops, self.began, self.status = [], [], [], [], [], [], time.time(), "running"
        self.usage = {"input": 1, "output": 1, "model_s": 0, "calls": 1}
        self.id = core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,?,?,?)", chat_id, task, "running", time.time())

    def hear(self, text):
        if self.status != "running":
            return False
        self.heard.append(text)
        self.unread.append(text)
        self.told.append((text, self))
        return True

    async def left_out(self, answer):
        await asyncio.sleep(self.dice.choice([0, 0.002]))
        return [t for t in self.heard if t not in self.unread and self.dice.random() < 0.3]

    async def go(self):
        try:
            self.seen.append(self.words)
            for _ in range(self.dice.randint(0, 5)):
                await asyncio.sleep(self.dice.choice([0, 0.001, 0.003]))
                self.seen += self.unread
                self.unread.clear()
            match self.dice.randint(0, 9):
                case 0:
                    raise BrowserError("The browser window was closed.")
                case 1:
                    raise ModelError("limit", "The limit is reached.")
                case 2:
                    self.status = "failed"
                    return "failed", "It did not work."
            self.status = "done"
            return "done", "Done."
        finally:
            self.status = self.status if self.status != "running" else "stopped"


@pytest.fixture
async def storm(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    monkeypatch.setattr(coremod, "Run", Task)
    c = Core(tmp_path, test_map={"none.test": "127.0.0.1:9"})

    async def nothing(*a, **k):
        await asyncio.sleep(0)
    for name in ("use", "fresh", "rejoin"):
        monkeypatch.setattr(c.browser, name, nothing)
    monkeypatch.setattr(c, "open_browser", nothing)
    yield c
    await c.close()


@pytest.mark.parametrize("start", range(0, 600, 150))
async def test_nothing_is_ever_lost_or_stuck(storm, start):
    core = storm
    for seed in range(start, start + 150):
        dice = Task.dice = random.Random(seed)
        seen, told = [], []
        Task.seen, Task.told = seen, told

        async def call(job, messages, *, on_text=None, **k):
            seen.append(next(m["content"] for m in reversed(messages) if m["role"] == "user" and not m["content"].startswith("(Note from the app")))
            for _ in range(dice.randint(0, 4)):
                await asyncio.sleep(dice.choice([0, 0.001, 0.004]))
                await on_text("word ")
            if dice.random() < 0.15:
                raise ModelError("network", "No connection.")
            if dice.random() < 0.05:
                raise RuntimeError("a fault in the program")
            await on_text("Answer.")
            return Reply(text="Answer.", model="m", provider="local")
        core.router.call = call
        q, chats, sent, story = asyncio.Queue(), [None, None], [], []
        core.clients = {q}
        for n in range(dice.randint(3, 12)):
            i, what = dice.randint(0, 1) if dice.random() < 0.3 else 0, dice.random()
            word = dice.choice(KINDS) + "".join(dice.choices("abcdefghijklmnopqrstuvwxyz", k=4))
            if what < 0.12 and chats[i]:
                story.append("press stop")
                await core.stop(chats[i])
            else:
                text = ("stop" if what < 0.17 else f"stop it and search for {word}" if what < 0.25 else f"only {word} please" if what < 0.4 else f"search for {word}" if what < 0.6 else f"explain {word} to me")
                story.append(f"{i}: {text}")
                chats[i] = core.send(chats[i], text, "browse" if "search" in text else "auto")
                sent.append((chats[i], text))
            if dice.random() < 0.6:
                await asyncio.sleep(dice.choice([0, 0, 0.001, 0.003, 0.01]))
        tale = f"seed {seed}: " + " | ".join(story)
        try:
            async with asyncio.timeout(5):
                while core.turns:
                    await asyncio.sleep(0.002)
        except TimeoutError:
            pytest.fail(f"stuck. {tale}")
        assert not core.queued and not core.dropped and not core.at and core.run is None and not core.browser_lock.locked(), tale
        busy = {}
        while not q.empty():
            if (e := q.get_nowait())["type"] in ("busy", "queued"):
                busy[e["chat"], e["type"]] = e.get("on") or e.get("items")
        assert not any(busy.values()), f"the screen still shows {busy}. {tale}"
        for chat, text in sent:
            if m := TOPIC.search(text):
                talk = core.messages(chat)
                mid = next(x["id"] for x in talk if x["role"] == "user" and x["content"] == text)
                own = [x for x in talk if x["role"] == "assistant" and x["meta"].get("re") == mid]
                named = any(x["content"].startswith("I did not start") and m[0] in x["content"] for x in talk)
                task = next((t for w, t in told if w == text), None)  # a detail for a task: the task read it, or it was stopped before it could
                assert own or named or (task and (text in seen or task.status == "stopped")), f"“{text}” got lost. {tale} \n{[(x["role"], x["content"], x["meta"]) for x in talk]}\n{[(w, t.status, t.heard, t.unread, t.task) for w, t in told]}"
                assert len(own) < 3 and not (own and named), f"“{text}” got {len(own)} answers. {tale}"
                assert not own or own[-1]["meta"].get("stopped") or any(m[0] in s for s in seen), f"“{text}” was answered without being read. {tale}"
        for chat in {c for c in chats if c}:
            assert core.messages(chat)[-1]["role"] == "assistant", f"no answer at the end. {tale}"
