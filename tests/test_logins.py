"""Accounts and saved logins. The passwords here are made up for each run and only work on the practice sites."""
import asyncio
import logging
import secrets

import pytest
from starlette.testclient import TestClient

from errand.browser.session import BrowserError
from errand.app import COOKIE, create_app, token


@pytest.fixture
def pw(world):
    world.password = "pw-" + secrets.token_hex(6)
    return world.password


async def _run(core, text, chat=None, yours=None, answer="yes"):
    """Runs one message. yours: what the user does when the browser is handed to them."""
    q, seen = asyncio.Queue(), []
    core.clients.add(q)
    chat = core.send(chat, text, "browse")
    while core.turns or not q.empty():
        try:
            e = await asyncio.wait_for(q.get(), 0.5)
        except TimeoutError:
            continue
        seen.append(e)
        if e["type"] == "approval":
            core.decide(e["id"], answer)
        if e["type"] == "run" and e["status"] == "yours":
            await yours(e) if yours else await core.control("agent")
    core.clients.discard(q)
    return chat, core.messages(chat)[-1], seen


def _everything(core) -> str:
    return "\n".join(str(r) for t in ("messages", "steps", "runs", "approvals", "chats", "logins", "settings") for r in core.db.all(f"SELECT * FROM {t}"))


async def test_a_saved_login_is_used_once_allowed_and_never_leaks(core, script, pw, caplog):
    caplog.set_level(logging.DEBUG, "errand")
    core.save_login("member.test", "asha@example.test", pw)
    s = script("http://member.test/", [{"do": "login"}], [{"do": "read"}], [{"do": "done", "text": "Your number is 7731."}])
    _, msg, seen = await _run(core, "look at member.test and tell me my number")
    asked = [e for e in seen if e["type"] == "approval"]
    assert msg["content"] == "Your number is 7731." and [a["kind"] for a in asked] == ["login"] and "asha@example.test" in asked[0]["why"]
    assert "use do=login" in s.prompts[0] and "•••" in s.prompts[2]  # the page printed the password, and the model still did not get it
    assert pw not in "\n".join(s.prompts) + _everything(core) + str(seen) + caplog.text
    # next time nothing is asked, and the site remembers the user anyway
    await core.browser.tab.page.context.clear_cookies()
    script("http://member.test/", [{"do": "login"}], [{"do": "done", "text": "In again."}])
    _, msg, seen = await _run(core, "look at member.test again")
    assert msg["content"] == "In again." and not [e for e in seen if e["type"] == "approval"]


async def test_no_invented_address_is_typed_into_a_sign_in(core, script, world):
    s = script("http://member.test/", [{"do": "type", "id": "Email", "text": "user@example.com", "enter": True}], [{"do": "done", "text": "It needs a sign-in."}])
    _, msg, seen = await _run(core, "look at member.test and tell me my number")
    assert [e["login"] for e in seen if e["type"] == "run" and e["status"] == "yours"] == ["member.test"] and not [r for r in world.requests if r[0] == "POST"] and "had the browser to sign in" in s.prompts[1]


async def test_google_goes_straight_to_the_user(core, script, monkeypatch):
    monkeypatch.setattr("errand.agent.loop.GOOGLE", "member.test")  # stands in for Google's sign-in page
    s = script("http://member.test/", [{"do": "done", "text": "It needs a Google sign-in."}])
    _, msg, seen = await _run(core, "look at member.test and tell me my number")
    assert [e.get("google") for e in seen if e["type"] == "run" and e["status"] == "yours"] == [True] and "did not sign in to Google" in s.prompts[0]


async def test_only_signing_in(core, script, pw):
    core.save_login("member.test", "asha@example.test", pw)
    s = script("http://member.test/")
    _, msg, _ = await _run(core, "log in to member.test")
    assert "You are signed in to member.test" in msg["content"] and not s.prompts  # no model needed


async def test_a_wrong_password_is_tried_once(core, script, pw, world):
    core.save_login("member.test", "asha@example.test", "wrong-" + pw)
    script("http://member.test/")
    _, msg, seen = await _run(core, "log in to member.test")
    assert world.sent == ["wrong-" + pw] and msg["meta"]["status"] == "unfinished" and any("did not work" in (e.get("why") or "") for e in seen if e["type"] == "run")


