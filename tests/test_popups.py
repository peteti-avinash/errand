"""Boxes over a page that ask for something: closed by the app, unless they matter for the task."""
import json

import pytest

C = lambda i: {"do": "click", "id": i}
DONE = {"do": "done", "text": "It holds one litre."}


@pytest.mark.parametrize("path,about", [("login", "signing in"), ("notify", "notifications"), ("where", "your location"), ("letter", "a newsletter or an offer"), ("escape", "signing in")])
async def test_a_box_that_wants_something_is_closed(script, play, core, path, about):
    s = script(f"http://popup.test/{path}", [C("Details")], [DONE])
    msg, asked = await play("How much does the blue bottle hold on popup.test?")
    did = [json.loads(r["data"]).get("what") for r in core.db.all("SELECT data FROM steps WHERE run_id=? ORDER BY id", msg["meta"]["run"])]
    assert f"Closed a pop-up about {about}" in did and not asked
    assert "Details: holds one litre." in s.prompts[-1] and "WRONG BUTTON" not in s.prompts[-1]


@pytest.mark.parametrize("path,task", [("wall", "How much does the blue bottle hold on popup.test?"), ("sure", "How much does the blue bottle hold on popup.test?"), ("city", "How much does the blue bottle hold on popup.test?"), ("login", "What does the login box on popup.test say?")])
async def test_a_box_that_matters_stays(script, play, core, path, task):
    s = script(f"http://popup.test/{path}", [DONE])
    msg, _ = await play(task)
    did = [json.loads(r["data"]).get("what") or "" for r in core.db.all("SELECT data FROM steps WHERE run_id=? ORDER BY id", msg["meta"]["run"])]
    assert not any("pop-up" in d for d in did) and s.prompts and "WRONG BUTTON" not in s.prompts[-1]


async def test_chrome_does_not_ask_for_location_or_notifications(core):
    await core.open_browser()
    page = core.browser.tab.page
    await core.browser.open("http://popup.test/")
    states = await page.evaluate("async () => { const out = []; for (const name of ['geolocation', 'notifications', 'camera', 'microphone']) out.push((await navigator.permissions.query({name})).state); return out }")
    assert "prompt" not in states
    p = json.loads((core.browser.folder() / "Default" / "Preferences").read_text())
    assert p["profile"]["default_content_setting_values"]["geolocation"] == 2 and p["plugins"]["always_open_pdf_externally"] is True
