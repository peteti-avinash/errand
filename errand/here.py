"""Questions about this computer: battery, storage, memory, and where a file is. Read here, never changed, and no model gets to see it.

Files are found by their name only, in the user's own folder. What is hidden (settings, keys, browser data) is left out."""
import hashlib
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

from . import tidy

_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|so|can you|could you|check|show(?: me)?|tell me|what(?:['’]?s| is)?|how(?:['’]?s| is)?|my|the|your)\b[\s,]*)*"
_ME = r"(?:\s+(?:on|of|in)\s+(?:this|my|the)\s+(?:computer|laptop|pc|system|machine|disk|drive|hard ?disk))?"
_PC = r"(?:computer|laptop|pc|system|machine)"
_BATTERY = re.compile(rf"{_L}(?:{_PC}(?:['’]s)?\s+)?battery(?:\s+(?:level|percentage|percent|status|life|left|charge))*(?:\s+(?:now|left))?{_ME}\W*$|{_L}(?:how much|much)\s+(?:battery|charge)(?:\s+(?:is|do i have|does (?:it|my {_PC}) have))?(?:\s+(?:left|remaining))?{_ME}\W*$|^\W*is\s+my\s+{_PC}\s+(?:charging|plugged in|on battery)\W*$", re.I)
_DISK = re.compile(rf"{_L}(?:how much|much)\s+(?:free\s+)?(?:storage|disk space|space|disk|room)\s*(?:is|do i have|have i)?\s*(?:left|free|available|remaining|used)?(?:\s+(?:left|free))?{_ME}\W*$|{_L}(?:(?:free|available|remaining)\s+)?(?:storage|disk space|disk usage|hard ?disk space)(?:\s+(?:left|free|available|status|usage))?{_ME}\W*$", re.I)
_BIG = re.compile(rf"^\W*(?:(?:please|and|so|show me|tell me|find)\b[\s,]*)*(?:what(?:['’]?s| is| takes)?\s+(?:using|eating|taking|filling|occupying)?\s*(?:up\s+)?(?:(?:all\s+)?(?:my|the|so much|most)\s+)*(?:of\s+my\s+)?(?:storage|disk space|space|disk)|(?:which|the|my)?\s*(?:biggest|largest)\s+(?:files|folders)|which\s+(?:files|folders)\s+(?:are\s+the\s+biggest|take(?:s)?\s+(?:up\s+)?the\s+most\s+space)){_ME}\W*$", re.I)
_RAM = re.compile(rf"{_L}(?:how much|much)?\s*(?:free\s+)?(?:ram|memory)\s*(?:is|do i have|does (?:it|my {_PC}|this {_PC}) have)?\s*(?:usage|left|free|available|used|in use)?{_ME}\W*$", re.I)
_UP = re.compile(rf"{_L}(?:how long\s+(?:has|is|was)\s+(?:(?:my|this|the)\s+)?(?:{_PC}|it)\s+(?:been\s+)?(?:on|running|up|awake)|uptime|(?:{_PC}\s+)?up ?time)(?:\s+(?:for|now|today|since (?:when|start(?:up)?|the last restart)))?\W*$|^\W*when did i (?:last )?(?:re)?start (?:my|this|the) {_PC}(?: last)?\W*$", re.I)
_IP = re.compile(rf"{_L}(?:local\s+|public\s+)?ip(?:\s*(?:address|v4))?(?:\s+(?:address\s+)?(?:of|on|for)\s+(?:my|this)\s+(?:{_PC}|network))?\W*$", re.I)
_OPEN = re.compile(rf"^\W*(?:(?:please|pls|can you|could you|hey|ok|and|now)\b[\s,]*)*(?:open|show|go to)\s+(?:me\s+)?(?:up\s+)?(?:my\s+|the\s+)?(?P<in>downloads?|documents|desktop|pictures|photos|videos|music|home)\s+(?:folder|directory)(?:\s+(?:on|of)\s+(?:my|this)\s+{_PC})?\W*$", re.I)
_ASK = r"^\W*(?:(?:please|pls|can you|could you|hey|ok|and|now|just)\b[\s,]*)*"
_SOUND = rf"(?:(?:the|my|this)\s+)?(?:(?:{_PC}|system|speaker|sound)(?:['’]s)?\s+)?(?:volume|sound(?: level)?|audio)(?:\s+level)?"
_VOL = [(re.compile(rf"{_ASK}(?:{rx})(?:\s+(?:a (?:bit|little)|please|now))*{_ME}\W*$", re.I), how) for rx, how in (
    (rf"(?:(?:set|put|turn|change|make|keep|bring|raise|increase|lower|reduce|decrease)\s+(?:up\s+|down\s+)?)?{_SOUND}\s*(?:up\s+|down\s+)?(?:to|at|=|:)?\s*(?P<n>\d{{1,3}})\s*(?:%|percent)?", "to"),
    (rf"(?:increase|raise|turn up|boost)\s+{_SOUND}(?:\s+by\s+(?P<n>\d{{1,2}})\s*(?:%|percent)?)?|(?:turn\s+)?{_SOUND}\s+up(?:\s+by\s+(?P<n2>\d{{1,2}})\s*(?:%|percent)?)?|make (?:it|the sound|the volume) louder", "up"),
    (rf"(?:decrease|lower|reduce|turn down)\s+{_SOUND}(?:\s+by\s+(?P<n>\d{{1,2}})\s*(?:%|percent)?)?|(?:turn\s+)?{_SOUND}\s+down(?:\s+by\s+(?P<n2>\d{{1,2}})\s*(?:%|percent)?)?|make (?:it|the sound|the volume) quieter", "down"),
    (rf"(?:(?:set|put|turn)\s+)?{_SOUND}\s+(?:to\s+|at\s+)?(?:max(?:imum)?|full)|(?:max(?:imum)?|full)\s+volume", "max"),
    (rf"unmute(?:\s+(?:{_SOUND}|(?:my |the |this )?{_PC}|it))?|(?:turn|switch)\s+(?:on\s+{_SOUND}|{_SOUND}\s+(?:back\s+)?on)", "loud"),
    (rf"mute(?:\s+(?:{_SOUND}|(?:my |the |this )?{_PC}|it))?|(?:turn|switch)\s+(?:off\s+{_SOUND}|{_SOUND}\s+off)", "mute"),
    (rf"(?:what(?:['’]?s| is)\s+{_SOUND}(?:\s+(?:at|set to))?|how loud is (?:it|{_SOUND}|(?:my |the |this )?{_PC})|(?:current\s+)?volume level)", "ask"))]
