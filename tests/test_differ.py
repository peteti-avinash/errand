"""What changed between two files, charts in Word files, tasks in photos, and wishes for a file that a model turned down."""
import asyncio
import io
import time
import zipfile

import pytest

from errand import differ, drawn, files, make
from errand.core import Core
from errand.models.base import Reply

OLD = """Rental agreement
The rent is Rs 8,000 per month, paid by the 5th. The tenant pays for
electricity. Pets are not allowed.
1. Notice period: one month.
2. Deposit: Rs 20,000.
3. The landlord repairs the roof.
"""
NEW = """Rental Agreement

The rent is Rs 9,000 per month, paid by the 5th. The tenant
pays for electricity.
1. Notice period: two months.
2. The tenant paints the walls once a year.
3. Deposit: Rs 20,000.
4. The landlord repairs the roof.
"""


@pytest.fixture
async def core(tmp_path):
    c = Core(tmp_path)
    c.db.set("jobs", {j: {"provider": "p", "model": "m"} for j in ("chat", "browse", "vision", "background")})
    yield c
    await c.close()


async def attach(core, name, data):
    d = core.home / "attached" / f"t{time.time_ns()}"
    d.mkdir(parents=True)
    (d / name).write_bytes(data if isinstance(data, bytes) else data.encode())
    return (await core.attach(d, name))["id"]


async def say(core, text, chat=None, files=None):
    chat = core.send(chat, text, attached=files)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


def test_only_real_changes_are_named():
    said = differ.answer(("v1", OLD), ("v2", NEW))
    assert said.startswith("**4 things changed** from v1 to v2.") and "Rs ~~8,000~~ **9,000** per month" in said and "Notice period: ~~one month.~~ **two months.**" in said
    assert "**New in v2**\n\n- The tenant paints the walls once a year." in said and "**No longer in v2**\n\n- Pets are not allowed." in said
    assert "Deposit" not in said and "electricity" not in said and "roof" not in said  # other numbers and other line breaks are no changes


def test_the_same_moved_and_quite_different():
    assert "are the same" in differ.answer(("a", OLD), ("b", OLD.replace("\n", "  \n")))
    said = differ.answer(("a", "One is here.\nTwo is here.\nThree is here.\nFour is here."), ("b", "Two is here.\nThree is here.\nFour is here.\nOne is here."))
    assert "are the same. 1 part stands in another place" in said
    assert differ.answer(("a", OLD), ("b", "A recipe for soup.\nBoil water.\nAdd salt.")) is None
    assert "1.5" in differ.answer(("a", "It costs 1.5 lakh."), ("b", "It costs 15 lakh."))


def test_rows_of_a_table():
    s = lambda name, *rows: files._sheet(name, [["Item", "Qty", "Price"], *rows])
    for name in ("Jan", ""):
        said = differ.answer(("a", s(name, ["Rice", "1", "350"], ["Oil", "2", "180"], ["Soap", "3", "40"])), ("b", s(name, ["Rice", "1", "390"], ["Oil", "1", ""], ["Tea", "1", "220"])), rows=True)
        assert "- Rice: Price ~~350~~ **390**" in said and "- Oil: Qty ~~2~~ **1**, Price ~~180~~ (empty now)" in said and "- Tea · 1 · 220" in said and "- Soap · 3 · 40" in said and "total" not in said


@pytest.mark.parametrize("text,yes", [("what changed", True), ("what changed between these two files?", True), ("compare these files", True), ("find the differences", True), ("compare them", True), ("compare them and tell me which is better", False), ("compare the quotes in a table", False), ("what is the total", False)])
def test_what_asks_for_changes(text, yes):
    assert differ.asked(text) is yes


async def test_two_versions_in_a_chat(core):
    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call
    a, b = await attach(core, "v1.txt", OLD), await attach(core, "v2.txt", NEW)
    chat, m = await say(core, "what changed?", files=[a, b])
    assert "4 things changed** from v1.txt to v2.txt" in m["content"] and m["meta"]["read"] == [a, b] and not m["meta"].get("model")
    c = await attach(core, "v3.txt", NEW.replace("9,000", "9,500"))
    _, m = await say(core, "and what changed in this one?", chat, [c])
    assert "1 thing changed** from v2.txt to v3.txt" in m["content"] and "~~9,000~~ **9,500**" in m["content"]


