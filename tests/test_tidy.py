"""Sorting the Downloads folder: a plan, a yes, and undo. Always in a made-up home folder."""
import asyncio
import os
import time
from pathlib import Path

import pytest

from errand import here, tidy
from errand.core import Core

FILES = {"b.PDF": b"b", "a.pdf": b"a", "photo.jpg": b"p", "song.mp3": b"s", "notes.txt": b"n", "strange.xyz": b"x", "README": b"r", ".hidden.pdf": b"h", "PDFs/a.pdf": b"older a", "project/plan.pdf": b"mine", "film.mp4": b"f", "film.mp4.part": b"f"}


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "user"
    for name, data in FILES.items():
        (h / "Downloads" / name).parent.mkdir(parents=True, exist_ok=True)
        (h / "Downloads" / name).write_bytes(data)
        os.utime(h / "Downloads" / name, (time.time() - 4000,) * 2)
    (h / "Downloads/new.pdf").write_bytes(b"just now")
    (tmp_path / "secret.pdf").write_bytes(b"not yours")
    (h / "Downloads/link.pdf").symlink_to(tmp_path / "secret.pdf")
    monkeypatch.setattr(Path, "home", lambda: h)
    return h


def state(h):
    return {str(p.relative_to(h)): p.read_bytes() for p in h.rglob("*") if p.is_file() and not p.is_symlink()}


@pytest.mark.parametrize("text,place", [("sort my downloads", "Downloads"), ("please organise my downloads folder", "Downloads"), ("clean up my desktop", "Desktop"), ("tidy up the files in my downloads", "Downloads"), ("sort my downloads into folders", "Downloads"),
                                        ("sort this list", ""), ("clean my room", ""), ("sort my downloads by size", ""), ("delete my downloads", ""), ("how do i organise my downloads folder", "")])
def test_what_asks_for_it(text, place):
    assert tidy.asked(text) == place


def test_the_plan_leaves_out_what_is_not_loose_or_not_ready(home):
    assert tidy.plan(home, "Downloads") == [["photo.jpg", "Pictures"], ["a.pdf", "PDFs"], ["b.PDF", "PDFs"], ["notes.txt", "Documents"], ["song.mp3", "Music"]]
    assert tidy.plan(home, "Desktop") == []


def test_moved_and_back_again(home):
    before = state(home)
    done, failed = tidy.do(home, "Downloads", tidy.plan(home, "Downloads"))
    now = state(home)
    assert not failed and now["Downloads/PDFs/a.pdf"] == b"older a" and now["Downloads/PDFs/a (2).pdf"] == b"a" and "Downloads/a.pdf" not in now and sorted(now.values()) == sorted(before.values())
    assert tidy.undo(home, "Downloads", done) == (5, 0) and state(home) == before
    assert not (home / "Downloads/Music").exists() and (home / "Downloads/PDFs").is_dir()  # that one was there before


def test_nothing_is_replaced(home):
    done, _ = tidy.do(home, "Downloads", [["a.pdf", "PDFs"], ["gone.pdf", "PDFs"], ["../../secret.pdf", "PDFs"], ["photo.jpg", "../elsewhere"]])
    assert done == [["PDFs/a (2).pdf", "a.pdf"]]
    (home / "Downloads/a.pdf").write_bytes(b"a new one")
    assert tidy.undo(home, "Downloads", done) == (0, 1) and (home / "Downloads/a.pdf").read_bytes() == b"a new one" and (home / "Downloads/PDFs/a (2).pdf").read_bytes() == b"a"
    (home / "Downloads/Pictures").symlink_to(home)
    assert tidy.do(home, "Downloads", [["photo.jpg", "Pictures"]]) == ([], 1)


@pytest.fixture
async def talk(home, tmp_path):
    (tmp_path / "errand").mkdir()
    core = Core(tmp_path / "errand")

    async def call(*a, **k):
        raise AssertionError("no model gets to see file names")
    core.router.call = core.router.structured = call

    async def say(text, chat=None):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat, core.messages(chat)[-1]
    yield say
    await core.close()


async def test_only_a_yes_moves_anything(home, talk):
    before = state(home)
    chat, m = await talk("sort my downloads")
    assert "I would move **5 files** in Downloads" in m["content"] and "**PDFs**: 2 files (a.pdf, b.PDF)" in m["content"] and m["meta"]["private"] and state(home) == before
    _, m = await talk("no", chat)
    assert "stays where it is" in m["content"] and state(home) == before
    chat, _ = await talk("sort my downloads", chat)
    _, m = await talk("Yes, sort them", chat)
    assert "**5 files** in Downloads are in folders now." in m["content"] and (home / "Downloads/Music/song.mp3").exists()
    _, m = await talk("undo", chat)
    assert "**5 files** are back in Downloads" in m["content"] and state(home) == before
    _, m = await talk("sort my desktop", chat)
    assert "nothing to sort in Desktop" in m["content"]