_LIGHT = r"(?:(?:the|my|this)\s+)?(?:(?:screen|display|monitor|laptop|computer|pc)(?:['’]s)?\s+)?(?:screen\s+)?brightness(?:\s+(?:level|of (?:the|my) (?:screen|display|laptop)))?"
_BRIGHT = [(re.compile(rf"{_ASK}(?:{rx})(?:\s+(?:a (?:bit|little)|please|now))*{_ME}\W*$", re.I), how) for rx, how in (
    (rf"(?:(?:set|put|turn|change|make|keep|bring|raise|increase|lower|reduce|decrease)\s+(?:up\s+|down\s+)?)?{_LIGHT}\s*(?:up\s+|down\s+)?(?:to|at|=|:)?\s*(?P<n>\d{{1,3}})\s*(?:%|percent)?", "to"),
    (rf"(?:increase|raise|turn up|boost)\s+{_LIGHT}(?:\s+by\s+(?P<n>\d{{1,2}})\s*(?:%|percent)?)?|(?:turn\s+)?{_LIGHT}\s+up|make (?:the|my) (?:screen|display) brighter", "up"),
    (rf"(?:decrease|lower|reduce|turn down|dim)\s+{_LIGHT}(?:\s+by\s+(?P<n>\d{{1,2}})\s*(?:%|percent)?)?|(?:turn\s+)?{_LIGHT}\s+down|make (?:the|my) (?:screen|display) (?:darker|dimmer)|dim (?:the|my) (?:screen|display)", "down"),
    (rf"(?:(?:set|put|turn)\s+)?{_LIGHT}\s+(?:to\s+|at\s+)?(?:max(?:imum)?|full)|(?:max(?:imum)?|full)\s+brightness", "max"),
    (rf"what(?:['’]?s| is)\s+(?:the|my)\s+(?:screen |current )?brightness(?:\s+(?:at|set to|level))?|(?:screen|current) brightness", "ask"))]
