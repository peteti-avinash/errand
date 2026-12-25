"""Staying signed in, choosing the account, and the window for signing in."""
import asyncio
import secrets

import pytest

from errand.agent.tools import door
from tests.test_logins import _run


@pytest.fixture
def pw(world):
    world.password = "pw-" + secrets.token_hex(6)
    return world.password


async def test_a_sign_in_that_ends_with_the_browser_is_kept(core):
    b, see = core.browser, "document.cookie"
    core.accounts.add()
    await b.start(hidden=True)
    await b.open("http://member.test/")
    await b.tab.page.evaluate("document.cookie='until-closed=1; path=/'")
    for step in (lambda: b.use(2), lambda: b.use(1), b.stop):
        await step()
        await b.start(hidden=True)
        assert len(b.ctx.pages) == 1 and b.place() == ""  # the tabs of last time do not come back
        await b.open("http://member.test/")
        assert ("until-closed" in await b.tab.page.evaluate(see)) == (b.account == 1)
    await core.sign_out(1)
    await b.start(hidden=True)
    await b.open("http://member.test/")
    assert "until-closed" not in await b.tab.page.evaluate(see)


def test_the_second_login_goes_to_the_next_account(core, pw):
    a = core.save_login("member.test", "asha@example.test", pw)
    b = core.save_login("https://member.test/login", "ravi_travels", pw)
    c = core.save_login("member.test", "third.one", pw, 1)
    again = core.save_login("member.test", "asha@example.test", pw + "x")
    other = core.save_login("shop.test", "ravi_travels", pw)
    assert [(x["account"], x["moved"]) for x in (a, b, c, again, other)] == [(1, False), (2, True), (3, True), (1, False), (1, False)] and a["id"] == again["id"]


@pytest.mark.parametrize("text,ids,rest", [
    ("open member.test as ravi_travels", [2], "open member.test"), ("open my inbox with asha@example.test please", [1], "open my inbox please"), ("open member as @ravi_travels and read it", [2], "open member and read it"),
    ("open shop.test", [2], None), ("check member for news", [1, 2], None), ("open bank.test", [], None), ("chat with priya on member", [1, 2], None), ("write to asha@example.test.org", [], None), ("open yt", [3], None), ("open gmail", [3], None),
    ("open shop using priya's account", [2], "open shop")])
def test_whose_login_is_meant(core, pw, text, ids, rest):
    core.save_login("member.test", "asha@example.test", pw)
    core.save_login("member.test", "ravi_travels", pw)
    core.vault.save(2, "www.shop.test", "priya", pw)
    core.accounts.add()
    core.vault.by_hand(3, "accounts.google.com")
    assert core.vault.whose(text) == (ids, rest or text)


async def test_it_opens_with_the_account_that_can_sign_in(core, script, pw):
    core.accounts.add()
    core.vault.save(2, "member.test", "ravi@example.test", pw, ok=True)
    s = script("http://shop.test/")
    chat, msg, _ = await _run(core, "open shop.test")
    assert msg["meta"]["account"] == "Account 1"
    _, msg, _ = await _run(core, "open member.test", chat)  # only account 2 has a login there
    assert msg["meta"]["account"] == "Account 2" and "you are signed in" in msg["content"]
    _, msg, _ = await _run(core, "open member.test with account 1", chat)  # said in so many words
    assert msg["meta"]["account"] == "Account 1" and "you are signed in" not in msg["content"]
    core.save_login("member.test", "asha@example.test", pw)
    _, msg, _ = await _run(core, "open member.test as ravi@example.test")
    assert msg["meta"]["account"] == "Account 2" and not s.prompts


async def test_a_new_account_offers_to_sign_in(core, script):
    script("http://member.test/")
    _, msg, _ = await _run(core, "open member.test with account 2")
    assert msg["meta"]["signin"] == {"account": 2, "name": "Account 2", "address": "member.test"} and "Settings" not in msg["content"]


@pytest.mark.parametrize("text,url", [("can u open my youtube studio", "https://studio.youtube.com/"), ("open yt", "https://www.youtube.com/"), ("pls open gmail for me", "https://mail.google.com/mail/u/0/"), ("go to github.com", "https://github.com"), ("open youtube and play lofi", ""),
                                      ("open the second one", ""), ("open my orders", ""), ("open the article", ""), ("open google ai", ""), ("open the best website for python", "")])