@pytest.mark.parametrize("address", ["http://member-login.test/", "http://member-login.test/framed"])
async def test_a_look_alike_gets_nothing(core, script, pw, world, address):
    core.save_login("member.test", "asha@example.test", pw)
    s = script(address, [{"do": "done", "text": "Stopped."}])
    await _run(core, "look at " + address)
    assert "use do=login" not in s.prompts[0] and not world.leaks
    assert await core.browser.sign_in("member.test", "asha@example.test", pw) and not world.leaks


async def test_refusing_means_no(core, script, pw, world):
    core.save_login("member.test", "asha@example.test", pw)
    script("http://member.test/", [{"do": "login"}], [{"do": "login"}], [{"do": "done", "text": "Not signed in."}])
    _, msg, seen = await _run(core, "look at member.test and tell me my number", answer="no")
    assert not world.sent and len([e for e in seen if e["type"] == "approval"]) == 1


async def test_saving_a_login_from_the_card(core, script, pw, world):
    async def yours(e):
        assert e["login"] == "member.test"
        core.save_and_use("asha@example.test", pw)
    script("http://member.test/")
    _, msg, seen = await _run(core, "log in to member.test", yours=yours)
    assert "You are signed in" in msg["content"] and world.sent == [pw] and pw not in _everything(core) + str(seen)
    assert [(r["host"], r["username"], r["ok"]) for r in core.vault.all()] == [("member.test", "asha@example.test", 1)]


async def test_each_account_is_signed_in_on_its_own(core, script, pw):
    core.save_login("member.test", "asha@example.test", pw)
    script("http://member.test/")
    chat, msg, _ = await _run(core, "log in to member.test using acc 1")
    assert "You are signed in" in msg["content"] and core.browser.account == 1
    s = script("http://member.test/", [{"do": "done", "text": "Open."}])
    _, msg, _ = await _run(core, "look at member.test with account 2")
    assert core.browser.account == 2 and "Hello member" not in s.prompts[0] and "Account 2 is new" in msg["content"] and msg["meta"]["account"] == "Account 2"
    assert "use do=login" not in s.prompts[0]  # logins belong to their own account
    s = script("http://member.test/", [{"do": "done", "text": "Open."}])
    await _run(core, "look at member.test", chat)  # this chat used account 1, which is still signed in
    assert core.browser.account == 1 and "Hello member" in s.prompts[0]
    _, msg, _ = await _run(core, "switch to account 2", chat)
    assert msg["content"].startswith("I switched to Account 2. member.test is open.") and core.browser.account == 2
    await core.remove_account(2)
    assert not (core.home / "chrome-2").exists() and core.browser.account == 1


async def test_one_request_in_several_accounts(core, script, pw):
    core.accounts.add("Work")
    for a in (1, 2):
        core.vault.save(a, "member.test", f"user{a}@example.test", pw, ok=True)
    script("http://member.test/", [{"do": "login"}], [{"do": "done", "text": "Number 7731."}], [{"do": "login"}], [{"do": "done", "text": "Number 7731 too."}])
    chat, _, _ = await _run(core, "look at member.test in account 1 and work account and tell me the number")
    assert [m["content"] for m in core.messages(chat)[1:]] == ["**Account 1:** Number 7731.", "**Work:** Number 7731 too."]


@pytest.mark.parametrize("text,ids,rest", [
    ("open yt with acc 1 and acc 2", [1, 2], "open yt"), ("check my mail in both accounts", [1, 2, 3], "check my mail"), ("open yt in accounts 1, 2 and 3", [1, 2, 3], "open yt"),
    ("compare my work and home accounts on youtube", [2, 3], "compare on youtube"), ("open yt with account 2", [], None), ("find 2 and 3 star hotels", [], None), ("search work and travel", [], None)])
def test_which_accounts(core, text, ids, rest):
    core.accounts.add("Work")
    core.accounts.add("Home")
    got = core.accounts.several(text)
    assert got[0] == ids and (rest is None or got[1] == rest)


