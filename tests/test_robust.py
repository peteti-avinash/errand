"""Odd input, lost connections, updates and crashes: nothing may break the app or lose what the user wrote."""
import asyncio
import inspect
import json
import os
import re
import subprocess
import sys
import time

import pytest

from errand import core as core_module
from errand.app import create_app
from errand.core import Core
from errand.models.base import ModelError, Reply
from tests.test_app import app, sign_in  # noqa: F401

say = lambda t: Reply(text=t, model="fake", provider="local")
ODD = [None, [], {}, "", "x" * 30000, "../../etc/passwd", "'; DROP TABLE chats;--", "\x00\ud83d", -1, 0, 2**70, 1.5, True, {"a": {"b": []}}, [None, 1, {}], "नमस्ते 😀 \u202e"]
SETTINGS = ["jobs", "backup", "limits", "spending", "local_model", "theme", "search_url", "show_browser"]


def routes(a):
    return [(m, r.path) for r in a.routes if hasattr(r, "methods") for m in r.methods if m != "HEAD"]


def fields(a, path):
    """The names an address reads from what it is sent."""
    src = "".join(inspect.getsource(r.endpoint) for r in a.routes if getattr(r, "path", "") == path and hasattr(r, "endpoint"))
    return SETTINGS if path == "/api/settings" else sorted(set(re.findall(r'\bb(?:\.get\(|\[)"(\w+)"', src)))


def test_every_address_needs_the_login(app):
    make, core = app
    todo = [(m, p) for m, p in routes(create_app(core)) if p != "/login"]
    assert len(todo) > 40
    c = sign_in(app)
    for m, p in todo:
        p = re.sub(r"\{\w+\}", "1", p)
        assert make(Origin="http://127.0.0.1:8787").request(m, p).status_code == 403, p
        assert c.request(m, p, headers={"Origin": "http://evil.test"}).status_code == 403, p


def test_odd_requests_get_an_answer_and_not_a_crash(app, monkeypatch):
    from starlette.testclient import TestClient
    make, core = app
    sign_in(app)
    monkeypatch.setattr(core, "find_chrome", lambda: None)
    monkeypatch.setattr(core.browser, "start", lambda **k: (_ for _ in ()).throw(core_module.BrowserError("no browser here")))

    async def call(*a, **k):
        raise ModelError("network", "no model here")
    monkeypatch.setattr(core.router, "call", call)

    async def none(*a, **k):
        return []
    monkeypatch.setattr(core.router, "free_gpu", none)
    monkeypatch.setattr(core.router, "models", none)
    monkeypatch.setattr(core.router, "test", call)
    broken, saved = [], sign_in(app).cookies
    a = create_app(core)
    with TestClient(a, base_url="http://127.0.0.1:8787", headers={"Origin": "http://127.0.0.1:8787"}, cookies=dict(saved), raise_server_exceptions=False) as c:
        for m, p in routes(a):
            if p in ("/login", "/api/code"):
                continue
            for part in ("1", "0", "-5", str(2**70), "abc", "..%2f..%2fx", "%00"):
                if "{" not in p and part != "1":
                    continue
                r = c.request(m, re.sub(r"\{\w+\}", part, p), **({"json": {}} if m in ("POST", "PUT") else {}))
                broken += [(m, p, part, r.status_code)] if r.status_code >= 500 else []
            if m in ("POST", "PUT"):
                for body in (b"", b"{", b"[]", b"null", b'"x"', b"\xff\xfe"):
                    r = c.request(m, p.replace("{", "").replace("}", ""), content=body, headers={"Content-Type": "application/json"})
                    broken += [(m, p, body, r.status_code)] if r.status_code >= 500 else []
                for f in fields(a, p):
                    for v in ODD:
                        r = c.request(m, re.sub(r"\{\w+\}", "1", p), content=json.dumps({f: v}).encode(), headers={"Content-Type": "application/json"})
                        broken += [(m, p, f, repr(v)[:30], r.status_code)] if r.status_code >= 500 else []
        assert c.get("/api/state").status_code == 200
    assert not broken, f"{len(broken)}: " + "\n".join(sorted({f"{b[0]} {b[1]} {b[2] if len(b) == 5 else ''}" for b in broken}))