_LOCK = re.compile(rf"{_ASK}lock\s+(?:(?:my|the|this)\s+)?(?:{_PC}|screen)(?:\s+(?:screen|now|please))*\W*$", re.I)
_PLACES = {"downloads": "Downloads", "download": "Downloads", "documents": "Documents", "desktop": "Desktop", "pictures": "Pictures", "photos": "Pictures", "videos": "Videos", "music": "Music"}
_IN = rf"(?:on\s+(?:this|my|the)\s+{_PC}|in\s+(?:my\s+|the\s+)?(?P<in>downloads?|documents|desktop|pictures|photos|videos|music)(?:\s+folder)?|on\s+my\s+(?P<in2>desktop)|(?:in|from)\s+my\s+(?:files|folders|home folder))"
_KIND = {"pdf": (".pdf",), "word": (".docx", ".doc", ".odt"), "excel": (".xlsx", ".xls", ".ods", ".csv"), "spreadsheet": (".xlsx", ".xls", ".ods", ".csv"), "powerpoint": (".pptx", ".ppt", ".odp"), "ppt": (".pptx", ".ppt", ".odp"), "presentation": (".pptx", ".ppt", ".odp"), "photo": (".jpg", ".jpeg", ".png", ".heic", ".webp"),
         "picture": (".jpg", ".jpeg", ".png", ".heic", ".webp"), "image": (".jpg", ".jpeg", ".png", ".heic", ".webp"), "screenshot": (".png", ".jpg"), "video": (".mp4", ".mkv", ".mov", ".webm", ".avi"), "song": (".mp3", ".m4a", ".flac", ".wav", ".ogg"), "zip": (".zip", ".rar", ".7z", ".tar", ".gz", ".xz")}
_FILE = r"(?:files?|documents?|folders?|" + "|".join(f"{k}s?" for k in _KIND) + r")"
_FIND = [re.compile(rf"^\W*(?:(?:please|pls|can you|could you|hey|and)\b[\s,]*)*(?:find|search(?: for)?|locate|look for|show(?: me)?|where(?:['’]?s| is| are)|do i have)\s+(?:(?:me|my|the|a|an|any|all|some)\s+)*(?P<x>.{{2,80}}?)\s+{_IN}\W*$", re.I),
         re.compile(rf"^\W*(?:(?:please|can you|could you)\b[\s,]*)*search\s+(?:(?:this|my)\s+{_PC}|my\s+(?:files|folders|(?P<in>downloads|documents|desktop|pictures|videos)))\s+for\s+(?:(?:my|the|a|an|any)\s+)*(?P<x>.{{2,80}}?)\W*$", re.I),
         re.compile(rf"^\W*(?:(?:please|can you|could you|hey)\b[\s,]*)*(?:find|locate|where(?:['’]?s| is| are))\s+my\s+(?P<x>[\w .&'-]{{2,60}}?\s+{_FILE})(?P<in>)\W*$", re.I)]
_NEW = re.compile(r"^\W*(?:(?:please|can you|show(?: me)?|open|list|find|see|what(?:['’]?s| is| are)|what did i)\b[\s,]*)*(?:(?:my|the)\s+)?(?:(?:last|latest|recent|newest|new)\s+(?:\d+\s+)?(?:downloads?|downloaded files?|files?)(?:\s+(?:in|from)\s+(?:my\s+)?(?:downloads)(?:\s+folder)?)?|(?:download(?:ed)?)\s+(?:today|recently|last|yesterday|this week))\W*$", re.I)
_SAME = re.compile(rf"^\W*(?:(?:please|pls|can you|could you|hey|and|find|show|list|search|look|check|are|is|do i have|there|me|for|my|the|any|all|what|which)\b[\s,]*)*(?:(?:duplicated?|double|same|identical|repeated)\s+(?:files?|photos?|pictures?|images?|videos?|songs?|pdfs?|documents?|downloads?|copies)|duplicates|copies of (?:the )?(?:same )?files)(?:\s+(?:do i have|are there|i have))?(?:\s+{_IN})?\W*$", re.I)
_SKIP = {"node_modules", "__pycache__", "venv", "env", "site-packages", "snap", "go", "lost+found", "$RECYCLE.BIN", "AppData", "Library"}
_WEAK = {"file", "files", "document", "documents", "folder", "folders", "pdf", "pdfs", "the", "my", "a", "an", "of", "for", "named", "called", "with", "name", "in", "and", "doc", "old", "latest", "last", "recent", *_KIND, *(k + "s" for k in _KIND)}


