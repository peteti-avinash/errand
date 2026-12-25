"""Answers as real files: Word, Excel, PowerPoint and CSV."""
import asyncio
import io
import re
import zipfile
from xml.etree import ElementTree

import httpx
import pytest

from errand import files, make
from errand.agent.tools import no_repeats, settles
from errand.app import create_app, token
from errand.models.base import Reply

DOC = """# Solar System

A short tour for class 8.

## The Sun
- The Sun holds **99.8%** of the mass, see [Wikipedia](https://en.wikipedia.org/wiki/Sun).
  - A smaller point
1. First
2. Second

## Prices

| Planet | Price | Share | Phone |
|---|---:|---|---|
| Mercury & co | ₹1,284.50 | 12% | 09876543210 |
| Earth <b> | ₹12,61,100 | 3.5% | 007 |

గౌరవనీయులైన అయ్యా

```
a = 1 & 2 < 3
```
"""


@pytest.mark.parametrize("kind", ["docx", "xlsx", "pptx"])
def test_every_part_is_sound_and_errand_reads_it_back(kind):
    data = make.make(kind, DOC)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        for n in names:
            ElementTree.fromstring(z.read(n))
        kinds = z.read("[Content_Types].xml").decode()
        for n in names - {"[Content_Types].xml"}:
            assert n.endswith(".rels") or f'"/{n}"' in kinds, n
        for n in names:  # every link inside the file leads to a part that is there
            if n.endswith(".rels"):
                base = n.replace("_rels/", "").rpartition("/")[0]
                for r in ElementTree.fromstring(z.read(n)):
                    if r.get("TargetMode") != "External":
                        path = [p for p in f"{base}/{r.get('Target')}".split("/") if p]
                        while ".." in path:
                            i = path.index("..")
                            del path[i - 1:i + 1]
                        assert "/".join(path) in names, (n, r.get("Target"))
    text = files._office(data, "x")[1]
    assert "Mercury & co" in text and "Earth <b>" in text and "**" not in text


def test_word_keeps_headings_lists_and_links():
    with zipfile.ZipFile(io.BytesIO(make.docx(DOC))) as z:
        body, rels = z.read("word/document.xml").decode(), z.read("word/_rels/document.xml.rels").decode()
    assert '"Title"' in body and '"Heading2"' in body and '<w:numId w:val="1"/>' in body and '<w:numId w:val="2"/>' in body and "గౌరవనీయులైన" in body
    assert 'Target="https://en.wikipedia.org/wiki/Sun" TargetMode="External"' in rels


def test_only_web_addresses_become_links():
    with zipfile.ZipFile(io.BytesIO(make.docx("[a](file:///etc/passwd) and [b](javascript:alert(1)) end"))) as z:
        assert "External" not in z.read("word/_rels/document.xml.rels").decode()


def test_excel_gets_numbers_and_leaves_the_rest():
    with zipfile.ZipFile(io.BytesIO(make.xlsx(DOC))) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
    assert "<v>1284.5</v>" in sheet and "<v>1261100</v>" in sheet and "<v>0.12</v>" in sheet
    assert ">09876543210</t>" in sheet and ">007</t>" in sheet


def test_a_formula_in_an_answer_stays_text():
    t = "| a | b |\n|---|---|\n| =HYPERLINK(\"http://x\") | -5 |\n| @SUM(A1) | +cmd |"
    with zipfile.ZipFile(io.BytesIO(make.xlsx(t))) as z:
        assert "<f>" not in z.read("xl/worksheets/sheet1.xml").decode()
    out = make.as_csv(t).decode("utf-8-sig")
    assert "'=HYPERLINK" in out and "'@SUM" in out and "'+cmd" in out and ",-5" in out


def test_long_slides_go_on():
    s = make.slides("# Big\n\nintro\n\n## One\n" + "\n".join(f"- point number {i} with enough words to fill a whole line of the slide, really" for i in range(12)))
    assert s[0]["first"] and [x["title"] for x in s[1:]] == ["One", "One (2)", "One (3)"][:len(s) - 1] and len(s) > 2
    assert sum(len(x["lines"]) for x in s[1:]) == 12


