"""Percentages, and questions about this computer."""
import asyncio
import os
import time
from pathlib import Path

import httpx
import pytest

from errand import here, percent
from errand.app import create_app, token
from errand.core import Core
from errand.models.base import Reply


@pytest.mark.parametrize("text,want", [("what is 18% of 2500", "**450**"), ("gst on 1500 at 18%", "**270**. Together: **1,770**"), ("18% gst on ₹1500", "**₹270**"), ("1770 including 18% gst", "**1,500**"), ("remove 18% gst from 1770", "**1,500**"), ("20% off 999", "**799.2**"), ("discount 20% on rs 999", "**₹799.20**"),
                                       ("tip 10% on 850", "**85**. Together: 935"), ("45 out of 60 in percentage", "**75%**"), ("what percentage of 60 is 45", "**75%**"), ("45 is what percent of 60", "**75%**"), ("percentage increase from 40 to 50", "**25% more**"), ("percent change from 50 to 40", "**20% less**"),
                                       ("increase 500 by 10%", "**550**"), ("reduce 500 by 10%", "**450**"), ("5% of 2 lakh", "**10,000**"), ("12.5% of 80", "**10**"), ("33.33% of 0.3", "**0.1**"), ("gst on 1500", "At which rate?")])
def test_percent(text, want):
    assert want in percent.answer(percent.read(text))


@pytest.mark.parametrize("text", ["how did sales grow 18% in 2025", "what is 5% interest on 2 lakh for 3 years", "is 20% off 999 a good deal", "18% of people are left handed", "best phone under 20000 with 20% off", "0% emi on phones", "why is gst 18%", "20% of 0 people", "percent of 5 of 0", "on 2000"])
def test_no_percent(text):
    assert percent.read(text) is None


def test_and_the_next():
    q = percent.read("gst on 1500")
    q = percent.read("18%", q)
    assert "**270**" in percent.answer(q) and "**360**" in percent.answer(percent.read("and on 2000", q)) and "**75**" in percent.answer(percent.read("at 5%", q)) and percent.read("thanks", q) is None and percent.read("in 2025", q) is None


@pytest.mark.parametrize("text,do", [("battery level", "battery"), ("how much battery is left", "battery"), ("is my laptop charging", "battery"), ("how much storage is left", "disk"), ("disk space", "disk"), ("what is using my space", "big"), ("how much ram do i have", "ram"), ("find my resume on this computer", "find"),
                                     ("find budget pdf in my downloads", "find"), ("search my computer for passport", "find"), ("where is my aadhaar pdf", "find"), ("show my latest downloads", "new"), ("what did i download today", "new")])
def test_about_this_computer(text, do):
    assert here.read(text)["do"] == do


@pytest.mark.parametrize("text", ["best laptop with good battery life", "phone battery drains fast", "how much space is there between planets", "find my phone", "find me a hotel in goa", "where is my order", "find a good book", "my memory is bad", "how to free up space", "what is ram", "where is taj mahal", "find the pdf of ncert class 10", "find my photos on google drive"])
def test_about_something_else(text):
    assert here.read(text) is None


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "user"
    for i, p in enumerate(("Documents/My Resume 2026.txt", "Downloads/resume_old.pdf", "Downloads/budget.xlsx", "Documents/work/resumes/letter.txt", ".ssh/resume_key", "code/node_modules/resume.js", "Documents/presumed.txt", "Pictures/Screenshot 1.png")):
        (h / p).parent.mkdir(parents=True, exist_ok=True)
        (h / p).write_text(f"text {i}")
        os.utime(h / p, (time.time() - 1000 * (i + 1),) * 2)
    (tmp_path / "secret-resume.txt").write_text("not yours")
    (h / "resume-link.txt").symlink_to(tmp_path / "secret-resume.txt")
    monkeypatch.setattr(Path, "home", lambda: h)
    return h