def read(text: str) -> dict | None:
    t = " ".join(text.split())
    if len(t) > 140 or re.search(r"https?://|\b(?:online|website|amazon|google drive|gmail|phone|buy|price|best|used laptop|for sale)\b", t, re.I):
        return None
    if re.fullmatch(r"\W*what(?:['’]?s| is)\s+(?:a\s+|the\s+)?(?:battery|ram|memory|storage|disk space|disk usage)\W*", t, re.I):
        return None  # that asks for the meaning
    for do, rx in (("battery", _BATTERY), ("big", _BIG), ("disk", _DISK), ("ram", _RAM), ("new", _NEW), ("up", _UP), ("ip", _IP)):
        if rx.match(t):
            return {"do": do}
    for rx, how in _VOL:
        if (m := rx.match(t)) and not (how == "ask" and re.fullmatch(r"\W*what(?:['’]?s| is)\s+(?:sound|audio|volume)\W*", t, re.I)):
            g = m.groupdict()
            return {"do": "volume", "how": how, "n": int(g.get("n") or g.get("n2") or 0)}
    if _LOCK.match(t):
        return {"do": "lock"}
    for rx, how in _BRIGHT:
        if m := rx.match(t):
            return {"do": "light", "how": how, "n": int(m.groupdict().get("n") or 0)}
    if (m := _SAME.match(t)) and not re.fullmatch(r"\W*what(?:['’]?s| is| are)\s+(?:the\s+)?\w+\s+\w+\W*", t, re.I):  # that asks for the meaning
        place = (m["in"] or m["in2"] or ("downloads" if re.search(r"\bdownloads?\b", t, re.I) else "")).lower()
        kind = next((k for k in _KIND if re.search(rf"\b{k}s?\b", t[:m.start("in") if m["in"] else len(t)], re.I) and k not in ("document",)), "")
        return {"do": "same", "in": _PLACES.get(place, ""), "kind": "picture" if re.search(r"\bphotos?\s", f"{t} ", re.I) and not m["in"] else kind}
    if m := _OPEN.match(t):
        return {"do": "open", "in": _PLACES.get(m["in"].lower(), "")}
    for rx in _FIND:
        if m := rx.match(t):
            g = m.groupdict()
            x = m["x"].strip(" .'\"“”")
            kind = next((k for k in _KIND if re.search(rf"\b{k}s?\b", x, re.I)), "")
            words = [w for w in re.findall(r"[^\W_]+", x.lower()) if w not in _WEAK]
            if not words and not kind:
                return None
            words = words or (["screenshot"] if kind == "screenshot" else [])
            return {"do": "find", "x": words, "kind": kind, "in": _PLACES.get((g.get("in") or g.get("in2") or "").lower(), "")}
    return None


# ---- a question about a file that lies on this computer: "what is the total in budget.xlsx", "summarise the latest pdf in my downloads"
_ENDS = r"(?:pdf|docx?|odt|xlsx?|ods|csv|tsv|pptx?|txt|md|jpe?g|png|webp|heic)"
_ABOUT = re.compile(r"^\W*(?:(?:please|pls|can you|could you|will you|hey|ok|and|now|so|i want you to|help me)\b[\s,]*)*(?:summari[sz]e|sum up|read|explain|translate|analy[sz]e|check|compare|proofread|what|how much|how many|which|who|when|list|give me|tell me|extract|add up|does|do|is|are|quiz me)\b", re.I)
_LAST = re.compile(r"^(?:.*\b(?:my|the|in|of|from|between|read|summari[sz]e|sum up|explain|translate|analy[sz]e|check|compare|proofread)\s+)(?P<x>.{2,60}?)(?:\s+(?:says?|mentions?|contains?|have|has|about)\b.*)?$", re.I)


def ask(text: str) -> dict | None:
    """{x, kind, in, sure}: the file that is meant, if the message is a question about one. sure: it is called a file, so "I found none" is an answer."""
    t = " ".join(text.split())
    if len(t) > 300 or not _ABOUT.match(t) or re.search(r"https?://|\bwww\.", t, re.I) or read(t):
        return None
    if re.search(rf"[\w)]\.{_ENDS}\b", t, re.I):
        return {"do": "ask", "named": t.lower(), "x": [], "kind": "", "in": "", "sure": False}
    at = re.search(rf"\s+{_IN}(?=\W*$|\s)", t, re.I)
    if not at or not (m := _LAST.match(t[:at.start()])) or re.match(r"(?:files?|folders?|things|stuff|everything)\b", m["x"], re.I):
        return None
    x, g = m["x"].strip(" .'\"“”"), at.groupdict()
    kind = next((k for k in _KIND if re.search(rf"\b{k}s?\b", x, re.I)), "")
    words = [w for w in re.findall(r"[^\W_]+", x.lower()) if w not in _WEAK and w not in ("newest", "is", "are", "this", "that", "new", "sheet", "copy")]
    if not words and not kind:
        return None
    return {"do": "ask", "x": words, "kind": kind, "in": _PLACES.get((g.get("in") or g.get("in2") or "").lower(), ""), "sure": bool(re.search(rf"\b{_FILE}\b", x, re.I))}