# ---- messages and tasks
async def test_a_message_sent_during_an_answer_is_answered_next(core):
    asked, go = [], asyncio.Event()

    async def call(job, messages, **k):
        asked.append(messages[-1]["content"])
        await go.wait()
        await k["on_text"](f"Answer {len(asked)}")
        return say(f"Answer {len(asked)}")
    core.router.call = call
    chat = core.send(None, "Tell me a joke", "chat")
    await asyncio.sleep(0.05)
    core.send(chat, "And a riddle", "chat")
    core.send(chat, "And a poem", "chat")
    go.set()
    while core.turns:
        await asyncio.gather(*core.turns.values())
    assert asked == ["Tell me a joke", "And a riddle", "And a poem"]
    assert [m["content"] for m in core.messages(chat) if m["role"] == "assistant"] == ["Answer 1", "Answer 2", "Answer 3"] and not core.queued


async def test_stop_also_drops_what_was_waiting(core):
    async def call(job, messages, **k):
        await asyncio.sleep(30)
    core.router.call = call
    chat = core.send(None, "Tell me a joke", "chat")
    await asyncio.sleep(0.05)
    core.send(chat, "And a riddle", "chat")
    await core.stop(chat)
    await asyncio.sleep(0.05)
    assert not core.turns and not core.queued


async def test_a_detail_added_at_the_last_moment_is_not_lost(core, script):
    s = script("http://news.test/", [{"do": "done", "text": "Metro opens."}], [{"do": "done", "text": "Metro opens, and the budget passed."}])
    other = core.router.structured

    async def think(job, messages, schema, **k):
        r = await other(job, messages, schema, **k)
        if len(s.prompts) == 1 and "actions" in schema["properties"] and not core.run.unread:
            core.send(core.run.chat_id, "and the budget too")  # written while the model was writing its answer
        return r
    core.router.structured = think
    chat = core.send(None, "look at news.test", "browse")
    while core.turns:
        await asyncio.wait_for(asyncio.gather(*core.turns.values()), 40)
    assert core.messages(chat)[-1]["content"].endswith("the budget passed.") and "and the budget too" in s.prompts[1]


async def test_a_stopped_task_shows_what_it_did(core, script):
    script("http://news.test/", [{"do": "scroll"}], [{"do": "ask", "text": "Which one?"}])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "look at news.test", "browse")
    while (await asyncio.wait_for(q.get(), 20)).get("status") != "question":
        pass
    await core.stop(chat)
    m = core.messages(chat)[-1]
    assert m["content"] == "*Stopped.*" and m["meta"]["status"] == "stopped" and m["meta"]["sites"] == ["news.test"] and m["meta"]["run"] and not core.turns


def test_only_facts_about_the_user_are_remembered():
    from errand.agent.tools import plain_fact, says_it_remembered as r
    assert r("Got it, I've remembered that.", "By the way, my shoe size is 9") and plain_fact("by the way, my shoe size is 9") == "My shoe size is 9"
    assert r("Noted! You are vegetarian.", "I'm vegetarian")
    for said, asked in (("Dear Sir, I have noted that the tap is broken. I will keep you posted.", "Write a polite message to my landlord about a broken tap"), ("I saved you some time: here is a plan.", "Make my study plan"),
                        ("A saved file can be opened again.", "my file won't open"), ("I'll keep it short: Paris.", "I want the capital of France")):
        assert not r(said, asked), asked


async def test_undo_never_takes_an_older_memory(core):
    core.remember("I am vegetarian")
    q = asyncio.Queue()
    core.clients.add(q)
    core._keep_fact(1, "I am vegetarian")
    assert q.empty()
    core._keep_fact(1, "I live near the sea")
    assert (await q.get())["type"] == "remembered"


def test_only_the_app_cleans_up_after_a_crash(tmp_path):
    from errand.db import DB
    d = DB(tmp_path / "e.db")
    for st in ("running", "question", "yours", "waiting"):
        d.run("INSERT INTO runs(task,status,started) VALUES('x',?,1)", st)
    d.close()
    d = DB(tmp_path / "e.db")  # such as "errand key" while the app is running
    assert {r["status"] for r in d.all("SELECT status FROM runs")} == {"running", "question", "yours", "waiting"}
    d.tidy()
    assert {r["status"] for r in d.all("SELECT status FROM runs")} == {"interrupted"}
    d.close()