def test_a_file_is_found_by_its_name(home):
    names = lambda t: [r["name"] for r in here.answer(here.read(t))[1]]
    assert names("find my resume on this computer") == ["My Resume 2026.txt", "resume_old.pdf", "presumed.txt"]  # whole words first, nothing hidden, no links to elsewhere
    assert names("find resume pdf in my downloads") == ["resume_old.pdf"] and names("find my screenshots on this computer") == ["Screenshot 1.png"] and names("show my latest downloads") == ["resume_old.pdf", "budget.xlsx"]
    assert "found no file with “zebra”" in here.answer(here.read("find zebra on my computer"))[0]
    assert "| Documents |" in here.answer({"do": "big"})[0]


async def test_a_found_file_goes_along_only_when_it_is_chosen(core, home):
    chat = core.send(None, "find my resume on this computer")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert m["meta"]["private"] and m["meta"]["found"][0]["name"] == "My Resume 2026.txt" and not core.db.all("SELECT * FROM attachments")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        r = (await h.post(f"/api/found/{m['id']}", json={"n": 0})).json()
        assert r["name"] == "My Resume 2026.txt" and core.db.one("SELECT text FROM attachments WHERE id=?", r["id"])["text"] == "text 0"
        for bad in ({"n": 9}, {"n": -1}, {"n": "0"}, {"n": True}, {}):
            assert (await h.post(f"/api/found/{m['id']}", json=bad)).status_code == 400
        (home / "Documents/My Resume 2026.txt").unlink()
        (home / "Documents/My Resume 2026.txt").symlink_to(home.parent / "secret-resume.txt")
        assert (await h.post(f"/api/found/{m['id']}", json={"n": 0})).status_code == 400  # it leads out of the folder now
    assert (home / "Downloads/resume_old.pdf").exists() and len(core.db.all("SELECT * FROM attachments")) == 1


@pytest.mark.parametrize("text,do", [("what's my ip", "ip"), ("my ip address", "ip"), ("how long has my computer been on", "up"), ("uptime", "up"), ("open my downloads folder", "open"), ("open the documents folder on my computer", "open")])
def test_more_about_this_computer(text, do):
    assert here.read(text)["do"] == do


@pytest.mark.parametrize("text", ["open my documents", "open youtube", "what is an ip address", "open the folder of photos on google drive", "how long is the movie", "ip rating of iphone"])
def test_not_about_this_computer(text):
    assert here.read(text) is None


async def test_a_folder_is_opened_and_nothing_else(core, home, monkeypatch, tmp_path):
    monkeypatch.setenv("ERRAND_OPENED", str(tmp_path / "opened"))
    chat = core.send(None, "open my downloads folder")
    await asyncio.wait_for(core.turns[chat], 20)
    assert "is open" in core.messages(chat)[-1]["content"]
    for _ in range(40):
        if (tmp_path / "opened").exists():
            break
        await asyncio.sleep(.05)
    assert (tmp_path / "opened").read_text() == f"{home}/Downloads\n"
    assert "can't open" in here.answer({"do": "open", "in": "Music"})[0]
    assert "**" in here.answer({"do": "up"})[0]


# ---- a question about a file that is not attached
@pytest.mark.parametrize("text,words,kind,place", [("summarise the budget file in my downloads", ["budget"], "", "Downloads"), ("read the latest pdf in my downloads", [], "pdf", "Downloads"), ("what does the lease agreement in my documents say about pets", ["lease", "agreement"], "", "Documents"),
                                                   ("translate the letter in my documents to hindi", ["letter"], "", "Documents"), ("what is the total of my budget sheet on my desktop", ["budget"], "", "Desktop")])
def test_a_question_about_a_file(text, words, kind, place):
    q = here.ask(text)
    assert (q["x"], q["kind"], q["in"]) == (words, kind, place)


@pytest.mark.parametrize("text", ["how many files are in my downloads", "what is in my downloads folder", "find budget in my downloads", "what is a pdf file", "open my resume", "is the sky blue", "what is using my space", "read https://a.test/x.pdf", "summarise this"])
def test_no_question_about_a_file(text):
    assert here.ask(text) is None


def test_whole_names_in_a_message(home):
    names = lambda t: [f["name"] for f in here.named(home, t.lower())]
    assert names("compare resume_old.pdf and My Resume 2026.txt") == ["resume_old.pdf", "My Resume 2026.txt"] and names("what is in xresume_old.pdf") == [] and names("read resume-link.txt") == [] and names("what is README.md") == []