def named(home: Path, text: str) -> list[dict]:
    """The files whose whole name stands in the text, one for each name: the newest."""
    got: dict[str, dict] = {}
    for e in walk(home):
        name = e.name.lower()
        if re.search(rf"\.{_ENDS}$", name) and re.search(rf"(?<![\w-]){re.escape(name)}(?!\w)", text):
            s = e.stat(follow_symlinks=False)
            if name not in got or s.st_mtime > got[name]["at"]:
                got[name] = {"path": e.path, "name": e.name, "size": s.st_size, "at": s.st_mtime}
    return [f for n, f in sorted(got.items(), key=lambda p: text.index(p[0])) if not any(n != o and n in o for o in got)][:4]


_NTH = {"first": 0, "1st": 0, "one": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3}


NO = re.compile(r"^\W*(?:(?:no|nope|nah|don['’]?t|do not|never ?mind|leave it|cancel|stop|not now|thanks|thank you|please|read (?:it|them)|nahi|vaddu|vaddhu)\b[\s,.!]*)+$", re.I)


def picked(text: str, found: list[dict], together: bool = False) -> list[dict]:
    """The files that a yes, a name or "the second one" means."""
    t = " ".join(text.lower().split()).strip(" .!?")
    yes = re.fullmatch(r"(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure|please|pls|do it|go ahead|read (?:it|them|both)|both|all|haan|ha|avunu|sare)\b[\s,.]*)+", t)
    if yes:
        return found if together else found[:1]
    if len(t) > 160:
        return []
    if hit := [f for f in found if f["name"].lower() in t]:
        return hit[:1] if not together else hit
    if m := re.fullmatch(r"(?:(?:yes|ok|read|take|use|the|number|no\.?)\s+)*(\d|first|second|third|fourth|1st|2nd|3rd|4th)(?:\s+(?:one|file))?", t):
        n = int(m[1]) - 1 if m[1].isdigit() else _NTH[m[1]]
        return [found[n]] if 0 <= n < len(found) else []
    return []


_THEM = re.compile(r"\b(?:they|them|it|its|these|those|both|one|ones|files?|(?:the )?(?:first|second|old(?:er)?|new(?:er)?)|total|changes?|differences?|more|higher|lower|why|which|summar\w+)\b", re.I)


def more(text: str, reads: dict) -> dict | None:
    """Another question about files that only the program has looked at so far."""
    if not reads.get("more") or len(text) > 300 or not (_THEM.search(text) or any(f["name"].lower() in text.lower() for f in reads["found"])) or read(text):
        return None
    return {"do": "ask", "named": "", "again": reads["found"], "x": [], "kind": "", "in": "", "sure": True}


def size(n: float) -> str:
    for u in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1000 or u == "TB":
            return f"{n:.0f} {u}" if u in ("bytes", "KB") or n >= 100 else f"{n:.1f} {u}"
        n /= 1000
    return ""


def walk(home: Path, inside: str = "", seconds: float = 6, most: int = 400_000):
    """Every file of the user, without hidden folders, links to elsewhere and the innards of programs."""
    end, n, todo = time.monotonic() + seconds, 0, [home / inside if inside else home]
    while todo:
        try:
            with os.scandir(todo.pop(0)) as it:
                for e in it:
                    n += 1
                    if n > most or time.monotonic() > end:
                        return
                    if e.name.startswith(".") or e.is_symlink():
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if e.name not in _SKIP and not e.name.startswith("_") and "cache" not in e.name.lower():
                            todo.append(Path(e.path))
                    elif e.is_file(follow_symlinks=False):
                        yield e
        except OSError:
            continue


_CODE = re.compile(r"\.(?:py|pyc|js|jsx|ts|tsx|mjs|go|rs|c|h|cc|cpp|hpp|java|kt|rb|php|sh|css|scss|map|lock|o|so|class|log|out|toml|ya?ml|json|sum|mod|patch|diff|snap|test)$", re.I)


def find(home: Path, q: dict, most: int = 10) -> list[dict]:
    """By name: every word has to be in the name or in the folder it lies in, the name counts more, and newer files come first."""
    ends, got = _KIND.get(q.get("kind", ""), ()), []
    for e in walk(home, q.get("in", "")):
        name = e.name.lower()
        if ends and not name.endswith(ends):
            continue
        where = os.path.dirname(e.path)[len(str(home)):].lower()
        hits = [2 if w in name else 1 if w in where else 0 for w in q["x"]]
        if q["x"] and (not all(hits) or 2 not in hits):
            continue
        s = e.stat(follow_symlinks=False)
        exact = all(re.search(rf"(?<![^\W_]){re.escape(w)}(?![^\W\d_])", name) for w in q["x"])
        got.append((exact, sum(hits), s.st_mtime, {"path": e.path, "name": e.name, "size": s.st_size, "at": s.st_mtime}))
    if not ends and any(not _CODE.search(g[3]["name"]) for g in got):  # "find my resume" is a document, and not resume.go in a program
        got = [g for g in got if not _CODE.search(g[3]["name"])]
    got.sort(key=lambda g: g[:3], reverse=True)
    return [g[3] for g in got[:most]]


