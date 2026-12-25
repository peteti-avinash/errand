"""Real files out of an answer: Word, Excel, PowerPoint, CSV and text. Made on this computer with nothing but Python, so there is nothing to install and nothing is sent anywhere."""
import csv
import io
import re
import zipfile
from xml.sax.saxutils import escape

from . import drawn
from .files import number

KINDS = {"docx": ("Word", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "xlsx": ("Excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
         "pptx": ("PowerPoint", "application/vnd.openxmlformats-officedocument.presentationml.presentation"), "csv": ("CSV", "text/csv; charset=utf-8"), "md": ("text", "text/markdown; charset=utf-8")}
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006"


def x(s: str) -> str:
    return escape(_BAD.sub("", s), {'"': "&quot;"})


# ---- what an answer is made of
_INLINE = re.compile(r"(?P<code>`+)(?P<c>.+?)(?P=code)|!?\[(?P<l>[^\]]*)\]\((?P<u>[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)[^)]*\)|(?P<b>\*\*|__)(?=\S)(?P<bt>.+?)(?<=\S)(?P=b)|(?P<i>(?<![\w*])\*(?![\s*])|(?<!\w)_(?=\S))(?P<it>.+?)(?<=\S)(?P=i)(?![\w*])|~~(?P<s>.+?)~~", re.S)


def runs(s: str, bold=False, italic=False) -> list[tuple]:
    """[(text, bold, italic, code, address)]"""
    out, at = [], 0
    for m in _INLINE.finditer(s):
        if m.start() > at:
            out.append((s[at:m.start()], bold, italic, False, ""))
        if m["c"]:
            out.append((m["c"], bold, italic, True, ""))
        elif m["l"] is not None:
            u = m["u"] if re.match(r"https?://", m["u"] or "") else ""
            out += [(t, b, i, c, u) for t, b, i, c, _ in runs(m["l"] or m["u"], bold, italic)]
        elif m["bt"]:
            out += runs(m["bt"], True, italic)
        elif m["it"]:
            out += runs(m["it"], bold, True)
        elif m["s"]:
            out += runs(m["s"], bold, italic)
        at = m.end()
    if at < len(s):
        out.append((s[at:], bold, italic, False, ""))
    return [(re.sub(r"\\([\\`*_{}\[\]()#+.!|~>-])", r"\1", t) if not c else t, b, i, c, u) for t, b, i, c, u in out]


def plain(s: str) -> str:
    return "".join(r[0] for r in runs(s)).strip()


def _cells(line: str) -> list[str]:
    line = line.strip().removeprefix("|")
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def blocks(text: str) -> list[tuple]:
    """("h", level, text), ("p", text), ("li", depth, number or 0, text), ("table", rows), ("code", text), ("quote", text), ("hr",)"""
    out, lines, i, para = [], re.sub(r"<br\s*/?>", "\n", text.replace("\r\n", "\n"), flags=re.I).split("\n") if "|" not in text else re.sub(r"<br\s*/?>", " ", text.replace("\r\n", "\n"), flags=re.I).split("\n"), 0, []

    def end() -> None:
        if para:
            out.append(("p", "\n".join(para)))
            para.clear()
    while i < len(lines):
        s = lines[i]
        if m := re.match(r"\s*(```+|~~~+)", s):
            end()
            j = next((k for k in range(i + 1, len(lines)) if lines[k].strip().startswith(m[1])), len(lines))
            out.append(("code", "\n".join(lines[i + 1:j])))
            i = j + 1
            continue
        if "|" in s and i + 1 < len(lines) and re.fullmatch(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*", lines[i + 1]) and "-" in lines[i + 1]:
            end()
            rows, i = [_cells(s)], i + 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(_cells(lines[i]))
                i += 1
            n = len(rows[0])
            out.append(("table", [(r + [""] * n)[:n] for r in rows]))
            continue
        if not s.strip():
            end()
        elif m := re.match(r"\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", s):
            end()
            out.append(("h", len(m[1]), m[2]))
        elif re.fullmatch(r"\s{0,3}(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})", s):
            end()
            out.append(("hr",))
        elif m := re.match(r"(\s*)(?:[-*+•]|(\d{1,3})[.)])\s+(.*)", s):
            end()
            out.append(("li", min(len(m[1].expandtabs(4)) // 2, 4), int(m[2] or 0), re.sub(r"^\[([ xX])\]\s+", lambda b: "☐ " if b[1] == " " else "☑ ", m[3])))
        elif m := re.match(r"\s{0,3}>\s?(.*)", s):
            end()
            if out and out[-1][0] == "quote":
                out[-1] = ("quote", out[-1][1] + "\n" + m[1])
            else:
                out.append(("quote", m[1]))
        elif out and out[-1][0] == "li" and not para and re.match(r"\s{2,}\S", s):
            out[-1] = (*out[-1][:3], out[-1][3] + " " + s.strip())
        else:
            para.append(s.strip() if not s.endswith("  ") else s.strip())
        i += 1
    end()
    depths = sorted({b[1] for b in out if b[0] == "li"})
    return [(b[0], depths.index(b[1]), *b[2:]) if b[0] == "li" else b for b in out]


def title(text: str, asked: str = "") -> str:
    """What to call the file."""
    b = blocks(text)
    t = next((plain(q[2]) for q in b if q[0] == "h"), "") or next((m[1] for q in b if q[0] == "p" and (m := re.match(r"\s*(?:\*\*)?(?:subject|విషయం|विषय)\s*:\s*(?:\*\*)?\s*(.+)", q[1], re.I))), "") or plain(asked)
    t = re.sub(r"^(?:(?:please|can you|could you|make|write|create|give|draft|me|a|an|the|my|short|long|simple)\s+)+", "", " ".join(t.split()), flags=re.I)
    t = " ".join(re.sub(r"[^\w\s.,()&'₹$€£%+-]|_", " ", t).split()).strip(" .,-'")[:60].strip(" .,-'")
    return (t[:1].upper() + t[1:]) or "Errand"


def _zip(parts: dict[str, str]) -> bytes:
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body if isinstance(body, bytes) else _HEAD + body)
    return f.getvalue()


def _types(kinds: dict[str, str]) -> str:
    return (f'<Types xmlns="{_PKG}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/>'
            + "".join(f'<Override PartName="/{p}" ContentType="application/vnd.openxmlformats-officedocument.{k}+xml"/>' for p, k in kinds.items()) + "</Types>")


def _rels(*rows: tuple) -> str:
    """(id, kind, target) or (id, kind, address, True)"""
    return f'<Relationships xmlns="{_PKG}/relationships">' + "".join(f'<Relationship Id="{r[0]}" Type="{_REL}/{r[1]}" Target="{x(r[2])}"' + (' TargetMode="External"' if len(r) > 3 else "") + "/>" for r in rows) + "</Relationships>"


# ---- Word
_INDIC = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Nirmala UI"/>'


_FIGURES = re.compile(r"\b(?:charts?|graphs?|diagram|report|analysis|survey|statistics?|stats|study|trends?|growth|comparison|figures|data|overview|results?)\b", re.I)
_PAPERS = re.compile(r"\b(?:invoice|bill|receipt|quotation|quote|estimate|pay ?slip|salary slip|offer letter|agreement|contract|affidavit|certificate|resume|cv|marks? ?(?:sheet|list|card)|price list|time ?table|purchase order|letter)\b", re.I)


def _chart(rows: list[list[str]], heads: str, draw: bool) -> dict | None:
    """The chart that a Word file gets above this table, if any."""
    d = drawn.chart_of([[plain(v) for v in r] for r in rows]) if len(rows) > 3 and (draw or not _PAPERS.search(heads)) else None
    return d if d and (draw or d["times"] or _FIGURES.search(heads)) else None


def docx(text: str, draw: bool = False) -> bytes:
    """draw: charts were asked for. A report gets them for its figures anyway, an invoice never does."""
    links: list[str] = []
    drawings: list[dict] = []
    heads = " ".join(b[2] for b in blocks(text) if b[0] == "h")

    def drawing(rows: list[list[str]], under: str) -> str:
        d = _chart(rows, heads, draw) if len(drawings) < 8 else None
        if not d:
            return ""
        drawings.append(d)
        n, wide, what = len(drawings), 5947000, drawn.what(d, under)
        high = 2500000 if drawn.shape(d) != "bars" else min(4600000, 420000 + 300000 * len(d["names"]) * (1.5 if len(d["series"]) > 1 else 1))
        return ((f'<w:p><w:pPr><w:keepNext/><w:spacing w:after="40"/></w:pPr><w:r><w:rPr><w:color w:val="5A544C"/><w:sz w:val="19"/><w:szCs w:val="19"/></w:rPr><w:t xml:space="preserve">{x(what)}</w:t></w:r></w:p>' if what else "")
                + f'<w:p><w:pPr><w:keepNext/><w:spacing w:after="120" w:line="240" w:lineRule="auto"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{wide}" cy="{int(high)}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{n}" name="Chart {n}" descr="{x(drawn.says(d)[:900])}"/><wp:cNvGraphicFramePr/>'
                f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart {drawn.NS} r:id="rIdC{n}"/></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')

    def spans(s: str, bold: bool = False) -> str:
        out = ""
        for t, b, i, c, u in runs(s):
            pr = ('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>' if c else "") + ("<w:b/><w:bCs/>" if b or bold else "") + ("<w:i/><w:iCs/>" if i else "") + ('<w:color w:val="0B6B5E"/><w:u w:val="single"/>' if u else "")  # Word insists on this order
            r = "<w:br/>".join(f'<w:t xml:space="preserve">{x(p)}</w:t>' for p in t.split("\n"))
            r = f"<w:r>{f'<w:rPr>{pr}</w:rPr>' if pr else ''}{r}</w:r>"
            if u:
                links.append(u)
                r = f'<w:hyperlink r:id="rIdL{len(links)}">{r}</w:hyperlink>'
            out += r
        return out
    body, nums, last, seen_h, under = [], 0, "", False, ""
    for b in blocks(text):
        k = b[0]
        if k == "h":
            body.append(f'<w:p><w:pPr><w:pStyle w:val="{"Title" if b[1] == 1 and not seen_h and not body else f"Heading{min(b[1], 4)}"}"/></w:pPr>{spans(b[2])}</w:p>')
            seen_h, under = True, plain(b[2])
        elif k == "p":
            body.append(f"<w:p>{spans(b[1])}</w:p>")
        elif k == "li":
            if b[2] and (last != "num" or b[2] == 1 and b[1] == 0):
                nums += 1
            body.append(f'<w:p><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="{b[1]}"/><w:numId w:val="{nums + 1 if b[2] else 1}"/></w:numPr></w:pPr>{spans(b[3])}</w:p>')
        elif k == "quote":
            body.append(f'<w:p><w:pPr><w:pStyle w:val="Quote"/></w:pPr>{spans(b[1])}</w:p>')
        elif k == "code":
            body += [f'<w:p><w:pPr><w:pStyle w:val="Code"/></w:pPr><w:r><w:t xml:space="preserve">{x(line)}</w:t></w:r></w:p>' for line in b[1].split("\n")]
        elif k == "hr":
            body.append('<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="BFB8AE"/></w:pBdr></w:pPr></w:p>')
        elif k == "table":
            n = len(b[1][0])
            body.append(drawing(b[1], under))
            wide = [min(max(max(len(plain(r[c])) for r in b[1]), 4), 40) for c in range(n)]
            wide = [round(9360 * w / sum(wide)) for w in wide]
            row = lambda r, head: "<w:tr>" + ('<w:trPr><w:tblHeader/></w:trPr>' if head else "") + "".join(
                f'<w:tc><w:tcPr><w:tcW w:w="{wide[c]}" w:type="dxa"/>{"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"E3F0EC\"/>" if head else ""}</w:tcPr><w:p><w:pPr><w:spacing w:before="40" w:after="40"/></w:pPr>{spans(v, head)}</w:p></w:tc>' for c, v in enumerate(r)) + "</w:tr>"
            line = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="BFB8AE"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
            body.append(f'<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblBorders>{line}</w:tblBorders><w:tblCellMar><w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>{"".join(f"<w:gridCol w:w=\"{w}\"/>" for w in wide)}</w:tblGrid>'
                        + "".join(row(r, not i) for i, r in enumerate(b[1])) + '</w:tbl><w:p><w:pPr><w:spacing w:after="60"/></w:pPr></w:p>')
        last = "num" if k == "li" and b[2] else "num" if k == "li" and last == "num" else k
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    style = lambda i, name, size, more="", ppr="", base="Normal": f'<w:style w:type="paragraph" w:styleId="{i}"><w:name w:val="{name}"/><w:basedOn w:val="{base}"/><w:next w:val="Normal"/><w:qFormat/><w:pPr>{ppr}</w:pPr><w:rPr>{more}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr></w:style>'
    dark = '<w:b/><w:bCs/><w:color w:val="1F3B36"/>'
    styles = (f'<w:styles {w}><w:docDefaults><w:rPrDefault><w:rPr>{_INDIC}<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
              + style("Title", "Title", 44, dark, '<w:spacing w:after="200" w:line="240" w:lineRule="auto"/>') + "".join(style(f"Heading{n}", f"heading {n}", s, dark, f'<w:keepNext/><w:spacing w:before="{sp}" w:after="100" w:line="240" w:lineRule="auto"/><w:outlineLvl w:val="{n - 1}"/>') for n, s, sp in ((1, 34, 360), (2, 28, 300), (3, 24, 240), (4, 22, 200)))
              + style("ListParagraph", "List Paragraph", 22, "", '<w:spacing w:after="60"/>') + style("Quote", "Quote", 22, '<w:i/><w:iCs/><w:color w:val="5A544C"/>', '<w:ind w:left="480"/>')
              + style("Code", "Code", 20, '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>', '<w:shd w:val="clear" w:color="auto" w:fill="F4F1EC"/><w:spacing w:after="0" w:line="252" w:lineRule="auto"/>') + "</w:styles>")
    level = lambda n, num: f'<w:lvl w:ilvl="{n}"><w:start w:val="1"/><w:numFmt w:val="{("decimal", "lowerLetter", "lowerRoman")[n % 3] if num else "bullet"}"/><w:lvlText w:val="{f"%{n + 1}." if num else "•◦▪•◦"[n]}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{480 * (n + 1)}" w:hanging="320"/></w:pPr></w:lvl>'
    numbering = (f'<w:numbering {w}>' + "".join(f'<w:abstractNum w:abstractNumId="{a}"><w:multiLevelType w:val="hybridMultilevel"/>{"".join(level(n, a) for n in range(5))}</w:abstractNum>' for a in (0, 1)) + '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
                 + "".join(f'<w:num w:numId="{n + 2}"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>' for n in range(nums)) + "</w:numbering>")
    main = "wordprocessingml"
    more = {}
    for n, d in enumerate(drawings, 1):
        more |= {f"word/charts/chart{n}.xml": drawn.chart(d, "0B6B5E", "1F2A28", .65), f"word/charts/_rels/chart{n}.xml.rels": _rels(("rId1", "package", f"../embeddings/numbers{n}.xlsx")), f"word/embeddings/numbers{n}.xlsx": xlsx(drawn.sheet(d))}
    return _zip({"[Content_Types].xml": _types({**{f"word/charts/chart{n}.xml": "drawingml.chart" for n in range(1, len(drawings) + 1)}, "word/document.xml": f"{main}.document.main", "word/styles.xml": f"{main}.styles", "word/numbering.xml": f"{main}.numbering"}),
                 "_rels/.rels": _rels(("rId1", "officeDocument", "word/document.xml")),
                 "word/_rels/document.xml.rels": _rels(("rId1", "styles", "styles.xml"), ("rId2", "numbering", "numbering.xml"), *((f"rIdL{i}", "hyperlink", u, True) for i, u in enumerate(links, 1)), *((f"rIdC{n}", "chart", f"charts/chart{n}.xml") for n in range(1, len(drawings) + 1))),
                 "word/document.xml": f'<w:document {w} xmlns:r="{_REL}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><w:body>{"".join(body) or "<w:p/>"}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1300" w:right="1270" w:bottom="1300" w:left="1270" w:header="700" w:footer="700" w:gutter="0"/></w:sectPr></w:body></w:document>',
                 "word/styles.xml": styles, "word/numbering.xml": numbering, **more})


# ---- Excel
def tables(text: str) -> list[tuple[str, list[list[str]]]]:
    """Every table with the heading above it. Without a table: the lines, so that a list becomes a column."""
    out, head, bs = [], "", blocks(text)
    for b in bs:
        if b[0] == "h":
            head = plain(b[2])
        elif b[0] == "table":
            out.append((head, [[plain(c) for c in r] for r in b[1]]))
    if not out and (items := [plain(b[3]) for b in bs if b[0] == "li"]):
        pairs = [re.split(r"\s*(?::|\s[–—-]\s)\s*", i, maxsplit=1) for i in items]
        two = sum(len(p) == 2 for p in pairs) > len(pairs) * .7
        out = [(head, [(p + [""])[:2] for p in pairs] if two else [[i] for i in items])]
    return out or [(head, [[plain(line)] for b in bs if b[0] in ("p", "quote", "code") for line in b[1].split("\n") if line.strip()] or [[""]])]


def has_table(text: str) -> bool:
    return any(b[0] == "table" for b in blocks(text))


def _col(n: int) -> str:
    s = ""
    while n >= 0:
        s, n = chr(65 + n % 26) + s, n // 26 - 1
    return s


def _sheet_names(found: list[tuple]) -> list[str]:
    names: list[str] = []
    for i, (name, _) in enumerate(found):
        name = re.sub(r"[\[\]:*?/\\']", " ", name).strip()[:28] or f"Sheet {i + 1}"
        while name.casefold() in (n.casefold() for n in names):
            name = f"{name[:26]} {i + 1}"
        names.append(name)
    return names


def _counts(v: str) -> bool:
    """Whether Excel gets this as a number. A phone number and "007" stay as they are."""
    v = v.strip()
    return bool(number(v) is not None and not re.fullmatch(r"[+-]?0\d+|\+\d+|\d{12,}", v) or re.fullmatch(r"[+-]?\d+(?:\.\d+)?\s?%", v))


def _graph(c: dict, under: str) -> dict:
    """A chart for the screen to draw."""
    return {"shape": drawn.shape(c), "what": drawn.what(c, under), "says": drawn.says(c), "names": c["names"], "series": [{"name": n, "values": vs, "shown": [drawn.written(c["format"], v) for v in vs]} for n, vs in c["series"]]}


def look(kind: str, text: str, draw: bool = False) -> dict:
    """What stands in a Word, Excel or CSV file, for the screen to draw before the file is saved. It is read by the same code that writes the file."""
    text = _BAD.sub("", text)
    if kind in ("xlsx", "csv"):
        found, real = tables(text)[:20], has_table(text)
        return {"sheets": [{"name": n, "head": real, "rows": [[[c.strip(), _counts(c) and not (real and not i)] for c in r[:40]] for i, r in enumerate(rows[:200])], "more": max(len(rows) - 200, 0)} for n, (_, rows) in zip(_sheet_names(found), found)]}
    bs, out, charts, under = blocks(text), [], 0, ""
    heads = " ".join(b[2] for b in bs if b[0] == "h")
    spans = lambda s: [[t, "b" * bool(b) + "i" * bool(i) + "c" * bool(c) + "u" * bool(u)] for t, b, i, c, u in runs(s)]
    for b in bs[:400]:
        if b[0] == "h":
            out.append({"k": "title" if b[1] == 1 and not out else "h", "n": min(b[1], 4), "t": spans(b[2])})
            under = plain(b[2])
        elif b[0] == "li":
            out.append({"k": "li", "n": b[2], "d": b[1], "t": spans(b[3])})
        elif b[0] == "table":
            if charts < 8 and (c := _chart(b[1], heads, draw)):
                charts += 1
                out.append({"k": "chart", "chart": _graph(c, under)})
            out.append({"k": "table", "rows": [[spans(v) for v in r] for r in b[1][:200]]})
        else:
            out.append({"k": b[0], "t": [[b[1], ""]] if b[0] == "code" else spans(b[1]) if len(b) > 1 else []})
    return {"parts": out, "more": max(len(bs) - 400, 0)}


def xlsx(text: str) -> bytes:
    """Amounts become real numbers that Excel can add up. Everything else is text, also what looks like a formula."""
    formats: dict[str, int] = {}

    def cell(at: str, v: str, head: bool) -> str:
        v = v.strip()
        n = None if head else number(v)
        if n is not None and _counts(v):
            cur = re.search(r"₹|\$|€|£|¥|Rs\.?|INR|USD|EUR", v, re.I)
            dec = len(m[1]) if (m := re.search(r"\.(\d+)\)?\D*$", v)) else 0
            code = ("0" if "," not in v and not cur else "#,##0") + ("." + "0" * min(dec, 6) if dec else "")
            code = f'"{cur[0]}"{code}' if cur and v.lstrip("(-").startswith(cur[0]) else f'{code} "{cur[0]}"' if cur else code
            return f'<c r="{at}" s="{formats.setdefault(code, len(formats) + 3)}"><v>{n:.10g}</v></c>'
        if not head and (m := re.fullmatch(r"([+-]?\d+(?:\.(\d+))?)\s?%", v)):
            return f'<c r="{at}" s="{formats.setdefault("0" + ("." + "0" * len(m[2]) if m[2] else "") + "%", len(formats) + 3)}"><v>{float(m[1]) / 100:.10g}</v></c>'
        return f'<c r="{at}" s="{1 if head else 2}" t="inlineStr"><is><t xml:space="preserve">{x(v)}</t></is></c>' if v else ""
    sheets, found = [], tables(text)[:20]
    real, names = has_table(text), _sheet_names(found)
    for i, (_, rows) in enumerate(found):
        n, m = max(len(r) for r in rows), len(rows)
        wide = [min(max(max((len(r[c]) for r in rows if c < len(r)), default=8) + 3, 9), 60) for c in range(n)]
        sheets.append(f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"{" tabSelected=\"1\"" if not i else ""}>' + ('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>' if real else "") + "</sheetView></sheetViews><cols>"
                      + "".join(f'<col min="{c + 1}" max="{c + 1}" width="{w}" customWidth="1"/>' for c, w in enumerate(wide)) + "</cols><sheetData>"
                      + "".join(f'<row r="{r + 1}">' + "".join(cell(f"{_col(c)}{r + 1}", v, real and not r) for c, v in enumerate(row)) + "</row>" for r, row in enumerate(rows)) + "</sheetData>"
                      + (f'<autoFilter ref="A1:{_col(n - 1)}{m}"/>' if real and m > 2 else "") + "</worksheet>")
    font = '<font>%s<sz val="11"/><name val="Calibri"/></font>'
    styles = ('<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' + (f'<numFmts count="{len(formats)}">' + "".join(f'<numFmt numFmtId="{170 + i}" formatCode="{x(c)}"/>' for i, c in enumerate(formats)) + "</numFmts>" if formats else "")
              + f'<fonts count="2">{font % ""}{font % "<b/>"}</fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFE3F0EC"/></patternFill></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              f'<cellXfs count="{len(formats) + 3}"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
              + "".join(f'<xf numFmtId="{170 + i}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"/></xf>' for i in range(len(formats))) + "</cellXfs></styleSheet>")
    k = range(1, len(sheets) + 1)
    return _zip({"[Content_Types].xml": _types({"xl/workbook.xml": "spreadsheetml.sheet.main", "xl/styles.xml": "spreadsheetml.styles", **{f"xl/worksheets/sheet{i}.xml": "spreadsheetml.worksheet" for i in k}}),
                 "_rels/.rels": _rels(("rId1", "officeDocument", "xl/workbook.xml")), "xl/_rels/workbook.xml.rels": _rels(*((f"rId{i}", "worksheet", f"worksheets/sheet{i}.xml") for i in k), ("rId99", "styles", "styles.xml")),
                 "xl/workbook.xml": f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{_REL}"><sheets>' + "".join(f'<sheet name="{x(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1)) + "</sheets></workbook>",
                 "xl/styles.xml": styles, **{f"xl/worksheets/sheet{i}.xml": s for i, s in enumerate(sheets, 1)}})


def as_csv(text: str) -> bytes:
    f = io.StringIO()
    w = csv.writer(f)
    for i, (name, rows) in enumerate(tables(text)):
        if i:
            w.writerow([])
        for r in rows:
            w.writerow([f"'{c}" if re.match(r"[=@\t\r]|[+-](?![\d.,₹$€£]+%?$)", c) else c for c in r])  # Excel would run it as a formula
    return b"\xef\xbb\xbf" + f.getvalue().encode()


# ---- PowerPoint
EMU, WIDE, HIGH = 12700, 12192000, 6858000


def slides(text: str) -> list[dict]:
    """A new slide at every heading. What does not fit goes on to the next one."""
    out: list[dict] = []

    def new(t: str, first: bool = False) -> None:
        out.append({"title": t, "first": first, "lines": [], "rows": None, "chart": None, "note": ""})

    def room(cost: float) -> None:
        s = out[-1]
        if s["rows"] or sum(max(1, len(plain(t)) / (62 if not s["first"] else 80)) for _, _, t in s["lines"]) + cost > 9.5:
            new(re.sub(r" \(\d+\)$", "", s["title"]) + f" ({int(m[1]) + 1 if (m := re.search(r' \((\d+)\)$', s['title'])) else 2})")
    bs = blocks(text)
    bs = [("h", 2, m[1]) if b[0] == "p" and (m := re.fullmatch(r"\*\*([^*\n]{3,80}?):?\*\*:?", b[1])) else b for b in bs]  # a line in bold is a heading too
    many = sum(b[0] == "h" for b in bs) > 1
    top = min((b[1] for b in bs if b[0] == "h"), default=1)
    for i, b in enumerate(bs):
        if b[0] == "h" and (b[1] <= top + 1 or not out):
            if out and not out[-1]["lines"] and not out[-1]["rows"] and not out[-1]["first"]:
                out[-1]["title"] += f": {plain(b[2])}"
            else:
                new(plain(b[2]), first=not out and many)
            continue
        if not out:
            new("")
        if out[-1]["first"] and b[0] in ("li", "table"):
            new(out[-1]["title"])
        if b[0] == "table" and (c := drawn.chart_of([[plain(v) for v in r] for r in b[1]])):
            if out[-1]["lines"] or out[-1]["rows"]:
                new(re.sub(r" \(\d+\)$", "", out[-1]["title"]) + ": in figures")
            out[-1].update(rows=b[1], chart=c, note=c["left"])
        elif b[0] == "p" and out[-1]["chart"] and len(b[1]) + len(out[-1]["note"]) < 170:
            out[-1]["note"] = " ".join(x for x in (out[-1]["note"] and out[-1]["note"].rstrip(".") + ".", b[1].replace("\n", " ")) if x)  # one sentence stands below the chart
        elif b[0] == "table":
            for k in range(0, max(1, len(b[1]) - 1), 9):
                if out[-1]["lines"] or out[-1]["rows"]:
                    new(re.sub(r" \(\d+\)$", "", out[-1]["title"]) + f" ({int(m[1]) + 1 if (m := re.search(r' \((\d+)\)$', out[-1]['title'])) else 2})")
                out[-1]["rows"] = [b[1][0], *b[1][1 + k:10 + k]]
        elif b[0] == "li":
            room(max(1, len(plain(b[3])) / 62))
            out[-1]["lines"].append((b[1], f"{b[2]}." if b[2] else "•", b[3]))
        elif b[0] == "h":
            room(1)
            out[-1]["lines"].append((0, "", f"**{plain(b[2])}**"))
        elif b[0] in ("p", "quote", "code"):
            for part in b[1].split("\n") if b[0] != "p" else [b[1].replace("\n", " ")]:
                if part.strip():
                    room(max(1, len(plain(part)) / 62))
                    out[-1]["lines"].append((0, "", part))
    return [s for s in out if s["title"] or s["lines"] or s["rows"]] or [{"title": "Errand", "first": True, "lines": [], "rows": None, "chart": None, "note": ""}]


def _text_size(s: dict) -> int:
    long = sum(len(t) for *_, t in s["lines"])
    return 22 if long < 330 and len(s["lines"]) < 7 else 18 if long < 620 else 16


def _title_size(s: dict) -> int:
    return (44 if len(s["title"]) < 60 else 34) if s["first"] else 30 if len(s["title"]) < 55 else 24


def _table_size(rows: list[list[str]]) -> int:
    return 14 if len(rows[0]) < 6 and max(len(plain(c)) for r in rows for c in r) < 60 else 11


def preview(text: str) -> list[dict]:
    """The same slides as in the file, for the screen to draw. Sizes are in points, on a slide that is 960 points wide."""
    spans = lambda s: [[t, "b" * bool(b) + "i" * bool(i)] for t, b, i, *_ in runs(" ".join(s.split()))]
    out = []
    for s in slides(_BAD.sub("", text))[:80]:
        c = s["chart"]
        out.append({"title": s["title"], "first": s["first"], "big": _title_size(s), "size": _text_size(s), "lines": [{"d": d, "m": m, "t": spans(t)} for d, m, t in s["lines"]],
                    "rows": None if c or not s["rows"] else [[spans(v) for v in r] for r in s["rows"]], "small": _table_size(s["rows"]) if s["rows"] else 0, "note": spans(s["note"]) if c else [],
                    "chart": _graph(c, s["title"]) if c else None})
    return out


def pptx(text: str) -> bytes:
    ns = f'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="{_REL}" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
    ink, green, pale = "1F2A28", "0B6B5E", "E3F0EC"
    fill = lambda c: f'<a:solidFill><a:srgbClr val="{c}"/></a:solidFill>'
    font = '<a:latin typeface="Calibri"/><a:cs typeface="Nirmala UI"/>'

    def spans(s: str, size: int, color: str, bold: bool = False) -> str:
        return "".join(f'<a:r><a:rPr lang="en-US" sz="{size * 100}"{" b=\"1\"" if b or bold else ""}{" i=\"1\"" if i else ""}>{fill(green if u else color)}{font}</a:rPr><a:t>{x(t)}</a:t></a:r>' for t, b, i, c, u in runs(" ".join(s.split())))

    def box(i: int, name: str, at: tuple, paras: str, anchor: str = "t", ph: str = "") -> str:
        l, t, w, h = (int(v) for v in at)
        return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/><p:cNvSpPr/><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="{l}" y="{t}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                f'<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}"><a:normAutofit/></a:bodyPr><a:lstStyle/>{paras or "<a:p/>"}</p:txBody></p:sp>')

    def bar(i: int, l: int, t: int, w: int, h: int, c: str) -> str:
        return f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Bar {i}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{l}" y="{t}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill(c)}<a:ln><a:noFill/></a:ln></p:spPr></p:sp>'
    para = lambda inner, more="": f"<a:p><a:pPr{more}</a:pPr>{inner}</a:p>"
    tree = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
    side, wide = 760000, WIDE - 2 * 760000

    def slide(s: dict, n: int) -> str:
        shapes, title_ph = "", '<p:ph type="title"/>'
        if s["first"]:
            shapes += bar(2, 0, 0, 260000, HIGH, green)
            shapes += box(3, "Title", (side + 200000, 1750000, wide - 200000, 1900000), para(spans(s["title"], _title_size(s), ink, True), "><a:lnSpc><a:spcPct val=\"95000\"/></a:lnSpc>"), "b", title_ph)
            shapes += box(4, "Subtitle", (side + 200000, 3900000, wide - 200000, 1900000), "".join(para(spans(t, 20, "5A544C"), "><a:spcAft><a:spcPts val=\"600\"/></a:spcAft>") for _, _, t in s["lines"]))
        else:
            shapes += bar(2, side, 1290000, 620000, 45000, green)
            shapes += box(3, "Title", (side, 420000, wide, 800000), para(spans(s["title"], _title_size(s), ink, True), ">"), "b", title_ph)
            if s["chart"]:
                what = drawn.what(s["chart"], s["title"])
                down = 330000 if what else 0
                if what:
                    shapes += box(7, "Unit", (side, 1500000, wide, 300000), para(spans(what, 15, "5A544C"), ">"), "t")
                shapes += (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="4" name="Chart" descr="{x(drawn.says(s["chart"])[:900])}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{side}" y="{1560000 + down}"/><a:ext cx="{wide}" cy="{(3900000 if s["note"] else 4500000) - down}"/></p:xfrm>'
                           f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart {drawn.NS} r:id="rId2"/></a:graphicData></a:graphic></p:graphicFrame>')
                if s["note"]:
                    shapes += box(6, "Note", (side, 5560000, wide, 640000), para(spans(s["note"], 18, "5A544C"), ">"), "t")
            elif s["rows"]:
                rows, n_ = s["rows"], len(s["rows"][0])
                w = [min(max(max(len(plain(r[c])) for r in rows), 5), 34) for c in range(n_)]
                w = [int(wide * v / sum(w)) for v in w]
                line = "".join(f'<a:{k} w="6350">{fill("CFC8BD")}</a:{k}>' for k in ("lnL", "lnR", "lnT", "lnB"))
                size = _table_size(rows)
                tc = lambda v, head, odd: f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{spans(v, size, ink, head) or f"<a:endParaRPr sz=\"{size * 100}\"/>"}</a:p></a:txBody><a:tcPr anchor="ctr">{line}{fill(pale if head else "FAF8F4" if odd else "FFFFFF")}</a:tcPr></a:tc>'
                shapes += (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="4" name="Table"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{side}" y="1600000"/><a:ext cx="{wide}" cy="{len(rows) * 430000}"/></p:xfrm>'
                           f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="1"/><a:tblGrid>{"".join(f"<a:gridCol w=\"{v}\"/>" for v in w)}</a:tblGrid>'
                           + "".join(f'<a:tr h="430000">{"".join(tc(c, not i, i % 2 == 0) for c in r)}</a:tr>' for i, r in enumerate(rows)) + "</a:tbl></a:graphicData></a:graphic></p:graphicFrame>")
            else:
                left = lambda d, m: f' marL="{(342900 if m else 0) + d * 400000}" indent="{-342900 if m else 0}"><a:spcAft><a:spcPts val="900"/></a:spcAft>' + (f'<a:buClr><a:srgbClr val="{green}"/></a:buClr>' + ('<a:buFont typeface="Arial"/><a:buChar char="•"/>' if m == "•" else f'<a:buFont typeface="+mj-lt"/><a:buAutoNum type="arabicPeriod" startAt="{m[:-1]}"/>') if m else "<a:buNone/>")
                size = _text_size(s)
                shapes += box(4, "Text", (side, 1600000, wide, HIGH - 1600000 - 600000), "".join(para(spans(t, max(size - 2 * d, 14), ink), left(d, m)) for d, m, t in s["lines"]))
            shapes += box(5, "Number", (WIDE - side - 700000, HIGH - 480000, 700000, 260000), para(spans(str(n), 11, "8A837A"), ' algn="r">'))
        return f'<p:sld {ns}><p:cSld><p:spTree>{tree}{shapes}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
    ss = slides(text)[:80]
    pages = [slide(s, i) for i, s in enumerate(ss, 1)]
    colors = "".join(f"<a:{k}><a:srgbClr val=\"{v}\"/></a:{k}>" for k, v in (("dk1", ink), ("lt1", "FFFFFF"), ("dk2", "1F3B36"), ("lt2", "FAF8F4"), ("accent1", green), ("accent2", "E0A33E"), ("accent3", "7FB5A8"), ("accent4", "C8643C"), ("accent5", "5A7FA6"), ("accent6", "8A837A"), ("hlink", green), ("folHlink", "5A544C")))
    fonts = "".join(f'<a:{k}><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface="Nirmala UI"/></a:{k}>' for k in ("majorFont", "minorFont"))
    f3, ph = "".join('<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' for _ in range(3)), "".join(f'<a:ln w="{w}"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' for w in (6350, 12700, 19050))
    theme = (f'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Errand"><a:themeElements><a:clrScheme name="Errand">{colors}</a:clrScheme><a:fontScheme name="Errand">{fonts}</a:fontScheme><a:fmtScheme name="Errand"><a:fillStyleLst>{f3}</a:fillStyleLst><a:lnStyleLst>{ph}</a:lnStyleLst>'
             f'<a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst><a:bgFillStyleLst>{f3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')
    bg = f'<p:bg><p:bgPr>{fill("FFFFFF")}<a:effectLst/></p:bgPr></p:bg>'
    cmap = '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
    head = box(2, "Title", (side, 420000, wide, 800000), '<a:p><a:r><a:rPr lang="en-US"/><a:t>Title</a:t></a:r></a:p>', "b", '<p:ph type="title"/>')
    k = range(1, len(pages) + 1)
    main = "presentationml"
    drawings = {i: s["chart"] for i, s in enumerate(ss, 1) if s["chart"]}
    more = {}
    for i, c in drawings.items():
        more |= {f"ppt/charts/chart{i}.xml": drawn.chart(c, green, ink), f"ppt/charts/_rels/chart{i}.xml.rels": _rels(("rId1", "package", f"../embeddings/numbers{i}.xlsx")), f"ppt/embeddings/numbers{i}.xlsx": xlsx(drawn.sheet(c))}
    return _zip({"[Content_Types].xml": _types({**{f"ppt/charts/chart{i}.xml": "drawingml.chart" for i in drawings}, "ppt/presentation.xml": f"{main}.presentation.main", "ppt/slideMasters/slideMaster1.xml": f"{main}.slideMaster", "ppt/slideLayouts/slideLayout1.xml": f"{main}.slideLayout", "ppt/theme/theme1.xml": "theme", **{f"ppt/slides/slide{i}.xml": f"{main}.slide" for i in k}}),
                 "_rels/.rels": _rels(("rId1", "officeDocument", "ppt/presentation.xml")),
                 "ppt/_rels/presentation.xml.rels": _rels(("rId1", "slideMaster", "slideMasters/slideMaster1.xml"), ("rId2", "theme", "theme/theme1.xml"), *((f"rId{i + 9}", "slide", f"slides/slide{i}.xml") for i in k)),
                 "ppt/presentation.xml": f'<p:presentation {ns}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>' + "".join(f'<p:sldId id="{255 + i}" r:id="rId{i + 9}"/>' for i in k) + f'</p:sldIdLst><p:sldSz cx="{WIDE}" cy="{HIGH}"/><p:notesSz cx="{HIGH}" cy="9144000"/></p:presentation>',
                 "ppt/theme/theme1.xml": theme,
                 "ppt/slideMasters/slideMaster1.xml": f'<p:sldMaster {ns}><p:cSld>{bg}<p:spTree>{tree}{head}</p:spTree></p:cSld>{cmap}<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>',
                 "ppt/slideMasters/_rels/slideMaster1.xml.rels": _rels(("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), ("rId2", "theme", "../theme/theme1.xml")),
                 "ppt/slideLayouts/slideLayout1.xml": f'<p:sldLayout {ns} type="titleOnly"><p:cSld name="Title only"><p:spTree>{tree}{head}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>',
                 "ppt/slideLayouts/_rels/slideLayout1.xml.rels": _rels(("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")),
                 **{f"ppt/slides/slide{i}.xml": p for i, p in enumerate(pages, 1)}, **{f"ppt/slides/_rels/slide{i}.xml.rels": _rels(("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"), *((("rId2", "chart", f"../charts/chart{i}.xml"),) if i in drawings else ())) for i in k}, **more})


_TALK = re.compile(r"^\W*(?:here(?:['’]s| is| are)|sure|of course|certainly|okay|ok,|below is|i(?:['’]ve| have)? (?:assumed|wrote|made|kept|used)|let me know|if you|tell me|you can|feel free|would you|do you want|want me|opening hours can change|i can)\b", re.I)


def only_the_text(text: str) -> str:
    """A letter without "Here is your letter:" above it and "I assumed that ..." below it: that was said to the user, and does not belong in the file."""
    parts = re.split(r"\n\s*\n", text.strip())
    while len(parts) > 1 and len(parts[0]) < 220 and _TALK.match(plain(parts[0])) and not parts[0].lstrip().startswith(("#", "|", "-")):
        parts.pop(0)
    while len(parts) > 1 and len(parts[-1]) < 420 and _TALK.match(plain(parts[-1]).lstrip("(")) and not parts[-1].lstrip().startswith(("#", "|", "-")):
        parts.pop()
    while len(parts) > 1 and re.fullmatch(r"\s*(?:---+|\*\*\*+)\s*", parts[-1]):
        parts.pop()
    return "\n\n".join(parts)


def fits(kind: str, text: str) -> bool:
    """The answer can go into this file as it is. Otherwise a model has to put it in order first."""
    if kind in ("xlsx", "csv"):
        return any(b[0] in ("table", "li") for b in blocks(text))
    return kind != "pptx" or len(slides(only_the_text(text))) > 2


def make(kind: str, text: str, draw: bool = False) -> bytes:
    """draw: the answer was a chart in the chat, or one was asked for, so a Word file gets it too."""
    return {"docx": lambda t: docx(t, draw), "xlsx": xlsx, "pptx": pptx, "csv": as_csv, "md": str.encode}[kind](_BAD.sub("", text))


# ---- asked for in words
_FILE = (r"(?P<k>(?:ms[ -]?)?word|docx?|excel|xlsx?|spread ?sheet|power ?point|pptx?|slides?|slide ?show|slide ?deck|presentation|csv)")
_TO = {"docx": r"word|doc", "xlsx": r"excel|xls|spread", "pptx": r"power|ppt|slide|presentation", "csv": r"csv"}
_LEAD = r"^\W*(?:(?:please|pls|plz|ok(?:ay)?|now|and|can you|could you|will you|i (?:want|need)|give|make|convert|turn|save|export|download|put|send|get|change|create|me|do)\b[\s,]*)*"
_THAT = re.compile(_LEAD + r"(?:(?:it|this|that|the (?:answer|above|same|letter|table|list|plan|text|page|report|essay|story)|them|everything|all of (?:it|this|that))\s*(?:(?:to|for)\s+me\s+)?)?(?:(?:in|to|into|as|like)\s+)?(?:a|an|the)?\s*(?:ms\s+|microsoft\s+)?" + _FILE + r"(?:\s*(?:file|document|doc|sheet|format|version|form))*\s*(?:please|pls|plz|also|too|now)?\W*$", re.I)
_AS = re.compile(r"[\s,]+(?:and\s+)?(?:(?:give|send|save|make|download|export|put)\s+(?:it\s+|that\s+|this\s+)?(?:to me\s+|me\s+)?)?(?:in|as|into|to)\s+(?:an?\s+|the\s+)?(?:ms\s+|microsoft\s+)?" + _FILE + r"(?:\s*(?:file|document|doc|sheet|format|form))*\s*(?:please|pls|plz)?\W*$", re.I)
_LO = re.compile(r"[\s,]+(?:ms\s+|microsoft\s+)?" + _FILE + r"(?:\s*(?:file|document|doc|sheet|format|form))*\s*(?:lo|loo|mein|me|main|mai|la|ga|gaa|లో|में|ல்|ನಲ್ಲಿ)\b.{0,24}$", re.I)  # "... word file lo ivvu", "... excel me do"
_OF = re.compile(r"^\W*(?:(?:please|pls|plz|can you|could you|will you|i (?:want|need)(?: you to)?)\b[\s,]*)*(?:make|create|write|prepare|build|generate|give|design|do)\s+(?:me\s+)?(?:an?\s+|the\s+|some\s+)?(?P<how>(?:[\w-]+\s+){0,4}?)(?:ms\s+|microsoft\s+)?" + _FILE + r"(?:\s*(?:file|document|sheet|deck|presentation))*\s+(?:about|on|for|of|with|that|explaining|showing|to|comparing)\s+(?P<x>.{2,})$", re.I | re.S)
_NOT = re.compile(r"\b(?:open|read|summar\w+|explain|what|how|why|which|where|when|who|other|another|better|one|last|first|key|pass|cross|in other)\s+(?:an?\s+|the\s+)?(?:words?|word)\b|\b(?:\d+|few|some|many|single|simple\w*|own|simpler)\s+words?\b|\b(?:formula|macro|shortcut|function|vlookup|tutorial|app|online|website)\b", re.I)


def wants(text: str) -> dict | None:
    """"Make it a word file" is {kind, ask: ""}. "Make a ppt about the solar system" is {kind, ask: what to write first}."""
    t = " ".join(text.split())
    if len(t) > 700 or _NOT.search(t):
        return None
    kind = lambda k: next(a for a, b in _TO.items() if re.match(rf"(?:ms[ -]?)?(?:{b})", k, re.I))
    if m := _THAT.match(t):
        loose = m["k"].lower() in ("word", "slide", "slides", "doc", "presentation") and not re.search(rf"\b(?:in|to|into|as|like)\s+(?:an?\s+|the\s+)?(?:ms\s+|microsoft\s+)?{m['k']}|{m['k']}\s+(?:file|doc|format|version|form)|\b(?:it|this|that|them)\b", t, re.I)
        return None if loose else {"kind": kind(m["k"]), "ask": ""}
    if (m := _OF.match(t)) and re.fullmatch(r"(?:all\s+)?(?:these|those|the|this|that|your)\s+(?:above\s+)?(?:questions?|mcqs?|quiz|answers?|points|notes|table|list|text|recipe|letter|plan|email|essay|story|summary)(?:\s+above)?", m["x"].strip(" ."), re.I):
        return {"kind": kind(m["k"]), "ask": ""}
    if m := _OF.match(t):
        if re.search(r"\b(?:for|of)\s+me\b", m["x"]) and len(m["x"]) < 5:
            return None
        k = kind(m["k"])
        what = {"pptx": "slides", "xlsx": "a table", "csv": "a table", "docx": "a document"}[k]
        return {"kind": k, "ask": f"Write {what} about: {m['how']}{m['x']}" if not m["how"].strip() else f"Write {what}, {m['how'].strip()}: {m['x']}"}
    if (m := _LO.search(t)) and not re.search(r"\b(?:give|send|make|show|tell|help|teach)\s+me\b\W*$", t[:m.end("k") + 12], re.I):
        ask = t[:m.start()].strip(" ,")
        return {"kind": kind(m["k"]), "ask": "" if len(ask.split()) < 2 else ask}
    if (m := _AS.search(t)) or (m := _MIDDLE.search(t)):  # "... as a word file, with numbers"
        ask = " ".join(v for v in (t[:m.start()].strip(" ,"), m.groupdict().get("more")) if v)
        return {"kind": kind(m["k"]), "ask": ask} if len(ask.split()) > 2 and re.match(r"\W*(?:please |can you |could you )?(?:make|write|create|draft|prepare|give|list|plan|compare|build|generate|show|put|i need|i want)\b", ask, re.I) else None
    return None


_MIDDLE = re.compile(_AS.pattern.removesuffix(r"\W*$") + r"[\s,]+(?P<more>(?:and\s+)?(?:with|including|include|add|keep|covering|using|about|on|for|of|in|that|which)\b.{3,300})$", re.I)
_DENIES = re.compile(r"\b(?:can(?:['’]?t|not)|(?:am|['’]m) (?:not able|unable) to|do(?:n['’]t| not) have (?:the ability|a way) to)\s+(?:\w+ ){0,3}?(?:create|make|generate|produce|attach|send|export|save|provide)\b[^.\n]{0,40}\b(?:word|docx?|excel|xlsx|power ?point|pptx?|csv|spreadsheets?|files?|slides?)\b", re.I)


def denied(text: str, asked: str) -> dict | None:
    """The model says that it cannot make files, and one was asked for: it is made after all."""
    if len(asked) > 700 or not _DENIES.search(text[:400]) or not (m := re.search(_FILE.replace("|slides?|", "|").replace("(?:ms[ -]?)?word", "(?:ms[ -]?)?word(?= (?:file|doc))"), asked, re.I)):
        return None
    return {"kind": next(a for a, b in _TO.items() if re.match(rf"(?:ms[ -]?)?(?:{b})", m["k"], re.I)), "ask": asked}


CHANGE = re.compile(r"^\W*(?:(?:please|pls|plz|can you|could you|now|and|ok(?:ay)?|also)\b[\s,]*)*(?:add|remove|delete|drop|change|replace|make (?:it|them|the|each|every|all)|shorten|translate|more|less|fewer|include|put|rename|fix|correct|update|rewrite|simplify|expand|(?:in|into) (?:english|hindi|telugu|tamil|kannada|malayalam|marathi|bengali|gujarati|urdu|punjabi))\b(?!.*\b(?:cart|my (?:\w+ )?list|home page|panel)\b).{0,200}$", re.I | re.S)
HOW = {
    "docx": "The answer becomes a Word file. Write only the document itself, complete, with a # title and ## headings where they help. No words to the user before or after it. If figures belong side by side, such as years or shares, put them into a Markdown table with the unit in the header; if the user wants a chart, do that with a heading above it that has the word chart in it: it is drawn from the table.",
    "xlsx": "The answer becomes an Excel file. Write one table in Markdown, with a clear header row, one thing in each cell, and plain numbers in the cells with amounts. Fill every cell. Nothing before or after the table except one ## heading above it.",
    "pptx": "The answer becomes a PowerPoint file. Start with # and the title, then one line that says what it is about. Then 6 to 9 slides: each one ## and a short title, and below it 3 to 5 points that start with -, each one full but short sentence with a fact in it. If you have 3 to 8 figures of one kind that belong side by side, such as years, shares or amounts, give them a slide of their own: ## and a title, then a Markdown table with two columns, the name or year and the plain number, all in the same unit, with that unit in the header, and below it one short sentence about what stands out. Figures in different units, such as calories and grams, go into points instead, each with its unit. It is drawn as a chart. No other pictures, no notes, no words to the user before or after.",
}
_NUMBER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20}
_COUNT = re.compile(r"\b(?P<n>\d{1,2}|" + "|".join(_NUMBER) + r")(?:\s*(?:to|-|–)\s*\d{1,2})?[ -]+(?:page |short |simple )?(?:slides?|pages?)\b", re.I)


def how_many(text: str, change: bool = False) -> int:
    """The number of slides that was asked for, or 0. "Add 2 slides" is not the number of all of them."""
    m = _COUNT.search(text)
    if not m or change and not re.search(r"\b(?:make (?:it|this|them|the \w+)|only|just|in total|altogether|down to|reduce|shorten|cut)\b", text[:m.start()], re.I) or re.search(r"\b(?:add|more|another|extra|of|last|first)\s+$", text[:m.start()], re.I):
        return 0
    n = _NUMBER.get(m["n"].lower()) or int(m["n"])
    return n if 1 <= n <= 30 else 0


def headings(text: str) -> int:
    """How many slides a text has, before long ones are cut in two."""
    return max(1, len({re.sub(r"(?: \(\d+\)|: in figures)$", "", s["title"]) for s in slides(text)}))


def how(kind: str, n: int = 0) -> str:
    """What the model is told about the kind of file. n: that many slides, with the first one."""
    if kind != "pptx" or not n:
        return HOW[kind]
    if n == 1:
        return "The answer becomes a PowerPoint file with one single slide. Write # and a title, and below it 3 to 6 points that start with -, each one full but short sentence with a fact in it. No ## headings, no words to the user before or after."
    return HOW[kind].replace("Then 6 to 9 slides: each one", f"The user wants {n} slides. This first one counts, so exactly {n - 1} more follow, and no others: each one").replace("give them a slide of their own", "give them one of these slides")


HOW["csv"] = HOW["xlsx"].replace("an Excel file", "a CSV file")