@pytest.mark.parametrize("kind", ["docx", "xlsx", "pptx", "csv", "md"])
@pytest.mark.parametrize("text", ["", "x", "|", "| a |\n|---|", "# ", "```\nopen", "\x00\x0b bad \ud800 letters", "* * *", "- a\n\n\n- b", "a | b\n--- | ---\n1 |"])
def test_odd_text_makes_a_file_too(kind, text):
    data = make.make(kind, text)
    if kind in ("docx", "xlsx", "pptx"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            [ElementTree.fromstring(z.read(n)) for n in z.namelist()]


@pytest.mark.parametrize("text,kind,ask", [
    ("make it a word file", "docx", ""), ("save this as excel", "xlsx", ""), ("in ppt please", "pptx", ""), ("convert it to csv", "csv", ""), ("download as word", "docx", ""), ("can you give it to me in excel", "xlsx", ""),
    ("make a powerpoint about the solar system", "pptx", "the solar system"), ("make a ppt on AI", "pptx", "AI"), ("write a leave letter for 2 days as a word document", "docx", "write a leave letter for 2 days"),
    ("give me a 7 day diet plan in excel", "xlsx", "give me a 7 day diet plan"), ("create an excel sheet with my monthly expenses", "xlsx", "my monthly expenses"),
    ("గణతంత్ర దినోత్సవం గురించి చిన్న వ్యాసం word file lo ivvu", "docx", "వ్యాసం"), ("idi word lo ivvu", "docx", ""), ("mera monthly budget excel me bana do", "xlsx", "mera monthly budget")])
def test_files_asked_for(text, kind, ask):
    w = make.wants(text)
    assert w["kind"] == kind and (ask in w["ask"] if ask else not w["ask"])


@pytest.mark.parametrize("text", ["word", "explain this word", "in other words", "what is excel", "how do i make a table in word", "write 5 words about dogs", "describe it in one word", "open word", "make a word cloud",
                                  "give me 3 ideas for a presentation", "give me a word", "how to add numbers in excel", "best excel course", "open powerpoint online", "write it in simple words", "say it in other words", "excel me sum kaise kare", "word lo table ela pettali", "what do slides mean"])
def test_not_a_file(text):
    assert not make.wants(text), make.wants(text)


def test_words_to_the_user_stay_out_of_the_file():
    t = make.only_the_text("Here is your letter:\n\nDear Sir,\n\nI am ill.\n\nYours,\nRavi\n\n---\n\nI assumed 2 days. Tell me if you want it shorter.")
    assert t == "Dear Sir,\n\nI am ill.\n\nYours,\nRavi"
    assert make.only_the_text("Sure, that works.") == "Sure, that works."


@pytest.mark.parametrize("text,name", [("# Leave letter: 2 days/ill", "Leave letter 2 days ill"), ("Subject: Leave for two days\n\nDear", "Leave for two days"), ("no heading", "Write"), ("", "Errand")])
def test_the_name(text, name):
    assert make.title(text, "Write" if text == "no heading" else "") == name


def model(core, *said):
    asked = []

    async def call(job, messages, **kw):
        asked.append(messages)
        t = said[min(len(asked), len(said)) - 1]
        await kw["on_text"](t)
        return Reply(text=t, model="m", provider="p")
    core.router.call = call
    return asked


async def say(core, text, chat=None):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


SLIDES = "# Solar System\n\nEight planets.\n\n## The Sun\n- It is a star.\n- It is hot.\n\n## Planets\n- There are eight."


async def test_a_ppt_is_written_and_can_be_downloaded(core):
    model(core, SLIDES)
    chat, m = await say(core, "make a ppt about the solar system")
    assert m["meta"]["file"] == {"kind": "pptx", "name": "Solar System.pptx"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787") as client:
        assert (await client.get(f"/api/files/{m['id']}/pptx")).status_code in (401, 403)  # not without the key of this computer
        client.cookies.set("errand", token(core.home))
        r, no, gone = [await client.get(f"/api/files/{i}") for i in (f"{m['id']}/pptx", f"{m['id']}/exe", "999999/docx")]
    assert r.status_code == 200 and "Solar%20System.pptx" in r.headers["content-disposition"]
    assert "It is a star." in files._office(r.content, "x")[1]
    assert no.status_code == gone.status_code == 400


async def test_the_answer_above_needs_no_model(core):
    asked = model(core, "Dear Sir,\n\nI am ill and need leave for two days, please.\n\nYours,\nRavi")
    chat, first = await say(core, "write a leave letter")
    n = len(asked)
    _, m = await say(core, "make it a word file", chat)
    assert len(asked) == n and m["meta"]["file"]["of"] == first["id"] and m["meta"]["file"]["kind"] == "docx"


async def test_a_change_makes_a_new_file(core):
    asked = model(core, SLIDES, SLIDES + "\n\n## Pluto\n- It is small.")
    chat, _ = await say(core, "make a ppt about the solar system")
    _, m = await say(core, "add a slide about pluto", chat)
    assert "Pluto" in m["content"] and m["meta"]["file"]["kind"] == "pptx" and "add a slide about pluto" in asked[-1][-2]["content"]


async def test_nothing_above_yet(core):
    asked = model(core, "x")
    _, m = await say(core, "save it as excel")
    assert not asked and "no answer above" in m["content"]


@pytest.mark.parametrize("text,yes", [("compare train and bus from hyderabad to vizag", True), ("best places to visit in kerala", True), ("difference between lic and term insurance", True), ("best budget phone under 15000", False), ("compare iphone 17 and s26", False),
                                      ("suggest best vacation places in 2026", False), ("search the web: best places in goa", False), ("best restaurants near me", False), ("gold vs silver price", False), ("book a train to vizag", False)])
def test_what_memory_can_settle(text, yes):
    assert settles(text) is yes


async def test_no_search_engine_answers(core, monkeypatch):
    asked = model(core, "| Point | Train | Bus |\n|---|---|---|\n| Comfort | more | less |\n\nThe train suits most people.")
    monkeypatch.setattr(core, "shut", lambda: True)
    chat, m = await say(core, "compare train and bus from hyderabad to vizag")
    assert "not checked today" in m["meta"]["chip"] and m["meta"]["tries"] == ["Search the web: compare train and bus from hyderabad to vizag"] and not m["meta"].get("run") and len(asked) == 1
    _, m = await say(core, "make it an excel file", chat)
    assert m["meta"]["file"]["kind"] == "xlsx" and len(asked) == 1


def test_the_same_point_twice_in_one_list():
    a, b = "- Kovalam: beach towns on the Arabian Sea with cliffs", "- Thrissur: temples and the colourful Pooram festival"
    assert no_repeats(f"Places:\n\n{a}\n{b}\n{a}\n\n{b}\n- Kochi") == f"Places:\n\n{a}\n{b}\n\n- Kochi"
    plan = "**Monday**\n- Warm up for 5 minutes with light jogging\n\n**Tuesday**\n- Warm up for 5 minutes with light jogging"
    assert no_repeats(plan) == plan and no_repeats(f"```\n{a}\n{a}\n```") == f"```\n{a}\n{a}\n```"


def test_the_look_inside_shows_what_the_file_holds():
    text = "# Bill\n\nFor **Ravi**.\n\n1. Rice\n\n## March\n| Item | Price | Code |\n|---|---|---|\n| Rice | ₹1,250 | 007 |\n| Oil | 5% | =A1 |\n\n## March\n| Item |\n|---|\n| x |"
    d = make.look("xlsx", text)["sheets"]
    book = zipfile.ZipFile(io.BytesIO(make.xlsx(text)))
    assert [s["name"] for s in d] == re.findall(r'<sheet name="([^"]+)"', book.read("xl/workbook.xml").decode()) and d[0]["rows"][1] == [["Rice", False], ["₹1,250", True], ["007", False]]
    first = book.read("xl/worksheets/sheet1.xml").decode()
    assert first.count("<v>") == sum(n for r in d[0]["rows"] for _, n in r) == 2 and [c for c, _ in d[0]["rows"][2]] == ["Oil", "5%", "=A1"]
    parts = make.look("docx", text)["parts"]
    assert [p["k"] for p in parts] == ["title", "p", "li", "h", "table", "h", "table"] and parts[1]["t"] == [["For ", ""], ["Ravi", "b"], [".", ""]]