def newest(home: Path, inside: str = "Downloads", most: int = 10) -> list[dict]:
    got = [(s.st_mtime, {"path": e.path, "name": e.name, "size": s.st_size, "at": s.st_mtime}) for e in walk(home, inside, 3) if (s := e.stat(follow_symlinks=False))]
    return [g[1] for g in sorted(got, key=lambda g: -g[0])[:most]]


def biggest(home: Path, most: int = 8) -> tuple[list[tuple[str, int]], list[dict]]:
    """(folders of the first level, single files)"""
    by, files = {}, []
    for e in walk(home, seconds=8):
        s = e.stat(follow_symlinks=False)
        n = s.st_blocks * 512 if hasattr(s, "st_blocks") else s.st_size
        rest = e.path[len(str(home)) + 1:]
        top = rest.split(os.sep)[0] if os.sep in rest else "(loose files)"
        by[top] = by.get(top, 0) + n
        if s.st_size > 50_000_000:
            files.append({"path": e.path, "name": e.name, "size": s.st_size, "at": s.st_mtime})
    return sorted(by.items(), key=lambda p: -p[1])[:most], sorted(files, key=lambda f: -f["size"])[:most]


def _sum_of(path: str, most: int = 0) -> bytes:
    h = hashlib.blake2b(digest_size=20)
    with open(path, "rb") as f:
        if most:
            h.update(f.read(most))
        else:
            while part := f.read(1 << 20):
                h.update(part)
    return h.digest()


def same(home: Path, inside: str = "", kind: str = "", seconds: float = 20) -> tuple[list[list[dict]], bool]:
    """Files with exactly the same content, whatever their names are: [the oldest, its copies ...], the ones that waste most first. False: there was no time to look at all of them."""
    end, sizes, ends = time.monotonic() + seconds, {}, _KIND.get(kind, ())
    for e in walk(home, inside):
        s = e.stat(follow_symlinks=False)
        if s.st_size > 1000 and (not ends or e.name.lower().endswith(ends)):
            sizes.setdefault(s.st_size, {}).setdefault((s.st_dev, s.st_ino), {"path": e.path, "name": e.name, "size": s.st_size, "at": s.st_mtime})  # two names of one file take no more space
    got, whole = [], True
    for n in sorted((n for n, g in sizes.items() if len(g) > 1), reverse=True):
        groups = [list(sizes[n].values())]
        for most in (65536, 0) if n > 65536 else (0,):  # the beginning tells most of them apart
            new = []
            for g in groups:
                by: dict[bytes, list[dict]] = {}
                for f in g:
                    if time.monotonic() > end:
                        whole = False
                        break
                    try:
                        by.setdefault(_sum_of(f["path"], most), []).append(f)
                    except OSError:
                        continue
                new += [v for v in by.values() if len(v) > 1] if whole else []
            groups = new
        got += [sorted(g, key=lambda f: (f["at"], len(f["name"]))) for g in groups]
        if not whole:
            break
    return sorted(got, key=lambda g: -g[0]["size"] * (len(g) - 1)), whole


def spare(groups: list[list[dict]], home: Path) -> list[dict]:
    """The copies that may go: only those that lie loose in Downloads or on the Desktop, or where "sort my downloads" put them. One in a project, a backup or an unpacked program has its reason. One file of each group always stays."""
    loose = {str(home / a) for a in ("Downloads", "Desktop")} | {str(home / a / k) for a in ("Downloads", "Desktop") for k in tidy.KINDS}
    out = []
    for g in groups:
        can = [f for f in g if os.path.dirname(f["path"]) in loose]
        stay = next((f for f in g if f not in can), g[0])
        out += [{"path": f["path"], "keep": stay["path"], "size": f["size"], "at": f["at"]} for f in can if f is not stay]
    return out


