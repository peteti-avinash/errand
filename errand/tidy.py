"""Sorting a full Downloads folder, and putting copies in the trash: a plan first, then a yes, and one word undoes it. Files are only moved. Nothing is deleted for good or replaced."""
import hashlib
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

_L = r"^\W*(?:(?:please|pls|can you|could you|will you|hey|ok|and|now|help me|i want you to)\b[\s,]*)*"
_ASK = re.compile(rf"{_L}(?:sort|organi[sz]e|tidy|clean|arrange|declutter)(?:\s+(?:up|out))?\s+(?:all\s+)?(?:the\s+)?(?:files\s+(?:in|on)\s+)?(?:my\s+|the\s+)?(?P<in>downloads?|desktop)(?:\s+(?:folder|files))?(?:\s+(?:up|out))?(?:\s+(?:by (?:type|kind)|into folders|please|pls))*\W*$", re.I)
UNDO = re.compile(r"^\W*(?:(?:please|pls|no|ok|actually)\b[\s,]*)*(?:undo(?:\s+(?:it|that|this|the sorting))?|(?:put|move|bring)\s+(?:them|it|everything|all|the files|all of them)\s+back)(?:\s+(?:please|pls|again))?\W*$", re.I)
KINDS = {"Pictures": "jpg jpeg png gif webp heic bmp svg tif tiff avif", "PDFs": "pdf", "Documents": "doc docx odt rtf txt md epub pages", "Spreadsheets": "xls xlsx ods csv tsv numbers", "Presentations": "ppt pptx odp key",
          "Videos": "mp4 mkv mov avi webm m4v 3gp", "Music": "mp3 m4a wav flac ogg opus aac", "Archives": "zip rar 7z tar gz bz2 xz tgz zst", "Programs": "deb rpm appimage exe msi dmg apk iso flatpakref run"}
_FOLDER = {e: k for k, v in KINDS.items() for e in v.split()}
FRESH = 300  # seconds: a file that changed just now may still be on its way


def asked(text: str) -> str:
    """"Downloads", "Desktop" or nothing."""
    m = _ASK.match(" ".join(text.split())) if len(text) < 120 else None
    return "" if not m else "Desktop" if m["in"].lower() == "desktop" else "Downloads"


def plan(home: Path, place: str) -> list[list[str]]:
    """[file name, folder] for everything that lies loose there. Folders, hidden files, links, unknown kinds and unfinished downloads stay where they are."""
    top, out = home / place, []
    if top.is_symlink() or not top.is_dir():
        return []
    with os.scandir(top) as it:
        for e in it:
            if e.name.startswith(".") or e.is_symlink() or not e.is_file(follow_symlinks=False):
                continue
            to = _FOLDER.get(e.name.rpartition(".")[2].lower()) if "." in e.name else None
            if to and time.time() - e.stat(follow_symlinks=False).st_mtime > FRESH and not any(os.path.exists(e.path + x) for x in (".part", ".crdownload")):
                out.append([e.name, to])
    return sorted(out, key=lambda m: (list(KINDS).index(m[1]), m[0].lower()))


def _tick(s: str) -> str:
    return re.sub(r"([\\`*_\[\]|<>~])", r"\\\1", s)


def shown(place: str, moves: list[list[str]]) -> str:
    if not moves:
        return f"There is nothing to sort in {place}. Loose files of a kind that I know go into folders. Folders, and files from the last five minutes, stay where they are."
    by: dict[str, list[str]] = {}
    for name, to in moves:
        by.setdefault(to, []).append(name)
    rows = [f"- **{to}**: {len(names)} file{'s' * (len(names) != 1)} ({', '.join(_tick(n) for n in names[:3])}{', …' if len(names) > 3 else ''})" for to, names in by.items()]
    return f"I would move **{len(moves)} file{'s' * (len(moves) != 1)}** in {place} into folders there:\n\n" + "\n".join(rows) + "\n\nNothing is deleted or replaced, and you can undo it. Shall I do that?"


def _move(a: Path, b: Path) -> bool:
    """Never over another file: a link is made at the new place, which fails if something is there, and then the old name goes."""
    try:
        os.link(a, b, follow_symlinks=False)
    except FileExistsError:
        return False
    except OSError:  # a disk without links, such as a USB stick
        if os.path.lexists(b):
            return False
        os.rename(a, b)
        return True
    os.unlink(a)
    return True


def _free(folder: Path, name: str) -> Path:
    stem, dot, end = name.rpartition(".")
    for n in range(1, 1000):
        p = folder / (name if n == 1 else f"{stem or end} ({n}){dot + end if stem else ''}")
        if not os.path.lexists(p):
            return p
    raise OSError("no free name")


