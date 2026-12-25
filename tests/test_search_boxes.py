"""Only real search boxes may skip the questions. Words like "to" and "city" also appear on fields that send things."""
import pytest

T = lambda id, text, enter=False: {"do": "type", "id": id, "text": text, "enter": enter}
C = lambda id: {"do": "click", "id": id}
DONE = {"do": "done", "text": "finished"}


@pytest.mark.parametrize("start,turn,kind", [
    ("http://mail.test/compose", [T('field "To"', "Asha Rao", True)], "send"),
    ("http://mail.test/compose", [T('field "To"', "Asha Rao"), C("Send")], "send"),
    ("http://lab.test/reply", [T('"Write to Asha"', "Hello", True)], "send"),
    ("http://lab.test/reply", [T('"Reply to Asha"', "Hello"), C("Post reply")], "send"),
    ("http://lab.test/reply", [T('"Type a message"', "Hello", True)], "send"),
    ("http://lab.test/reply", [C("Show interest")], "send"),
    ("http://lab.test/reply", [C("Find friends and send invites")], "send"),
    ("http://lab.test/reply", [T("Delivery address", "12 Lake Road")], "personal")])
async def test_these_ask(script, play, world, start, turn, kind):
    script(start, turn, [DONE])
    _, asked = await play(f"Use {start}: Hello, 12 Lake Road, Asha Rao")
    assert [a["kind"] for a in asked] == [kind] and not world.sent and not world.comments


@pytest.mark.parametrize("start,turn", [
    ("http://lab.test/reply", [C("Show more results")]), ("http://lab.test/reply", [T('"Search"', "taps", True)]), ("http://lab.test/reply", [T('"Search"', "taps"), C('button "Search"')]),
    ("http://shop.test/", [C("Mice")]), ("http://search.test/?q=x", [T('"Search"', "a b", True)]), ("http://trains.test/", [T('"From"', "Pune")])])
async def test_these_do_not(script, play, world, start, turn):
    script(start, turn, [DONE])
    _, asked = await play(f"Use {start}")
    assert not asked
