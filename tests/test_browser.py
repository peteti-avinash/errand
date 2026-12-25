"""Awkward pages: dialogs, downloads, new tabs, shadow parts, frames, editors, hidden text."""
import base64

import pytest
import pytest_asyncio

C = lambda id: {"do": "click", "id": id}
DONE = {"do": "done", "text": "finished"}


@pytest_asyncio.fixture
async def lab(core):
    b = core.browser
    await b.start(hidden=True)
    await b.open("http://lab.test/")
    await b.settle()
    return b


async def press(b, text):
    s = await b.snapshot()
    gid = next(g for g, t in s.rows if g and text in t)
    err = await b.click(gid)
    await b.settle()
    return err, await b.snapshot()


async def test_what_the_model_sees(lab):
    s = (await lab.snapshot()).text
    assert "hunter2" not in s and s.count("[private: only the user can fill this]") == 2 and "trap text" not in s
    for x in ("Shadow button", 'text box "Editor"', "Inner button", 'checkbox "Fancy box"', "file picker", 'combobox "Colour"'):
        assert x in s, x + "\n" + s


async def test_parts_can_be_used(lab):
    for text, result in (("Shadow button", "Shadow pressed"), ("Fancy box", "Box is on"), ("Inner button", "Inner pressed")):
        err, s = await press(lab, text)
        assert not err and result in s.text, (text, err, s.text)
    s = await lab.snapshot()
    gid = next(g for g, t in s.rows if '"Editor"' in t)
    await lab.click(gid)
    f = await lab.focused()
    assert f["gid"] == gid and f["freetext"] and await lab.fill(gid, "Hello there") is None and 'value="Hello there"' in (await lab.snapshot()).text


async def test_page_script_cannot_see_ours(lab):
    await lab.snapshot()
    assert await lab.tab.page.evaluate("typeof __er") == "undefined"


async def test_dialogs_and_downloads_ask(core, script, play, world):
    script("http://lab.test/", [C("Reset layout")], [C("Export list")], [C("Bookmark")], [DONE])
    msg, asked = await play("Use lab.test", {"dialog": "yes", "download": "yes"})
    steps = " ".join(s["data"] for s in core.db.all("SELECT data FROM steps"))
    assert [a["kind"] for a in asked] == ["dialog", "download"] and "It was reset" in steps and "Saved for later" in steps and "Alert closed" in steps
    assert (core.home / "Errand" / "list.csv").exists()
    script("http://lab.test/", [C("Reset layout")], [C("Export list")], [DONE])
    await play("Use lab.test")
    assert len(list((core.home / "Errand").iterdir())) == 1 and "Kept" in " ".join(s["data"] for s in core.db.all("SELECT data FROM steps"))


async def test_new_tab_and_back(core, script, play, world):
    s = script("http://lab.test/", [C("Open details")], [C("Close tab")], [DONE])
    await play("Use lab.test")
    assert "You are in the new tab." in s.prompts[1] and "Pick a colour" in s.prompts[2], s.prompts[2]


async def test_custom_dropdown_by_name(script, play, world):
    s = script("http://lab.test/", [{"do": "select", "id": 'combobox "Colour"', "text": "Blue"}], [DONE])
    await play("Use lab.test")
    assert "Colour blue" in s.prompts[1]


async def test_files_and_robot_checks_go_to_the_user(core, script, play, world):
    seen = []

    async def user(e):
        if e["type"] == "run" and e["status"] == "yours":
            seen.append(e["why"])
            if "person" in e["why"]:
                await core.browser.tab.page.goto("http://lab.test/")
            await core.control("agent")
    script("http://lab.test/wall", [C("Your photo")], [DONE])
    await play("Use lab.test", on_event=user)
    assert seen == ["lab.test wants to check that you are a person. Answer it in the browser and I carry on by myself.", "This needs a file from your computer."]


@pytest.mark.parametrize("turn", [C("I'm not a robot"), C("I am human"), {"do": "type", "id": "Type the characters", "text": "x7Kp"}])
async def test_robot_checks_are_never_answered(core, script, play, world, turn):
    seen = []

    async def user(e):
        if e["type"] == "run" and e["status"] == "yours":
            seen.append(e["why"])
            await core.control("agent")
    script("http://lab.test/robot", [turn], [DONE])
    await play("Use lab.test/robot", on_event=user)
    assert seen == ["This site wants to check that you are a person."] and not world.comments


async def test_practice_runs_cannot_reach_real_sites(lab):
    assert await lab.open("https://example.com/")


async def test_searches_use_the_search_page_you_chose(core, script, play):
    script("https://www.google.com/search?q=kaveri+river+length", [DONE])
    await play("How long is the Kaveri?")
    assert core.browser.tab.page.url.lower().startswith("http://search.test/?q=how+long+is+the+kaveri")


async def test_live_picture(lab):
    import asyncio
    got = asyncio.Event()

    async def cb(data):
        if data[:2] == b"\xff\xd8":
            got.set()
    await lab.watch(cb)
    await asyncio.wait_for(got.wait(), 5)
    lab.unwatch(cb)
    assert base64.b64decode(await lab.shot())[:2] == b"\xff\xd8"


@pytest.mark.parametrize("name", ["Verify", "Switch to traditional CAPTCHA"])
async def test_a_check_with_a_plain_button_is_not_pressed(core, script, play, world, name):
    """Brave's check has a button that says only "Verify". A small model pressed it."""
    seen = []

    async def user(e):
        if e["type"] == "run" and e["status"] == "yours":
            seen.append(e["why"])
            if len(seen) > 1:
                await core.browser.tab.page.goto("http://lab.test/")
            await core.control("agent")
    script("http://lab.test/notabot", [C(name)], [DONE])
    await play("Use lab.test/notabot", on_event=user, timeout=20)
    assert seen and all("you are a person" in w for w in seen) and not [r for r in world.requests if r[2] == "/pressed"]
