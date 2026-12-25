"""What changed between two files: worked out by the program, so nothing is missed, nothing is made up, and no model gets to see them."""
import re
from difflib import SequenceMatcher

_FILES = r"(?:(?:the|these|those|both|two|my|attached)\s+)*(?:(?:files?|documents?|docs?|versions?|drafts?|contracts?|agreements?|sheets?|lists?|letters?|reports?|resumes?|cvs?|texts?|pdfs?|bills?|quotes?|invoices?|policies|plans?|ones|two)\b|them\b|these\b|those\b|both\b)"
_ASK = re.compile(rf"\bwhat(?:['’]?s| is| has| are| was)?\s+(?:the\s+)?(?:changed?|changes|new|different|differences?|edited|updated|modified)\b|\bwhat\s+did\s+\w+\s+change\b|\b(?:differences?|changes?)\s+(?:between|in|from)\s+{_FILES}|\b(?:find|show|list|spot|tell me|give me)\s+(?:me\s+)?(?:all\s+)?(?:the\s+)?(?:differences|changes)\b|\b(?:compare|diff)\s+{_FILES}(?:\s+(?:and|with|to|against)\s+{_FILES})?\W*$|\bhow\s+(?:do|are)\s+(?:they|these|those|the two)\s+(?:differ|different)\b", re.I)
_ELSE = re.compile(r"\b(?:which (?:one )?is|better|cheaper|best|should i|recommend|table|chart|opinion|why|translate|summar\w+)\b", re.I)
MOST = 40


def asked(text: str, names: list[str] = ()) -> bool:
    """names: of the files that are meant, because "compare a.docx and b.docx" is this question too."""
    for n in sorted(names, key=len, reverse=True):
        text = re.sub(re.escape(n), "file", text, flags=re.I)
    return len(text) <= 200 and bool(_ASK.search(text)) and not _ELSE.search(text)


def _units(text: str) -> list[str]:
    """Sentences, points and rows. Where a PDF or a mail broke a line in the middle of a sentence does not count as a change."""
    out, now = [], ""
    for line in [*text.splitlines(), ""]:
        s = " ".join(line.split())
        if re.fullmatch(r"--- (?:page|slide) \d+ ---|(?:page )?\d+(?: of \d+)?|[-=_*·.\s]{3,}", s, re.I):
            continue
        row = "|" in line or "\t" in line or bool(re.search(r"\S {3,}\S", line))
        starts = bool(re.match(r"(?:[-*•▪◦]|\(?\w{1,3}[.)]|#+)\s|[A-Z][\w ]{0,30}:\s", s))
        if now and (not s or row or starts or re.search(r"[.!?:;।]$", now) or len(now) < 45):
            out.append(now)
            now = ""
        if row and s:
            out.append(s)
        elif s:
            now = f"{now} {s}".strip()
    parts = []
    for u in out:
        for p in [u] if "|" in u else re.split(r"(?<=[.!?।])\s+(?=[\"“(]?[A-Z0-9\u0900-\u0dff])", u):
            if parts and re.fullmatch(r"\(?\w{1,3}[.)]", parts[-1]):  # "1." belongs to what follows
                parts[-1] += f" {p}"
            elif p.strip():
                parts.append(p)
    return parts