# ---- copies, into the trash
@pytest.fixture
def copies(home):
    put = lambda p, data, age: ((home / p).parent.mkdir(parents=True, exist_ok=True), (home / p).write_bytes(data), os.utime(home / p, (time.time() - age,) * 2))
    one, two, three = b"1" * 5000, b"2" * 4000, b"3" * 3000
    put("Downloads/film.mkv", one, 900), put("Downloads/film (1).mkv", one, 800), put("Desktop/film.mkv", one, 700)
    put("Documents/lease.docx", two, 100), put("Downloads/lease.docx", two, 900)  # the one in Documents stays, although it is newer
    put("code/a/logo.bin", three, 900), put("code/b/logo.bin", three, 800), put("Downloads/tool/logo.bin", three, 700)  # these have their reasons
    return home


def test_only_loose_copies_may_go(copies):
    said, extra = here.copies({"do": "same", "in": "", "kind": ""}, copies)
    at = lambda p: str(copies / p)
    assert [(f["path"], f["keep"]) for f in extra] == [(at("Downloads/film (1).mkv"), at("Downloads/film.mkv")), (at("Desktop/film.mkv"), at("Downloads/film.mkv")), (at("Downloads/lease.docx"), at("Documents/lease.docx"))]
    assert "3 of the copies lie loose" in said and "I changed nothing." in said


def test_into_the_trash_and_back(copies):
    before = state(copies)
    extra = here.copies({"do": "same", "in": "", "kind": ""}, copies)[1]
    trash = copies / ".local/share/Trash"
    (trash / "files").mkdir(parents=True), (trash / "files/film.mkv").write_bytes(b"thrown away long ago")
    done, failed = tidy.trash(copies, extra)
    assert not failed and len(done) == 3 and (trash / "files/film.mkv").read_bytes() == b"thrown away long ago" and (trash / "files/film (2).mkv").exists()
    assert (copies / "Downloads/film.mkv").exists() and (copies / "Documents/lease.docx").exists() and not (copies / "Desktop/film.mkv").exists()
    assert "Path=" + str(copies / "Downloads/film%20%281%29.mkv") in (trash / "info/film (1).mkv.trashinfo").read_text()
    assert tidy.untrash(copies, done) == (3, 0) and {k: v for k, v in state(copies).items() if ".local" not in k} == before and not list((trash / "info").iterdir())


def test_what_changed_meanwhile_stays(copies):
    extra = here.copies({"do": "same", "in": "", "kind": ""}, copies)[1]
    (copies / "Downloads/film (1).mkv").write_bytes(b"now something else")
    (copies / "Documents/lease.docx").unlink()  # the one that was to stay is gone
    done, failed = tidy.trash(copies, extra)
    assert failed == 2 and [w for _, w in done] == [str(copies / "Desktop/film.mkv")] and (copies / "Downloads/lease.docx").exists() and (copies / "Downloads/film (1).mkv").exists()
    assert tidy.trash(copies, [{"path": str(copies.parent / "secret.pdf"), "keep": str(copies.parent / "secret.pdf"), "size": 1, "at": 1}]) == ([], 1)


async def test_copies_go_only_after_the_list_and_a_yes(copies, talk):
    before = state(copies)
    chat, m = await talk("find duplicate files on this computer")
    assert m["meta"]["tries"] == ["Put the copies in the trash"] and m["meta"]["private"]
    _, m = await talk("put the copies in the trash", chat)
    assert "I would put **3 copies** (14 KB) in the trash" in m["content"] and "stays: Documents › lease.docx" in m["content"] and state(copies) == before
    _, m = await talk("no", chat)
    assert "stays where it is" in m["content"] and state(copies) == before
    await talk("find duplicate files on this computer", chat), await talk("delete the duplicates", chat)
    _, m = await talk("Yes, put them in the trash", chat)
    assert "**3 copies** are in the trash. One file of each is still in its place." in m["content"] and not (copies / "Desktop/film.mkv").exists()
    _, m = await talk("undo", chat)
    assert "**3 copies** are back." in m["content"] and {k: v for k, v in state(copies).items() if ".local" not in k} == before