def copies(q: dict, home: Path) -> tuple[str, list[dict]]:
    """(the files that are there more than once, those of them that may go into the trash)"""
    groups, whole = same(home, q["in"], q["kind"])
    place = f"in {q['in']}" if q["in"] else "in your folders"
    late = "" if whole else " There was no time to compare all of them, so the largest came first."
    if not groups:
        return f"I found no two files with the same content {place}.{late}", []
    tick = lambda s: re.sub(r"([\\`*_\[\]|<>])", r"\\\1", s)
    n, waste = sum(len(g) - 1 for g in groups), sum(g[0]["size"] * (len(g) - 1) for g in groups)
    extra = spare(groups, home)
    rows = [f"- **{tick(g[0]['name'])}** ({size(g[0]['size'])}), in {tick(_where(g[0]['path'], home))}\n" + "\n".join(f"  - copy: {tick(f['name'])}, in {tick(_where(f['path'], home))}" for f in g[1:6]) + (f"\n  - and {len(g) - 6} more" if len(g) > 6 else "") for g in groups[:12]]
    return (f"**{n} cop{'y' if n == 1 else 'ies'}** {place} take{'s' * (n == 1)} up **{size(waste)}**. The content is exactly the same, and the oldest one stands first.\n\n" + "\n".join(rows)
            + (f"\n\n… and {len(groups) - 12} more files with copies." if len(groups) > 12 else "") + f"\n\nI changed nothing.{late}" + (f" {len(extra)} of the copies lie{'s' * (len(extra) == 1)} loose in Downloads or on the Desktop. I can put {'it' if len(extra) == 1 else 'them'} in the trash if you want." if extra else "")), extra


def _battery(root: Path = Path("/sys/class/power_supply")) -> str:
    try:
        for b in sorted(root.glob("BAT*")):
            n, how = int((b / "capacity").read_text()), (b / "status").read_text().strip().lower()
            return f"The battery is at **{n}%**" + {"charging": " and charging.", "discharging": ". The computer runs on battery now.", "full": " and full.", "not charging": ". It is plugged in and holds this level."}.get(how, ".")
    except (OSError, ValueError):
        pass
    return "I can't read a battery on this computer."


def _light(how: str, n: int, root: Path = Path("/sys/class/backlight")) -> str:
    """The brightness of the built-in screen. The system's own login service sets it, so that no administrator rights are needed."""
    try:
        lamp = sorted(root.iterdir())[0]
        most, now = (int((lamp / x).read_text()) for x in ("max_brightness", "brightness"))
        was = round(100 * now / most)
    except (OSError, ValueError, IndexError, ZeroDivisionError):
        return "I can't change the brightness of this screen. Its own buttons, or the brightness keys, still work."
    if how == "ask":
        return f"The brightness is at **{was}%**."
    to = max(5, min(100, {"to": n, "max": 100, "up": was + (n or 15), "down": was - (n or 15)}[how]))  # never quite dark: nobody would find the way back
    try:
        subprocess.run([shutil.which("busctl") or "busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto", "org.freedesktop.login1.Session", "SetBrightness", "ssu", "backlight", lamp.name, str(round(most * to / 100))], capture_output=True, timeout=4, check=True)
    except (OSError, subprocess.SubprocessError):
        return "I could not change the brightness. The brightness keys still work."
    return f"The brightness is at **{to}%** now" + (f". It was {was}%." if to != was else ", as before.") + (" 5% is the least I set, so that you can still see something." if how != "max" and n < 5 and to == 5 and how == "to" else "")


def _volume(how: str, n: int) -> str:
    """The sound level of this computer, through pactl (PipeWire or PulseAudio)."""
    exe, sink = shutil.which("pactl"), "@DEFAULT_SINK@"

    def run(*a: str) -> str:
        return subprocess.run([exe, *a], capture_output=True, text=True, timeout=4, check=True, env={**os.environ, "LC_ALL": "C"}).stdout
    if not exe:
        return "I can't change the volume on this computer. Its volume keys still work."
    try:
        was = max((int(x) for x in re.findall(r"(\d+)%", run("get-sink-volume", sink))), default=0)
        off = "yes" in run("get-sink-mute", sink)
        if how == "ask":
            return f"The volume is at **{was}%**" + (", and the sound is off." if off else ".")
        if how in ("mute", "loud"):
            run("set-sink-mute", sink, "1" if how == "mute" else "0")
            return "The sound is **off**. Say “unmute” to turn it on again." if how == "mute" else f"The sound is **on**, at {was}%."
        to = max(0, min(100, {"to": n, "max": 100, "up": was + (n or 10), "down": was - (n or 10)}[how]))
        run("set-sink-volume", sink, f"{to}%")
        if off and to and how != "down":
            run("set-sink-mute", sink, "0")
        return f"The volume is at **{to}%** now" + (f". It was {was}%." if to != was else ", as before.") + (" 100% is the most I set." if how == "to" and n > 100 else "")
    except (OSError, subprocess.SubprocessError):
        return "I could not reach the sound of this computer. Its volume keys still work."