# ---- loops
async def test_a_loop_that_only_fails_is_paused(core):
    async def call(*a, **k):
        raise ModelError("network", "The model is not running.")
    core.router.call = call
    chat = core.send(None, "tell me a joke every 1 min", "chat")
    await asyncio.gather(*core.turns.values())
    for _ in range(5):
        core.db.run("UPDATE loops SET next=0")
        core.tick()
        await asyncio.gather(*core.turns.values())
    m = core.messages(chat)
    assert "three times in a row" in m[-1]["content"] and sum(x["content"] == "The model is not running." for x in m) == 3 and not core.db.one("SELECT active FROM loops")["active"]


async def test_a_reminder_does_not_wait_for_a_long_task(core, script):
    script("http://news.test/", [{"do": "ask", "text": "Which one?"}])
    core.db.run("INSERT INTO chats(id,title,created,updated) VALUES(99,'r',1,1)")
    for task in ("tell me a joke", "remind me to drink water"):
        core.db.run("INSERT INTO loops(chat_id,task,mode,every,next,created) VALUES(99,?,'auto',60,0,1)", task)
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "look at news.test", "browse")
    while (await asyncio.wait_for(q.get(), 20)).get("status") != "question":
        pass
    assert core.tick() and not core.tick()
    await core.turns[99]
    assert core.messages(99)[-1]["content"] == "**Reminder:** drink water"
    await core.stop(chat)


# ---- the program itself
def ask(port, home, path="state", method="GET"):
    import httpx
    return httpx.request(method, f"http://127.0.0.1:{port}/api/{path}", headers={"Authorization": "Bearer " + (home / "token").read_text()}, timeout=5)


def up(port, home, gone=None):
    for _ in range(120):
        try:
            if ask(port, home).status_code == 200 and (gone is None or ask(port, home).json()["old"] != gone):
                return True
        except Exception:
            pass
        time.sleep(0.1)


@pytest.mark.skipif(os.name != "posix", reason="uses signals")
def test_starting_twice_updating_and_a_taken_port(tmp_path):
    import shutil
    import signal
    import socket
    from pathlib import Path
    src = tmp_path / "app"
    shutil.copytree(Path(core_module.__file__).parent, src / "errand", ignore=shutil.ignore_patterns("__pycache__"))
    home = tmp_path / "home"
    env = {**os.environ, "ERRAND_HOME": str(home), "ERRAND_KEYRING": "file", "PYTHONPATH": str(src), "OLLAMA_URL": "http://127.0.0.1:9"}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    run = lambda *a: subprocess.run([sys.executable, "-c", "from errand.cli import main; main()", "--no-open", *a], cwd=src, env=env, capture_output=True, text=True, timeout=40)
    with socket.socket() as s:
        s.bind(("127.0.0.1", port))
        s.listen()
        r = run("--port", str(port))
        assert r.returncode == 1 and "Another program already uses port" in r.stdout
    p = subprocess.Popen([sys.executable, "-c", "from errand.cli import main; main()", "--no-open", "--port", str(port)], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert up(port, home) and not ask(port, home).json()["old"]
        assert f":{port}/login?code=" in run().stdout  # another terminal, and without the port: it finds the one that runs
        ask(port, home, "memories", "POST")
        with open(src / "errand/loops.py", "a") as f:
            f.write("\n# a new version\n")
        assert ask(port, home).json()["old"]
        r = run()
        assert "starts again with the new version" in r.stdout and "login?code=" in r.stdout
        assert up(port, home, gone=True) and p.poll() is None  # the same process, so it stays in the user's terminal
        p.send_signal(signal.SIGINT)
        assert p.wait(15) == 0
    finally:
        p.kill()


def test_what_a_stopped_run_left_behind_goes(tmp_path):
    """Practice runs that were stopped the hard way left gigabytes in /tmp, which is memory on this computer, until nothing could be written any more."""
    from errand import paths
    for name, age in (("scores-old", 30), ("scores-new", 1), ("other", 99)):
        (tmp_path / name / "chrome").mkdir(parents=True)
        os.utime(tmp_path / name, (time.time() - age * 3600,) * 2)
    paths.sweep(tmp_path, "scores-")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["other", "scores-new"]
