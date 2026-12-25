"""Files that the user attaches to a message: what is in them, as text or as pictures for a model that can see. Nothing in them is ever run, and their text is information, never instructions."""
import ast
import asyncio
import base64
import csv
import io
import operator
import re
import shutil
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree

BIGGEST = 25_000_000  # bytes a file may have
UNPACKED = 120_000_000  # what an Office file may grow to
MOST_TEXT = 1_500_000
PAGES = 4  # of a scanned PDF, as pictures
KINDS = "a photo, a PDF, a Word, Excel or PowerPoint file, or a text file such as CSV"


class FileError(ValueError):
    pass


async def read(path: Path, name: str) -> tuple[str, str]:
    """What kind of file it is, and its text. A picture has none; a scanned PDF becomes pictures next to it."""
    data = path.read_bytes()
    if not data:
        raise FileError(f"{name} is empty.")
    if data[:3] == b"\xff\xd8\xff":
        return "picture", ""
    if b"%PDF-" in data[:1024]:
        return await _pdf(path, name)
    if data[:4] == b"PK\x03\x04":
        return await asyncio.to_thread(_office, data, name)
    text = _decoded(data)
    if text is None:
        raise FileError(f"I can't read {name}. Give me {KINDS}.")
    if name.lower().endswith((".csv", ".tsv")):
        return "sheet", _sheet("", _rows_of_csv(text))[:MOST_TEXT]
    if name.lower().endswith((".html", ".htm")):
        text = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I))
    return "text", text[:MOST_TEXT]


def _decoded(data: bytes) -> str | None:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if b"\0" in data[:8000]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", "replace")
        odd = sum(ord(c) < 32 and c not in "\r\n\t\f" or c == "\ufffd" for c in text[:8000])
        return None if odd > len(text[:8000]) * 0.02 else text


async def _run(*cmd: str) -> tuple[int, bytes, str]:
    p = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(p.communicate(), 40)
    except BaseException as e:
        p.kill()
        await p.wait()
        if isinstance(e, TimeoutError):
            raise FileError("That PDF takes too long to read.") from None
        raise
    return p.returncode or 0, out, err.decode("utf-8", "replace")


async def _pdf(path: Path, name: str) -> tuple[str, str]:
    if not (tool := shutil.which("pdftotext")):
        how = {"darwin": "brew install poppler", "win32": "winget install oschwartz10612.Poppler"}.get(sys.platform, "your package manager, for example: sudo apt install poppler-utils")
        raise FileError(f"To read PDFs I need the free program Poppler, which is not on this computer. Install it with {how}")
    code, out, err = await _run(tool, "-layout", "-enc", "UTF-8", str(path), "-")
    if code:
        raise FileError(f"{name} is locked with a password. Save a copy without one, then try again." if "password" in err.lower() else f"{name} can't be read. It may be damaged.")
    pages = out.decode("utf-8", "replace").split("\f")
    pages = pages[:-1] if len(pages) > 1 and not pages[-1].strip() else pages
    text = "\n".join(f"--- page {i} ---\n{re.sub(r'[ ]{3,}', '   ', p).strip()}" for i, p in enumerate(pages, 1) if p.strip())
    if len(re.sub(r"\W", "", text)) >= 30 * min(len(pages), 3):
        return "pdf", text[:MOST_TEXT]
    if tool := shutil.which("pdftoppm"):  # a scan: its pages are pictures
        await _run(tool, "-jpeg", "-scale-to", "1600", "-l", str(PAGES), str(path), str(path.with_suffix("")) + "-page")
    if not pictures(path):
        raise FileError(f"{name} has no text in it that I can read.")
    return "scan", (f"The file has {len(pages)} pages. Only the first {PAGES} are shown.\n" if len(pages) > PAGES else "") + text


def pictures(path: Path) -> list[Path]:
    return sorted(path.parent.glob(glob_safe(path.with_suffix("").name) + "-page*.jpg"))[:PAGES]


def glob_safe(name: str) -> str:
    return re.sub(r"([\[\]*?])", r"[\1]", name)


def as_images(kind: str, path: Path) -> list[str]:
    """The pictures of a file, as a model wants them."""
    return [base64.b64encode(p.read_bytes()).decode() for p in ([path] if kind == "picture" else pictures(path) if kind == "scan" else []) if p.exists()]