async def test_tasks_on_a_photo(core):
    asked = []

    async def call(job, msgs, **k):
        asked.append((job, msgs))
        return Reply(text="- me: book tickets before 2 January\n- Ravi to check the budget", model="m", provider="p")

    async def structured(job, msgs, shape, **k):
        assert "book tickets" in msgs[1]["content"]
        return {"about": "", "items": [{"who": "me", "what": "Book tickets", "due": "before 2 January"}, {"who": "Ravi", "what": "Check the budget", "due": ""}, {"who": "", "what": "Pay the driver", "due": ""}]}, Reply(text="", model="m", provider="p")
    core.router.call, core.router.structured = call, structured
    _, m = await say(core, "list the tasks", files=[await attach(core, "page.jpg", b"\xff\xd8\xff\xe0" + b"0" * 50)])
    assert asked[0][0] == "vision" and asked[0][1][1]["images"] and "- Book tickets — before 2 January" in m["content"] and "**Ravi**: Check the budget" in m["content"] and "driver" not in m["content"]


REPORT = "# Population report\n\n## By census\n\n| Year | Population (million) |\n|---|---|\n| 1991 | 846 |\n| 2001 | 1,029 |\n| 2011* | 1,211 |\n\n## States\n\n| State | People (million) | Area (thousand km²) |\n|---|---|---|\n| UP | 200 | 241 |\n| Bihar | 104 | 94 |\n| Goa | 1.5 | 4 |\n"
parts = lambda data: {n: zipfile.ZipFile(io.BytesIO(data)).read(n) for n in zipfile.ZipFile(io.BytesIO(data)).namelist()}


def test_a_report_in_word_has_charts():
    got = parts(make.make("docx", REPORT))
    assert [n for n in got if n.startswith("word/charts/chart")] == ["word/charts/chart1.xml"]  # people and area have no scale in common
    doc = got["word/document.xml"].decode()
    assert doc.index("<c:chart ") < doc.index("<w:tbl>") and "Population (million)" in doc and b"lineChart" in got["word/charts/chart1.xml"] and b'charts/chart1.xml' in got["word/_rels/document.xml.rels"]
    assert b"/word/charts/chart1.xml" in got["[Content_Types].xml"] and got["word/embeddings/numbers1.xlsx"][:2] == b"PK"


def test_a_bill_has_none_unless_it_was_a_chart():
    bill = "# Invoice\n\n| Item | Amount |\n|---|---|\n| Chair | 1200 |\n| Table | 4000 |\n| Lamp | 700 |\n"
    charts = lambda *a: sum("charts/chart" in n and "rels" not in n for n in parts(make.make("docx", *a)))
    assert charts(bill) == 0 and charts(bill.replace("Invoice", "Costs")) == 0 and charts(bill.replace("Invoice", "Costs"), True) == 1 and charts(bill.replace("Invoice", "Chart of costs")) == 1


@pytest.mark.parametrize("text,kind,ask", [("write a short report on rain as a word file, with numbers", "docx", "write a short report on rain with numbers"), ("list the planets in a csv, with their moons", "csv", "list the planets with their moons"), ("what is the best word file with pictures", None, ""), ("write a story in 200 words about a king", None, "")])
def test_a_file_with_something_after_it(text, kind, ask):
    got = make.wants(text)
    assert got == ({"kind": kind, "ask": ask} if kind else None)


async def test_a_model_that_says_it_cannot_make_files_is_not_believed(core):
    said = ["I can’t create Excel files directly. Here is the list.", "## Costs\n\n| Item | Rs |\n|---|---|\n| Tea | 20 |"]

    async def call(job, msgs, **k):
        t = said.pop(0)
        if k.get("on_text"):
            await k["on_text"](t)
        return Reply(text=t, model="m", provider="p")
    core.router.call = call
    _, m = await say(core, "my costs pls, excel file: tea 20")
    assert m["meta"]["file"]["kind"] == "xlsx" and "Tea" in m["content"] and not said
    assert make.denied("I cannot make slides", "tell me about slides") is None and make.denied("I can't send emails", "a word file") is None
