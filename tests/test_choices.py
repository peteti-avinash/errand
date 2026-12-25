"""The search engine and the browser that the user chooses in Settings."""
import asyncio
import shutil
import time

import pytest

from errand.agent import loop
from errand.agent.loop import Run
from errand.browser import sites as policy
from errand.browser.session import BrowserError
from errand.browser.sites import ENGINES
from errand.models.base import Reply
from errand.vault import BROWSERS, find_browser


def _run(core, words):
    return Run(core, None, words, words, clean=True, words=words)


def test_the_chosen_engine_comes_first(core):
    core.db.set("search_url", ENGINES["Google"])
    core.walled = {}
    assert _run(core, "best phones").engine() == ENGINES["Google"]
    core.walled = {"google.com": time.time()}
    assert _run(core, "best phones").engine() == ENGINES["DuckDuckGo"]  # it wanted a check a moment ago
    core.db.set("search_url", ENGINES["DuckDuckGo"])
    core.walled = {}
    assert _run(core, "best phones").engine() == ENGINES["DuckDuckGo"] and ENGINES["Google"] not in _run(core, "x").engines()


def test_an_engine_named_in_the_request_is_used(core):
    core.walled = {}
    for words, name in {"find the best phones on google": "Google", "search using bing for hotels in goa": "Bing", "look it up with duck duck go": "DuckDuckGo", "use ddg to find a plumber": "DuckDuckGo", "find a recipe via yahoo": "Yahoo"}.items():
        assert _run(core, words).engine() == ENGINES[name], words
    for words in ("how far is it on google maps", "sign in with google account 2", "ask in google ai what a comet is", "news from google.com", "jobs in google", "salary in google for freshers"):
        assert _run(core, words).engine() == core.db.get("search_url"), words


GOOGLE = "http://www.google.test/search?q=%s"


@pytest.fixture
def google(core, monkeypatch):
    monkeypatch.setitem(ENGINES, "Google", GOOGLE)
    monkeypatch.setattr(policy, "SEARCH", policy.SEARCH | {"www.google.test"})
    monkeypatch.setattr(loop, "SEARCH_URL", "http://search.test/?q=%s")
    core.db.set("search_url", GOOGLE)
    return core


async def test_results_of_google_are_read(google, script, world):
    script("http://news.test/", [{"do": "done", "text": "x"}])
    await google.open_browser()
    google.browser.guard = None
    google.browser.test_map  # the practice copy has Google's outline: a heading inside a link, in boxes without lasting names
    await google.browser.tab.page.goto("http://www.google.test/search?q=metro&passed=1")
    rows = await google.browser.results()
    assert [t for _, t, _ in rows] == ["Metro opens in January", "Metro map and stations", "Metro tickets and prices"] and all("about the metro" in f for _, _, f in rows)


async def _check(core, script, answer: bool, words="open the list of metro stations"):
    script("metro stations", [{"do": "done", "text": "Fourteen stations."}], [{"do": "done", "text": "Fourteen stations."}])
    q, why = asyncio.Queue(), []
    core.clients.add(q)

    async def user():
        while True:
            e = await q.get()
            if e["type"] == "run" and e.get("status") == "yours":
                why.append(e["why"])
                if answer:
                    await core.browser.tab.page.goto("http://www.google.test/search?q=metro&passed=1")
    t = asyncio.create_task(user())
    chat = core.send(None, words, "browse")
    await asyncio.wait_for(core.turns[chat], 40)
    t.cancel()
    return why


async def test_the_check_of_the_chosen_engine_is_asked_once(google, script, world):
    why = await _check(google, script, True)
    assert len(why) == 1 and "I do that by myself" in why[0] and "google.test" not in google.walled  # answered, so it is used from now on


async def test_without_an_answer_another_engine_is_used(google, script, world, monkeypatch):
    monkeypatch.setattr(loop, "ANSWER_CHECK", 2)
    why = await _check(google, script, False)
    assert len(why) == 1 and "google.test" in google.walled and any(r[1] == "search.test" for r in world.requests)


async def test_a_named_engine_is_not_waited_for_long(google, script, world, monkeypatch):
    """"... on google": without an answer it goes on, and does not come back to Google in the same task."""
    monkeypatch.setattr(loop, "ANSWER_CHECK", 2)
    google.db.set("search_url", "http://search.test/?q=%s")
    start = time.monotonic()
    why = await _check(google, script, False, "open the list of metro stations on google")
    assert len(why) == 1 and "I do that by myself" in why[0] and any(r[1] == "search.test" for r in world.requests) and time.monotonic() - start < 25
    run = _run(google, "open the list of metro stations on google")
    assert run.engine() == GOOGLE  # a new request may try again
    run.walled.add("google.test")
    assert run.engine() == "http://search.test/?q=%s"


def test_only_known_browsers(core, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda n, **k: "/bin/sh" if n == "brave" else None)
    if __import__("sys").platform == "linux":
        assert find_browser("brave") == "/bin/sh" and find_browser("edge") is None and set(BROWSERS) >= {"chrome", "edge", "brave"}


async def test_another_browser_has_a_profile_of_its_own(core):
    chrome = core.find_chrome()
    core.find_browser = lambda kind: chrome if kind == "brave" else None
    await core.open_browser()
    first = core.browser.folder()
    core.db.set("browser", "brave")
    await core.open_browser()
    assert core.browser.running and core.browser.folder() != first and core.browser.folder().name == "brave" and (core.browser.folder() / "Default").exists()
    core.db.set("browser", "edge")
    with pytest.raises(BrowserError, match="Edge was not found.*Settings"):
        await core.open_browser()
    core.db.set("browser", "chrome")
    await core.open_browser()
    assert core.browser.folder() == first and core.browser.exe is None


async def test_signing_in_after_a_change_uses_the_right_profile(core, monkeypatch, tmp_path):
    said, fake = tmp_path / "said", tmp_path / "browser"
    fake.write_text(f'#!/bin/sh\necho "$@" > {said}\n')
    fake.chmod(0o755)
    core.find_chrome, core.find_browser = (lambda: str(fake)), (lambda kind: str(fake))
    core.db.set("browser", "brave")
    await core.choose_browser()
    core.db.set("browser", "chrome")
    await core.sign_in()
    await core.signing
    assert f"--user-data-dir={core.home / 'chrome'} " in said.read_text()


async def test_choosing_an_engine_again_forgets_its_check(core):
    import httpx

    from errand.app import create_app, token
    core.walled = {"google.com": time.time(), "bing.com": time.time()}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core, 8787)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        r = await h.put("/api/settings", json={"search_url": ENGINES["Google"]})
        assert r.status_code == 200 and set(core.walled) == {"bing.com"} and (await h.put("/api/settings", json={"browser": "firefox"})).status_code == 400