async def test_signing_in_in_ordinary_chrome(core, script, tmp_path):
    said = tmp_path / "said"
    fake = tmp_path / "fake-chrome"
    fake.write_text(f'#!/bin/sh\necho "$@" > {said}\nsleep 0.5\n')
    fake.chmod(0o755)
    core.find_chrome = lambda: str(fake)
    script("http://member.test/", [{"do": "done", "text": "Open."}])
    await _run(core, "look at member.test")
    await core.sign_in("https://accounts.google.com/", 1)
    with pytest.raises(ValueError):
        await core.sign_in("", 1)
    await core.signing
    assert f"--user-data-dir={core.home / 'chrome'}" in said.read_text() and "https://accounts.google.com/" in said.read_text() and not core.browser_lock.locked()
    with pytest.raises(ValueError):
        await core.sign_in("javascript:alert(1)", 1)

    async def yours(e):
        await core.sign_in("member.test")
    script("http://member.test/")
    _, msg, seen = await _run(core, "log in to member.test", yours=yours)  # in the middle of a task: it comes back to the same page and goes on
    assert "still shows its sign-in form" in msg["content"] and core.browser.place() == "http://member.test/"


async def test_it_never_falls_back_to_the_users_own_chrome(core, tmp_path):
    (tmp_path / "chrome").write_text("not a folder")
    with pytest.raises(BrowserError, match="can't be used"):
        await core.browser.start(hidden=True)
    assert not core.browser.running


async def test_the_server_never_returns_a_password(core, pw):
    c = TestClient(create_app(core, 8787), base_url="http://127.0.0.1:8787", headers={"Authorization": f"Bearer {token(core.home)}"})
    assert c.post("/api/logins", json={"address": "https://member.test/login?x=1", "username": "a", "password": pw}).status_code == 200
    got = c.get("/api/logins")
    assert got.json()[0]["host"] == "member.test" and pw not in got.text + c.get("/api/state").text and pw.encode() not in (core.home / "errand.db").read_bytes()
    assert c.post("/api/logins", json={"address": "a@evil.test", "username": "a", "password": pw}).status_code == 400
    assert TestClient(create_app(core, 8787), base_url="http://127.0.0.1:8787").get("/api/logins").status_code == 403
    assert c.delete("/api/accounts/1").status_code == 400 and COOKIE


@pytest.mark.parametrize("saved", [True, False])
async def test_opening_a_site_also_signs_in(core, script, pw, world, monkeypatch, saved):
    if saved:
        core.save_login("member.test", "asha@example.test", pw)
    else:
        monkeypatch.setattr("errand.agent.loop.GOOGLE", "member.test")
    s = script("http://member.test/")
    _, msg, seen = await _run(core, "open member.test")
    yours = [e for e in seen if e["type"] == "run" and e["status"] == "yours"]
    if saved:
        assert "**Members** is open, and you are signed in." == msg["content"] and world.sent == [pw] and not yours
    else:
        assert [e.get("google") for e in yours] == [True] and "not signed in yet" in msg["content"]
    assert not s.prompts


async def test_stop_ends_a_request_in_several_accounts(core, script):
    core.accounts.add()
    script("http://member.test/", [{"do": "ask", "text": "Which one?"}])
    q = asyncio.Queue()
    core.clients.add(q)
    chat = core.send(None, "look at member.test in account 1 and account 2", "browse")
    while True:
        e = await asyncio.wait_for(q.get(), 20)
        if e["type"] == "run" and e["status"] == "question":
            await core.stop(chat)
            break
    assert not core.turns and len(core.db.all("SELECT * FROM runs")) == 1 and core.browser.account == 1


async def test_account_mistakes_are_explained_in_the_chat(core, script):
    script("http://member.test/", [{"do": "done", "text": "Open."}])
    _, msg, _ = await _run(core, "look at member.test with acc 9")
    assert "There is no account 9. You have 1: Account 1." in msg["content"]
    chat, _, _ = await _run(core, "look at member.test in acc 1 and acc 2")  # a second account is made on the way
    said = [m["content"] for m in core.messages(chat)[1:]]
    assert len(said) == 3 and "Account 2 is new" in said[0] and said[1].startswith("**Account 1:**") and said[2].startswith("**Account 2:**")
    for t in ("I opened a bank account 10 years ago", "I made an account 2 years ago", "my account 4532 is blocked"):
        assert core.accounts.named(t)[0] is None and core.accounts.several(t)[0] == []
