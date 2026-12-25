import asyncio
import os
import re

import pytest
import pytest_asyncio

from errand import paths
from errand.browser import sites as policy
from errand.core import Core
from errand.models import gpu
from errand.models.base import Reply
from tests import sites

policy.SEARCH.add("search.test")
STUBS = os.path.join(os.path.dirname(__file__), "stubs")
os.environ["PATH"] = STUBS + os.pathsep + os.environ["PATH"]  # a notify-send that only writes to a file: a test run once filled the user's desktop with messages
os.environ.setdefault("ERRAND_TOLD", os.devnull)
os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", str(paths.work()))  # the disk: /tmp is often kept in memory, and one run writes half a gigabyte of Chrome profiles


@pytest.fixture(autouse=True)
def chip(tmp_path_factory, monkeypatch):
    """A made-up NVIDIA card that sleeps: tests must not wake the real one, it would cost power and show messages."""
    d = tmp_path_factory.mktemp("pci") / "0000:01:00.0"
    (d / "power").mkdir(parents=True)
    (d / "vendor").write_text("0x10de\n")
    (d / "class").write_text("0x030000\n")
    (d / "power" / "runtime_status").write_text("suspended\n")
    monkeypatch.setattr(gpu, "PCI", d.parent)
    monkeypatch.setattr(gpu, "_total", 8151)
    return d


@pytest.fixture(autouse=True)
def no_own_writer(monkeypatch):
    """A test must not let the real models on this computer write. Only one that brings its own list of models gets a writer."""
    from errand.models.router import Router
    real = Router.own_writer

    async def own_writer(self, but=""):
        return await real(self, but) if "models" in vars(self) else ""
    monkeypatch.setattr(Router, "own_writer", own_writer)


@pytest.fixture(scope="session")
def web():
    srv, hosts = sites.serve()
    yield srv, hosts
    srv.shutdown()


@pytest.fixture
def world(web):
    sites.W.reset()
    web[0].extra_results, web[0].pay_label = [], "Place your order"
    return sites.W


@pytest_asyncio.fixture
async def core(tmp_path, web, world, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    c = Core(tmp_path, test_map=web[1])
    c.db.set("search_url", "http://search.test/?q=%s")
    c.db.set("show_browser", False)
    c.db.set("spending", {"enabled": True, "currency": "INR", "per_purchase": 1000, "per_day": 1500})
    yield c
    await c.close()


class Script:
    """Stands in for the model: a list of turns, where items on the page are named by their text."""

    def __init__(self, core, start, turns):
        self.core, self.start, self.turns, self.prompts = core, start, list(turns), []
        self.still_open, self.checked = False, []
        core.router.structured = self.structured
        core.router.call = self.call

    async def call(self, job, messages, **kw):
        return Reply(text="A page with a button.", model="fake", provider="local")

    async def structured(self, job, messages, schema, **kw):
        text = messages[-1]["content"]
        rep = Reply(model="fake", provider="local")
        if "start" in schema["properties"]:
            return {"start": self.start, "steps": ["do it"]}, rep
        if "answer" in schema["properties"]:
            return {"answer": "NOT HERE" if "A list of search results:" in text or 'The page "' in text else "ran out of steps"}, rep
        if "rows" in schema["properties"]:  # copying times or prices for the code to compare
            return {"rows": []}, rep
        if "still_open" in schema["properties"]:  # was something the user said meanwhile left out?
            self.checked.append(text)
            return {"still_open": self.still_open}, rep
        if "fits" in schema["properties"]:  # the second look at its own answer
            return {"fits": True, "wrong": ""}, rep
        if "numbers" in schema["properties"]:
            return {"numbers": []}, rep
        if "sites" in schema["properties"]:
            return {"sites": []}, rep
        self.prompts.append(text)
        if not self.turns:
            return {"note": "end", "actions": [{"do": "done", "text": "finished"}]}, rep
        acts = []
        for a in self.turns.pop(0):
            a = dict(a)
            if isinstance(a.get("id"), str):
                m = re.search(r"\[(\d+)\] [^\n]*?" + re.escape(a["id"]), text)
                assert m, f"{a['id']!r} is not on the page:\n{text}"
                a["id"] = int(m.group(1))
            acts.append(a)
        return {"note": "next", "actions": acts}, rep


@pytest.fixture
def script(core):
    return lambda start, *turns: Script(core, start, turns)


@pytest.fixture
def play(core):
    """Runs a task in the browser. answers: what the user says to each approval, by kind."""
    async def f(text, answers=None, on_event=None, timeout=60):
        q, asked = asyncio.Queue(), []
        core.clients.add(q)

        async def user():
            while True:
                e = await q.get()
                if on_event:
                    await on_event(e)
                if e["type"] == "approval":
                    asked.append(e)
                    core.decide(e["id"], (answers or {}).get(e["kind"], "no"))
        t = asyncio.create_task(user())
        chat = core.send(None, text, "browse")
        await asyncio.wait_for(core.turns[chat], timeout)
        t.cancel()
        core.clients.discard(q)
        return core.messages(chat)[-1], asked
    return f