def do(home: Path, place: str, moves: list[list[str]]) -> tuple[list[list[str]], int]:
    """([where it is now, where it was], how many could not be moved), both seen from the folder."""
    top, done, failed = home / place, [], 0
    for name, to in moves:
        a, folder = top / name, top / to
        try:
            if os.sep in name or to not in KINDS or top.is_symlink() or folder.is_symlink() or a.is_symlink() or not a.is_file():
                raise OSError("not there any more")
            folder.mkdir(exist_ok=True)
            b = _free(folder, name)
            if not _move(a, b):
                raise OSError("something is there")
            done.append([f"{to}/{b.name}", name])
        except OSError:
            failed += 1
    return done, failed


def undo(home: Path, place: str, done: list[list[str]]) -> tuple[int, int]:
    """(moved back, not possible). A folder that is empty then, goes too."""
    top, n, failed = home / place, 0, 0
    for now, was in done:
        a = top / now
        try:
            if a.is_symlink() or a.parent.is_symlink() or not a.is_file() or not _move(a, top / was):
                raise OSError("not there, or the old name is taken")
            n += 1
        except OSError:
            failed += 1
    for to in {now.split("/")[0] for now, _ in done}:
        try:
            (top / to).rmdir()  # only if nothing is in it
        except OSError:
            pass
    return n, failed


# ---- copies of a file, into the trash of the computer
TRASH = re.compile(r"^\W*(?:(?:please|pls|can you|could you|ok|yes|and|now)\b[\s,]*)*(?:(?:put|move|throw|send)\s+(?:(?:all|the|these|those|extra)\s+)*(?:copies|duplicates|duplicate files|them|extras)\s+(?:in|into|to)\s+(?:the\s+|my\s+)?(?:trash|bin|recycle bin|rubbish)|(?:delete|remove|trash|clean up|get rid of)\s+(?:(?:all|the|these|those|extra)\s+)*(?:copies|duplicates|duplicate files|them|extras))(?:\s+(?:please|pls|now))?\W*$", re.I)
YES = re.compile(r"^\W*yes,? (?:sort them|put (?:it|them) in the trash)\W*$", re.I)


def _bin(home: Path) -> Path | None:
    """The trash that the file manager shows. None: this system has another kind."""
    return home / ".Trash" if sys.platform == "darwin" else home / ".local/share/Trash/files" if os.name == "posix" else None


def would_go(home: Path, spare: list[dict]) -> str:
    short = lambda p: _tick(os.path.relpath(p, home).replace(os.sep, " › "))
    n, waste = len(spare), sum(f["size"] for f in spare)
    rows = [f"- {short(f['path'])}\n  - stays: {short(f['keep'])}" for f in spare[:40]]
    size = f"{waste / 1e9:.1f} GB" if waste >= 1e9 else f"{waste / 1e6:.1f} MB" if waste >= 1e6 else f"{waste / 1e3:.0f} KB"
    return f"I would put **{n} cop{'y' if n == 1 else 'ies'}** ({size}) in the trash:\n\n" + "\n".join(rows) + (f"\n- … and {n - 40} more, always with one file that stays" if n > 40 else "") + "\n\nYou can undo it, until you empty the trash. Shall I do that?"


def _content(p: Path) -> bytes:
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "blake2b").digest()


def trash(home: Path, spare: list[dict]) -> tuple[list[list[str]], int]:
    """([name in the trash, where it was], how many stay). Right before a copy goes, both files are compared again: something may have changed since the list was made."""
    folder, done, failed = _bin(home), [], 0
    if not folder:
        return [], len(spare)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = folder.parent / "info" if folder.name == "files" else None
    if info:
        info.mkdir(exist_ok=True, mode=0o700)
    for f in spare:
        a, keep = Path(f["path"]), Path(f["keep"])
        try:
            if a == keep or a.is_symlink() or keep.is_symlink() or not a.is_file() or not keep.is_file() or os.path.samefile(a, keep) or not a.resolve().is_relative_to(home.resolve()) or _content(a) != _content(keep):
                raise OSError("not a copy any more")
            for _ in range(20):
                b = _free(folder, a.name)
                if info and os.path.lexists(info / f"{b.name}.trashinfo"):
                    b = _free(folder, f"{time.time_ns()} {a.name}")
                if info:
                    with open(info / f"{b.name}.trashinfo", "x", encoding="utf-8") as t:
                        t.write(f"[Trash Info]\nPath={quote(str(a))}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
                try:
                    moved = _move(a, b)
                except OSError:
                    moved = None
                if moved:
                    done.append([b.name, str(a)])
                    break
                if info:
                    (info / f"{b.name}.trashinfo").unlink()
                if moved is None:
                    raise OSError("on another disk")
            else:
                raise OSError("no free name")
        except OSError:
            failed += 1
    return done, failed


def untrash(home: Path, done: list[list[str]]) -> tuple[int, int]:
    folder, n, failed = _bin(home), 0, 0
    for name, was in done:
        try:
            a, b = folder / name, Path(was)
            if a.is_symlink() or not a.is_file() or not b.parent.is_dir() or not _move(a, b):
                raise OSError("the trash was emptied, or the old name is taken")
            n += 1
            if folder.name == "files":
                (folder.parent / "info" / f"{name}.trashinfo").unlink(missing_ok=True)
        except OSError:
            failed += 1
    return n, failed