def test_what_was_picked():
    two = [{"name": "a.pdf"}, {"name": "b.pdf"}]
    assert here.picked("yes please", two) == two[:1] and here.picked("yes", two, True) == two and here.picked("the second one", two) == two[1:] and here.picked("Read b.pdf", two) == two[1:] and here.picked("2", two) == two[1:]
    assert here.picked("what is the weather", two) == [] and here.picked("5", two) == [] and here.NO.match("no thanks") and not here.NO.match("no, the other one")


@pytest.fixture
async def asking(home, tmp_path):
    (home / "Documents/budget 2025.csv").write_text("Item,Amount\nRent,7000\nFood,5000\n")
    (home / "Downloads/budget 2026.csv").write_text("Item,Amount\nRent,8000\nFood,5000\n")
    (tmp_path / "errand").mkdir()
    core = Core(tmp_path / "errand")
    core.db.set("jobs", {j: {"provider": "nvidia", "model": "m"} for j in ("chat", "browse", "vision", "background")})
    core.seen = []

    async def call(job, msgs, **k):
        core.seen.append(str([m for m in msgs if not m.get("private")]))  # the router keeps the private ones here
        await k["on_text"]("It is 13,000.")
        return Reply(text="It is 13,000.", model="m", provider="nvidia")
    core.router.call = call

    async def say(text, chat=None):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat, core.messages(chat)[-1]
    yield core, say
    await core.close()


async def test_a_cloud_model_reads_a_file_only_after_a_yes(asking):
    core, say = asking
    chat, m = await say("what is the total in budget 2026.csv")
    assert "Shall I read it? NVIDIA gets what is in it then" in m["content"] and m["meta"]["tries"] == ["Yes, read it"] and not core.seen and not core.db.all("SELECT 1 FROM attachments")
    _, m = await say("Yes, read it", chat)
    assert m["content"] == "It is 13,000." and "8000" in core.seen[0] and "what is the total in budget 2026.csv" in core.seen[0] and m["meta"]["read"]
    await say("and the biggest item?", chat)
    assert "8000" in core.seen[1]


async def test_no_means_no(asking):
    core, say = asking
    chat, m = await say("summarise the budget file on this computer")
    assert "Which one shall I read?" in m["content"] and "Read budget 2025.csv" in m["meta"]["tries"]
    _, m = await say("no", chat)
    assert m["content"] == "All right, I did not open it." and not core.seen and not core.db.all("SELECT 1 FROM attachments")


async def test_a_model_on_this_computer_reads_it_at_once(asking):
    core, say = asking
    core.router.is_local = lambda pid: True
    _, m = await say("what is the total in budget 2026.csv")
    assert m["content"] == "It is 13,000." and "8000" in core.seen[0]


async def test_two_files_are_compared_without_a_model_or_a_question(asking):
    core, say = asking
    chat, m = await say("compare budget 2025.csv and budget 2026.csv")
    assert "1 thing changed** from budget 2025.csv to budget 2026.csv" in m["content"] and "Rent: Amount ~~7000~~ **8000**" in m["content"] and not core.seen
    assert "No model has seen these files." in m["content"] and not core.db.all("SELECT 1 FROM attachments")
    _, m = await say("which one is higher?", chat)  # a model has to read them for that, so the question comes first
    assert "Shall I read them? NVIDIA gets what is in them then" in m["content"] and not core.seen
    _, m = await say("yes", chat)
    assert m["content"] == "It is 13,000." and "7000" in core.seen[0] and "8000" in core.seen[0] and "which one is higher?" in core.seen[0]


async def test_after_a_comparison_other_things_are_answered_without_the_files(asking):
    core, say = asking
    chat, _ = await say("compare budget 2025.csv and budget 2026.csv")
    _, m = await say("write a haiku about rain", chat)
    assert m["content"] == "It is 13,000." and "7000" not in core.seen[0] and "8000" not in core.seen[0]