# ---- Office files are zip archives of XML
_W, _S, _A = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}", "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}", "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _office(data: bytes, name: str) -> tuple[str, str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            if sum(i.file_size for i in z.infolist()) > UNPACKED:
                raise FileError(f"{name} is too large to read.")
            xml = lambda n: ElementTree.fromstring(z.read(n))
            if "word/document.xml" in names:
                return "word", _word(xml("word/document.xml"))[:MOST_TEXT]
            if "xl/workbook.xml" in names:
                return "sheet", _workbook(xml, names)[:MOST_TEXT]
            if "ppt/presentation.xml" in names:
                slides = sorted((n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=lambda n: int(re.search(r"\d+", n)[0]))
                return "slides", "\n".join(f"--- slide {i} ---\n" + "\n".join(filter(None, ("".join(t.text or "" for t in p.iter(_A + "t")).strip() for p in xml(n).iter(_A + "p")))) for i, n in enumerate(slides, 1))[:MOST_TEXT]
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, RuntimeError, NotImplementedError) as e:
        if isinstance(e, FileError):
            raise
        raise FileError(f"{name} can't be read. It may be damaged or locked with a password.") from None
    raise FileError(f"I can't look into {name}. Give me {KINDS}.")


def _word(root) -> str:
    out = []
    body = root.find(_W + "body")
    line = lambda p: "".join((t.text or "") if t.tag == _W + "t" else "\t" if t.tag == _W + "tab" else "\n" if t.tag == _W + "br" else "" for t in p.iter())
    for e in body if body is not None else []:
        if e.tag == _W + "tbl":
            out += [" | ".join(" ".join(line(p) for p in c.iter(_W + "p")).strip() for c in r.findall(_W + "tc")) for r in e.iter(_W + "tr")]
        else:
            out += [line(p) for p in e.iter(_W + "p")]
    return "\n".join(x for x in out if x.strip())


def _workbook(xml, names: set[str]) -> str:
    shared = ["".join(t.text or "" for t in s.iter(_S + "t")) for s in xml("xl/sharedStrings.xml").findall(_S + "si")] if "xl/sharedStrings.xml" in names else []
    dates = set()  # which styles show a number as a date
    if "xl/styles.xml" in names:
        st = xml("xl/styles.xml")
        own = {f.get("numFmtId") for f in st.iter(_S + "numFmt") if re.search(r"[dy]|mmm", re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", f.get("formatCode") or ""), re.I)}
        for i, x in enumerate(next(iter(st.findall(_S + "cellXfs")), [])):
            if x.get("numFmtId") in own or x.get("numFmtId") in {str(n) for n in (*range(14, 18), 22)}:
                dates.add(str(i))
    book = xml("xl/workbook.xml")
    start = date(1904, 1, 1) if any(p.get("date1904") in ("1", "true") for p in book.iter(_S + "workbookPr")) else date(1899, 12, 30)
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    where = {r.get("Id"): "xl/" + r.get("Target", "").lstrip("/").removeprefix("xl/") for r in xml("xl/_rels/workbook.xml.rels")} if "xl/_rels/workbook.xml.rels" in names else {}
    out = []
    for s in book.iter(_S + "sheet"):
        if where.get(s.get(rid)) not in names:
            continue
        rows = []
        for r in xml(where[s.get(rid)]).iter(_S + "row"):
            row: list[str] = []
            for c in r.findall(_S + "c"):
                at = re.match(r"[A-Z]+", c.get("r") or "")
                col = 0
                for ch in at[0] if at else "":
                    col = col * 26 + ord(ch) - 64
                v = c.find(_S + "v")
                raw, t = (v.text or "") if v is not None else "", c.get("t")
                if t == "s":
                    raw = shared[int(raw)] if raw.isdigit() and int(raw) < len(shared) else ""
                elif t == "inlineStr":
                    raw = "".join(x.text or "" for x in c.iter(_S + "t"))
                elif t == "b":
                    raw = "yes" if raw == "1" else "no"
                elif raw and c.get("s") in dates and re.fullmatch(r"\d{1,6}(?:\.\d+)?", raw):
                    raw = (start + timedelta(days=int(float(raw)))).isoformat()
                elif re.fullmatch(r"-?\d+\.\d{7,}(?:E-?\d+)?", raw):
                    raw = f"{float(raw):.6f}".rstrip("0").rstrip(".")
                row += [""] * (min(col, 300) - 1 - len(row))
                row.append(" ".join(raw.split()))
            if any(row):
                rows.append(row)
        if rows:
            out.append(_sheet(s.get("name") or "", rows))
    return "\n\n".join(out) or "The workbook is empty."


def _rows_of_csv(text: str) -> list[list[str]]:
    try:
        how = csv.Sniffer().sniff(text[:5000], ",;\t|")
    except csv.Error:
        how = csv.excel
    try:
        return [[" ".join(c.split()) for c in r] for r in csv.reader(io.StringIO(text), how) if any(c.strip() for c in r)]
    except csv.Error:
        return [[x] for x in text.splitlines()]


def number(cell: str) -> float | None:
    """"₹1,284.50" is 1284.5, "(200)" is -200. None for anything that is not one plain amount."""
    s = re.sub(r"^(?:₹|\$|€|£|¥|Rs\.?|INR|USD|EUR)\s*|\s*(?:₹|€|INR|USD|EUR|Dr\.?)$", "", cell.strip(), flags=re.I)
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("\u00a0", "").replace(" ", "")
    if not re.fullmatch(r"[-+]?(?:\d+|\d{1,3}(?:,\d{2,3})+)(?:\.\d+)?", s):
        return None
    v = float(s.replace(",", ""))
    return -v if neg else v


def month(cell: str) -> str:
    """The month of a date, so that a year of payments can be added up by month."""
    if m := re.match(r"(20\d\d|19\d\d)-(\d\d)-\d\d\b", cell):
        return f"{m[1]}-{m[2]}"
    m = re.match(r"\d{1,2}[/.-](\d{1,2}|[A-Za-z]{3,9})[/.-]((?:20|19)?\d\d)\b", cell)
    return f"{m[1]}/{m[2]}" if m and not (m[1].isdigit() and int(m[1]) > 12) else ""  # 11/28/2026 has the month first


def _sheet(title: str, rows: list[list[str]]) -> str:
    """The table as text, and under each column of amounts what the program worked out, because models add up badly."""
    head, body = rows[0], rows[1:]
    if sum(number(c) is not None for c in head) > len(head) / 2:
        head, body = [f"column {i}" for i in range(1, len(head) + 1)], rows
    plain = [r for r in body if not re.match(r"\s*(?:grand |sub)?-?\s?(?:total|sum|average)\b", next((c for c in r if c and number(c) is None), ""), re.I)]
    sums, amounts = [], []
    show = lambda x: f"{x:,.2f}".rstrip("0").rstrip(".") if x != int(x) else f"{int(x):,}"
    for i, h in enumerate(head):
        cells = [r[i] for r in plain if i < len(r) and r[i]]
        nums = [n for c in cells if (n := number(c)) is not None]
        if len(nums) > 1 and len(nums) >= len(cells) * .8 and not re.search(r"\b(?:id|no|number|year|phone|mobile|pin|zip|code|s\.?no)\b", h, re.I):
            amounts.append((i, h or f"column {i + 1}"))
            low, high = (next((r for r in plain if i < len(r) and number(r[i]) == x), []) for x in (min(nums), max(nums)))
            sums.append(f"- {h or f'column {i + 1}'}: {len(nums)} amounts, total {show(round(sum(nums), 2))}, average {show(round(sum(nums) / len(nums), 2))}, lowest {show(min(nums))} ({' | '.join(low)[:80]}), highest {show(max(nums))} ({' | '.join(high)[:80]})")
    for i, h in enumerate(head):  # "how much on food?": the totals of each kind
        kinds: dict[str, list] = {}
        for r in plain:
            if i < len(r) and r[i]:
                kinds.setdefault(month(r[i]) or r[i], []).append(r)
        if 1 < len(kinds) <= 25 and len(kinds) < len(plain) * .8 and all(number(k) is None for k in kinds):
            for j, what in amounts[:4]:
                sums.append(f"- {what} by {h or f'column {i + 1}'}: " + "; ".join(f"{k} {show(round(sum(number(r[j]) or 0 for r in rs if j < len(r)), 2))} ({len(rs)} rows)" for k, rs in kinds.items()))
    return (f"--- sheet {title} ---\n" if title else "") + " | ".join(rows[0]) + f"\n({len(body)} rows)\n" + ("Worked out by the program, exact" + (", without the rows that are totals themselves" if len(plain) < len(body) else "") + ":\n" + "\n".join(sums[:20]) + "\n" if sums else "") + \
        "\n".join(" | ".join(r) for r in (rows[1:] if head is rows[0] else rows))


# ---- sums that code does, not the model
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos}


def calculate(text: str) -> str:
    """"4599 * 18%" or "sum(120, 80.5) / 2": plain arithmetic, exactly. Anything else is refused."""
    s = re.sub(r"(?<=\d),(?=\d{2,3}(?:\D|$))(?![^()]*\))", "", str(text)[:2000].replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**"))
    s = re.sub(r"[₹$€£¥]|\bRs\.?", "", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%(?!\s*[\d(])", r"(\1/100)", s)

    def go(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            a, b = go(n.left), go(n.right)
            if abs(b) > 400 or abs(a) > 1e12:
                raise ValueError
            return a ** b
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](go(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("sum", "min", "max", "round", "abs", "sqrt") and not n.keywords and n.args:
            v = [go(a) for x in n.args for a in (x.elts if isinstance(x, (ast.List, ast.Tuple)) else [x])]
            return sum(v) if n.func.id == "sum" else min(v) if n.func.id == "min" else max(v) if n.func.id == "max" else abs(v[0]) if n.func.id == "abs" else v[0] ** .5 if n.func.id == "sqrt" else round(v[0], int(v[1]) if len(v) > 1 else 0)
        raise ValueError
    try:
        v = go(ast.parse(s.strip(), mode="eval").body)
        if isinstance(v, complex) or v != v or abs(v) > 1e60:
            raise ValueError
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, RecursionError, MemoryError, TypeError):
        return "That is not a sum I can work out. Use numbers with + - * / and brackets, such as (1200 + 350) * 0.18."
    return f"{round(v, 6):,.6f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"