def _rows(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """The rows of a workbook, and the names of the columns of each sheet. The totals that Errand adds for a model are left out."""
    out, heads, sheet, skip = [], {}, "", 1  # a CSV file has no name of a sheet above it
    for line in text.splitlines():
        if m := re.fullmatch(r"--- sheet ?(.*?) ---", line):
            sheet, skip = m[1], 1
        elif skip == 1:
            heads[sheet], skip = [c.strip() for c in line.split(" | ")], 0
        elif line.strip() and not re.match(r"\(\d+ rows\)|Worked out by the program|- .*: \d+ amounts?, total", line):
            out.append(line.strip())
    return out, heads


_plain = lambda s: re.sub(r"([*_~`|\\<>\[\]])", r"\\\1", s)
_bare = lambda s: re.sub(r"^(?:[-*•▪◦]|\(?\d{1,3}[.)])\s+", "", s)
_same = lambda s: re.sub(r"[^\w%₹$€£.+-]+|(?<!\d)[.]|[.](?!\d)", " ", _bare(s)).casefold().strip() or s


def _marked(a: str, b: str) -> str:
    """One line that shows the old words crossed out and the new ones in bold."""
    x, y, out = a.split(" "), b.split(" "), []
    for op, i, j, k, m in SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        old, new = _plain(" ".join(x[i:j])), _plain(" ".join(y[k:m]))
        out.append(old if op == "equal" else " ".join(v for v in (f"~~{old}~~" if old else "", f"**{new}**" if new else "") if v))
    return " ".join(out)


def _cells(a: str, b: str, head: list[str]) -> str:
    """A row that changed: its name, and only the cells that are different."""
    x, y = ([c.strip() for c in s.split("|")] for s in (a, b))
    n = max(len(x), len(y))
    x, y = x + [""] * (n - len(x)), y + [""] * (n - len(y))
    name = lambda i: f"{_plain(head[i])} " if i < len(head) and head[i] else ""
    return f"{_plain(y[0] or x[0])}: " + ", ".join(name(i) + (f"~~{_plain(x[i])}~~ " if x[i] else "") + (f"**{_plain(y[i])}**" if y[i] else "(empty now)") for i in range(n) if x[i] != y[i])


def changes(old: str, new: str, rows: bool = False) -> dict:
    """{alike, changed: [(old, new)], new, gone, moved}. rows: these are tables, and the first cell is the name of a row."""
    a, b = (_rows(old)[0], _rows(new)[0]) if rows else (_units(old), _units(new))
    first = lambda s: s.partition("|")[0].strip().casefold()
    ka, kb = [_same(s) for s in a], [_same(s) for s in b]
    m = SequenceMatcher(None, ka, kb, autojunk=False)
    changed, gone, fresh = [], [], []
    for op, i, j, k, n in m.get_opcodes():
        if op == "equal":
            continue
        left, right = list(range(i, j)), list(range(k, n))
        pairs = sorted(((SequenceMatcher(None, ka[p].split(), kb[q].split(), autojunk=False).ratio() + (rows and first(a[p]) == first(b[q]) != ""), -p, -q) for p in left[:80] for q in right[:80]), reverse=True)
        for score, p, q in pairs:
            if score >= (.7 if rows else .5) and -p in left and -q in right:
                left.remove(-p)
                right.remove(-q)
                changed.append((-q, a[-p], b[-q]))
        gone += [(p, a[p]) for p in left]
        fresh += [(q, b[q]) for q in right]
    keys = {_same(s) for _, s in gone} & {_same(s) for _, s in fresh}  # only in another place
    kept = sum(s.size for s in m.get_matching_blocks())
    return {"alike": 2 * (kept + len(changed) + len(keys)) / max(1, len(a) + len(b)), "changed": [(x, y) for _, x, y in sorted(changed)], "new": [s for _, s in fresh if _same(s) not in keys], "gone": [s for _, s in gone if _same(s) not in keys],
            "moved": [s for _, s in fresh if _same(s) in keys]}


def answer(old: tuple[str, str], new: tuple[str, str], rows: bool = False) -> str | None:
    """(name, text) of both. None: these are two different texts, and a list of all their lines would help nobody."""
    d = changes(old[1], new[1], rows)
    head = next(iter(_rows(new[1])[1].values()), []) if rows else []
    show = lambda s: _plain(" · ".join(c.strip() for c in s.split("|") if c.strip()) if rows else _bare(s))
    n = len(d["changed"]) + len(d["new"]) + len(d["gone"])
    if d["alike"] < .3:
        return None
    a, b = old[0], new[0]
    if not n:
        return f"The words in **{a}** and **{b}** are the same." + (f" {len(d['moved'])} part{'s stand' if len(d['moved']) > 1 else ' stands'} in another place." if d["moved"] else "") + " I compared the text, not the pictures or the layout."
    out = [f"**{n} thing{'s' * (n != 1)} changed** from {a} to {b}."]
    left = MOST
    for head, rows in (("Changed", [_cells(x, y, head) if rows else _marked(_bare(x), _bare(y)) for x, y in d["changed"]]), (f"New in {b}", [show(s) for s in d["new"]]), (f"No longer in {b}", [show(s) for s in d["gone"]]), ("Moved to another place", [show(s) for s in d["moved"]])):
        if rows and left > 0:
            out.append(f"**{head}**\n\n" + "\n".join(f"- {r[:700]}" for r in rows[:left]) + (f"\n- … and {len(rows) - left} more" if len(rows) > left else ""))
            left -= len(rows)
    out.append("I compared the text, not the pictures or the layout.")
    return "\n\n".join(out)