async def test_a_comparison_for_a_model_on_this_computer_keeps_the_files(asking):
    core, say = asking
    core.router.is_local = lambda pid: True
    chat, m = await say("compare budget 2025.csv and budget 2026.csv")
    assert "No model has seen" not in m["content"] and len(m["meta"]["read"]) == 2
    await say("which one is higher?", chat)
    assert "7000" in core.seen[0]


async def test_what_cannot_be_read_is_said(asking, home):
    core, say = asking
    chat, m = await say("summarise the resume_old.pdf")
    (home / "Downloads/resume_old.pdf").unlink()
    _, m = await say("yes", chat)
    assert "not there any more" in m["content"]
    _, m = await say("summarise the zebra file in my downloads")
    assert "found no file like that in Downloads" in m["content"] and not core.seen


async def test_a_scan_may_go_to_the_model_that_sees(asking, home):
    """The chat model is on this computer, the one for pictures is not: a PDF can turn out to be a scan, so the question comes first."""
    core, say = asking
    core.router.is_local = lambda pid: pid == "ollama"
    core.db.set("jobs", {"chat": {"provider": "ollama", "model": "m"}, "browse": {"provider": "ollama", "model": "m"}, "vision": {"provider": "nvidia", "model": "v"}, "background": {"provider": "ollama", "model": "m"}})
    _, m = await say("summarise the resume_old.pdf")
    assert "Shall I read it? NVIDIA gets what is in it then" in m["content"] and not core.seen
    _, m = await say("what is the total in budget 2026.csv")
    assert m["content"] == "It is 13,000."


@pytest.mark.parametrize("text,place,kind", [("find duplicate files in my downloads", "Downloads", ""), ("show duplicates", "", ""), ("do i have any duplicate photos", "", "picture"), ("are there duplicate files on this computer?", "", ""), ("find duplicate downloads", "Downloads", ""), ("find identical pdfs in my documents", "Documents", "pdf"), ("find duplicate files in my pictures", "Pictures", "")])
def test_asking_for_copies(text, place, kind):
    assert here.read(text) == {"do": "same", "in": place, "kind": kind}


@pytest.mark.parametrize("text", ["find duplicate rows in this table", "remove duplicates from this list: a, b, a", "delete duplicate files", "what are duplicate files", "find the same song online"])
def test_not_asking_for_copies(text):
    assert (here.read(text) or {}).get("do") != "same"


def test_copies_are_found_by_what_is_in_them(tmp_path):
    h = tmp_path / "u"
    put = lambda p, data, age: ((h / p).parent.mkdir(parents=True, exist_ok=True), (h / p).write_bytes(data), os.utime(h / p, (time.time() - age,) * 2))
    big = os.urandom(70000)
    put("Downloads/film.mp4", big + b"a" * 5000, 300), put("Downloads/film (1).mp4", big + b"a" * 5000, 100), put("Videos/holiday.mp4", big + b"a" * 5000, 200)
    put("Downloads/other.mp4", big + b"b" * 5000, 50)  # as long, and the same at the start
    put("Downloads/a.txt", b"hello" * 300, 10), put("Downloads/b.txt", b"hellO" * 300, 10), put(".hidden/film.mp4", big + b"a" * 5000, 1), put("Downloads/tiny1.txt", b"x", 1), put("Downloads/tiny2.txt", b"x", 1)
    os.link(h / "Downloads/other.mp4", h / "Downloads/other-link.mp4")
    before = sorted(str(p) for p in h.rglob("*"))
    groups, whole = here.same(h)
    assert whole and [[f["name"] for f in g] for g in groups] == [["film.mp4", "holiday.mp4", "film (1).mp4"]]
    said, files = here.answer({"do": "same", "in": "", "kind": ""}, h)
    assert "**2 copies** in your folders take up **150 KB**" in said and "copy: film (1).mp4, in Downloads" in said and "I changed nothing." in said and files == [] and sorted(str(p) for p in h.rglob("*")) == before
    assert "**1 copy** in Downloads takes up" in here.answer({"do": "same", "in": "Downloads", "kind": ""}, h)[0] and "no two files" in here.answer({"do": "same", "in": "", "kind": "pdf"}, h)[0]
    assert here.same(h, seconds=-1)[1] is False