def _where(path: str, home: Path) -> str:
    d = os.path.dirname(path)[len(str(home)) + 1:]
    return d.replace(os.sep, " › ") if d else "home folder"


def lines(rows: list[dict], home: Path) -> str:
    tick = lambda s: re.sub(r"([\\`*_\[\]|<>])", r"\\\1", s)
    return "\n".join(f"{i}. **{tick(r['name'])}**, {size(r['size'])}, {time.strftime('%-d %b %Y', time.localtime(r['at'])) if os.name != 'nt' else time.strftime('%d %b %Y', time.localtime(r['at']))}, in {tick(_where(r['path'], home))}" for i, r in enumerate(rows, 1))


def answer(q: dict, home: Path | None = None) -> tuple[str, list[dict]]:
    """(what to say, the files in it)"""
    home, do = home or Path.home(), q["do"]
    if do == "battery":
        return _battery(), []
    if do == "light":
        return _light(q["how"], q["n"]), []
    if do == "lock":
        try:
            subprocess.run([shutil.which("loginctl") or "loginctl", "lock-session"], capture_output=True, timeout=4, check=True)
            return "The screen is locked.", []
        except (OSError, subprocess.SubprocessError):
            return "I could not lock the screen of this computer. On most keyboards Super (or Windows) and L does it.", []
    if do == "volume":
        return _volume(q["how"], q["n"]), []
    if do == "up":
        try:
            s = int(float(Path("/proc/uptime").read_text().split()[0]))
        except (OSError, ValueError, IndexError):
            return "I can't read that on this computer.", []
        d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
        long = [f"{n} {w}{'s' * (n != 1)}" for n, w in ((d, "day"), (h, "hour"), (m, "minute")) if n][:2]
        return f"This computer has been on for **{' and '.join(long) or 'less than a minute'}**, since {time.strftime('%A at %H:%M', time.localtime(time.time() - s))}." + (" A restart now and then helps when it gets slow." if d >= 7 else ""), []
    if do == "ip":
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(("192.0.2.1", 9))  # an address set aside for examples: nothing is sent, the computer only picks its own side
                mine = s.getsockname()[0]
            except OSError:
                return "This computer is not in any network now.", []
        return f"In your own network this computer is **{mine}**. The address that websites see is the one of your router; “what is my ip” on any search engine shows it.", []
    if do == "open":
        folder, name = home / q["in"], q["in"] or "home"
        exe = shutil.which("xdg-open") or shutil.which("open") or shutil.which("explorer")
        if not folder.is_dir() or not exe:
            return f"I can't open your {name} folder on this computer.", []
        subprocess.Popen([exe, str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return f"Your {name} folder is open. To find something in it, say for example “find budget in my {name.lower()}”." if q["in"] else "Your home folder is open.", []
    if do == "disk":
        d = shutil.disk_usage(home)
        return f"**{size(d.free)}** of {size(d.total)} is free ({d.free / d.total:.0%}). Ask “what is using my space?” to see the biggest folders.", []
    if do == "ram":
        try:
            m = {k: int(v.split()[0]) * 1024 for k, v in (x.split(":") for x in Path("/proc/meminfo").read_text().splitlines()) if v.split()}
            return f"This computer has {size(m['MemTotal'])} of memory. **{size(m['MemAvailable'])}** is free for programs now.", []
        except (OSError, KeyError, ValueError):
            return "I can't read the memory of this computer.", []
    if do == "big":
        folders, files = biggest(home)
        if not folders:
            return "I found no files in your folder.", []
        return "Your biggest folders (hidden ones are not counted):\n\n| Folder | Size (GB) |\n|---|---|\n" + "\n".join(f"| {k.replace('|', ' ')} | {v / 1e9:.1f} |" for k, v in folders) + (f"\n\n**The biggest files**\n\n{lines(files, home)}" if files else "") + "\n\nI only look. Nothing was changed or deleted.", files
    if do == "same":
        return copies(q, home)[0], []
    rows = newest(home) if do == "new" else find(home, q)
    if not rows:
        return ("Your Downloads folder is empty." if do == "new" else f"I found no {q['kind'] or 'file'}{' with “' + ' '.join(q['x']) + '” in its name' if q['x'] else ''} {'in ' + q['in'] if q['in'] else 'in your folders'}. I look at names only, not at what is inside, and not in hidden folders."), []
    return ("Your newest downloads:" if do == "new" else f"I found {len(rows)}{' or more' if len(rows) == 10 else ''}:") + "\n\n" + lines(rows, home), rows