def test_well_known_places_need_no_model(text, url):
    assert door(text) == url


async def _window(core, tmp_path):
    fake = tmp_path / "fake-chrome"
    fake.write_text("#!/bin/sh\nexec sleep 30\n")
    fake.chmod(0o755)
    core.find_chrome, core.sign_in_takes = lambda: str(fake), 0


async def test_hand_back_while_the_sign_in_window_is_open(core, script, tmp_path, monkeypatch):
    """The user signed in and pressed "Hand back" without closing the window: the task then said that the browser window was closed."""
    monkeypatch.setattr("errand.agent.loop.GOOGLE", "member.test")
    await _window(core, tmp_path)
    script("http://member.test/")

    async def yours(e):
        await core.sign_in("member.test")
        while not core.window:
            await asyncio.sleep(0.05)
        assert not core.browser.running
        core.vault.save(1, "x.test", "a", "b")
        await core.control("agent")
    _, msg, seen = await _run(core, "open my member.test", yours=yours)
    assert msg["meta"]["status"] == "done" and "closed" not in msg["content"] and core.browser.place() == "http://member.test/" and not core.signing
    assert "member.test" not in {p["host"] for p in core.vault.places()}  # the window was closed without signing in, and the page showed it
    assert msg["meta"]["signin"]["address"] in ("member.test", "accounts.google.com")


async def test_the_window_without_a_task(core, tmp_path):
    await _window(core, tmp_path)
    await core.sign_in("member.test", 1)
    while not core.window:
        await asyncio.sleep(0.05)
    await core.control("agent")
    await asyncio.wait_for(core.signing, 5)
    assert not core.browser_lock.locked() and core.browser.control == "agent"


async def test_signing_in_by_hand_is_noted(core, script, pw):
    async def yours(e):
        p = core.browser.tab.page
        await p.evaluate("document.cookie='in=yes; max-age=86400'")
        await p.reload()
        await core.control("agent")
    script("http://member.test/")
    _, msg, _ = await _run(core, "log in to member.test", yours=yours)
    assert [(p["account"], p["host"], p["id"]) for p in core.vault.places()] == [(1, "member.test", None)]
    await core.sign_out(1)
    assert not core.vault.places()
    core.vault.by_hand(1, "member.test")  # it was signed in once, but the website has forgotten it
    script("http://member.test/")
    _, msg, _ = await _run(core, "open the member.test login")
    assert "not signed in yet" in msg["content"] and not core.vault.places()


def test_a_google_sign_in_from_before_counts(core):
    """It was made with an older version, which kept no list. Without this, another account would be used for YouTube."""
    import sqlite3
    core.accounts.add()
    f = core.home / "chrome" / "Default" / "Cookies"
    f.parent.mkdir(parents=True)
    c = sqlite3.connect(f)
    c.execute("CREATE TABLE cookies(host_key TEXT, name TEXT, encrypted_value BLOB)")
    c.execute("INSERT INTO cookies VALUES('.google.com','SID',x'00')")
    c.commit()
    c.close()
    core.vault.by_hand(2, "accounts.google.com")
    core.note_google()
    assert sorted(core.vault.whose("open youtube")[0]) == [1, 2] and core._account("open youtube", None, False)[1] == 1 and not (core.home / "chrome-2").exists()


@pytest.mark.parametrize("kind", ["brave", "edge", "chrome"])
async def test_another_browser_is_still_the_one_after_a_restart(core, kind):
    """Looking for a Google sign-in at the start once set the kind of browser, but not its program: Chrome then opened with the folder of Brave."""
    from errand.core import Core
    core.db.set("browser", kind)
    again = Core(core.home, test_map=core.browser.test_map)
    again.find_browser, again.find_chrome = lambda k: f"/opt/{k}", lambda: "/opt/chrome"
    assert await again.choose_browser() == f"/opt/{kind}"
    assert (again.browser.kind, again.browser.exe) == (kind, None if kind == "chrome" else f"/opt/{kind}")
    await again.close()
