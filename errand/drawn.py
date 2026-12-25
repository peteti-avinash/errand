"""Real charts inside a PowerPoint file, from a table of names and amounts. They stay charts: a click in PowerPoint opens the numbers, and the colours can be changed there."""
import re
from xml.sax.saxutils import escape

_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
_TIME = re.compile(rf"(?:(?:19|20)\d\d(?:[-/]\d{{1,4}}){{0,2}}(?:\s?\(?(?:est|proj|e|p)[a-z.]*\)?)?|\d{{1,2}}[-/ ](?:\d{{1,2}}|{_MONTH})(?:[-/ ,]+\d{{2,4}})?|{_MONTH}(?:[ ,'’-]+\d{{1,4}})?|(?:q|quarter|week|day|month|year|class|grade)\s?-?\d{{1,3}}|(?:mon|tues?|wed(?:nes)?|thur?s?|fri|sat(?:ur)?|sun)(?:day)?|(?:19|20)\d\ds)", re.I)
_SIZE = {"k": 1e3, "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "m": 1e6, "mn": 1e6, "million": 1e6, "cr": 1e7, "crore": 1e7, "crores": 1e7, "b": 1e9, "bn": 1e9, "billion": 1e9}
_AMOUNT = re.compile(r"(?:about |approx\.? |around |~|≈)?(\()?([-−+])?\s*(₹|\$|€|£|¥|rs\.?|inr|usd|eur)?\s*([-−])?(\d[\d,]*(?:\.\d+)?|\.\d+)\s*(k|thousand|lakhs?|m|mn|million|cr|crores?|b|bn|billion)?\b\s*(%|₹|€|[a-z][a-z²³/]*(?: [a-z]+)?)?\.?\)?", re.I)
_NOT = re.compile(r"(?:#|id|no\.?|s\.?\s?no\.?|sl\.?\s?no\.?|rank|position|phone|mobile|pin(?: ?code)?|zip|code|roll no\.?|serial.*|row|slide|page)", re.I)
_SUM = re.compile(r"\W*(?:grand |sub)?-?\s?(?:total|sum|average|overall|remaining|balance)\b", re.I)
_PIECES = ("257DE0", "F47230", "00B894")  # the colours of the charts in the chat, checked for people who cannot tell red from green
NS = 'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"'


def amount(cell: str) -> tuple[float, str, str] | None:
    """(number, k or crore, unit). "8–10" and "2027" next to a name are not amounts."""
    s = cell.strip()
    m = _AMOUNT.fullmatch(s)
    if not m or _TIME.fullmatch(s) or re.fullmatch(_MONTH, m[7] or "", re.I):
        return None
    v = float(m[5].replace(",", ""))
    unit = re.sub(r"^(?:rs\.?|inr)$", "₹", (m[3] or m[7] or "").lower()).replace("usd", "$").replace("eur", "€")
    return (-v if m[1] or m[2] in ("-", "−") or m[4] else v), (m[6] or "").lower(), unit


def chart_of(rows: list[list[str]]) -> dict | None:
    """{names, series: [(name, numbers)], format, line, left} if the whole table can be read off a chart: names or years, and up to three columns of the same kind of amount."""
    if len(rows) < 3 or not 2 <= len(rows[0]) <= 4 or any(len(r) != len(rows[0]) for r in rows):
        return None
    head, body = rows[0], [r for r in rows[1:] if not _SUM.match(r[0])]
    left = "; ".join(f"{r[0]}: {', '.join(r[1:])}" for r in rows[1:] if _SUM.match(r[0]))
    if not 2 <= len(body) <= 12 or any(not r[0].strip() or len(r[0]) > 44 for r in body) or any(_NOT.fullmatch(h.strip()) for h in head):
        return None
    if len({(re.search(r"\(([^()]*)\)\s*$", h) or [""])[0].lower() for h in head[1:]}) > 1:
        return None  # people and square kilometres have no scale in common
    if (food := [bool(re.search(r"\b(?:calories|kcal|energy)\b", r[0], re.I)) for r in body]) and any(food) and any(re.search(r"\b(?:protein|fats?|fib(?:er|re)|sugar|carb\w*|sodium|salt)\b", r[0], re.I) for r in body):
        return None  # calories next to grams: such bars say nothing
    cells = [[amount(r[c]) for r in body] for c in range(1, len(head))]
    if any(x is None for col in cells for x in col):
        return None
    units, sizes = {x[2] for col in cells for x in col}, {x[1] for col in cells for x in col}
    if len(units) > 1:
        return None
    size, unit = sizes.pop() if len(sizes) == 1 else None, units.pop()
    values = [[x[0] * (1 if size is not None else _SIZE.get(x[1], 1)) for x in col] for col in cells]
    tops = [max(map(abs, v)) for v in values]
    if not min(tops) or max(tops) / min(tops) > 12:
        return None  # one of them would be a flat line
    whole = all(v == int(v) for col in values for v in col)
    before, after = (unit, size or "") if unit in ("₹", "$", "€", "£", "¥") else ("", " ".join(x for x in (size or "", unit) if x))
    quote = lambda s: f'"{s}"' if s else ""
    code = quote(before) + ("#,##0" if whole else "#,##0.0#") + quote("%" if after == "%" else f" {after}" if after else "")
    names = [re.sub(r"(?<=\w)[*†‡]+$", "", r[0].strip()) for r in body]  # "2023*" has a note below the table
    times = len(body) > 2 and all(_TIME.fullmatch(n) for n in names)
    steps = {int(b) - int(a) for a, b in zip(names, names[1:])} if times and all(re.fullmatch(r"\d{4}", n) for n in names) else {1}
    return {"names": names, "series": [(h.strip() or "Amount", v) for h, v in zip(head[1:], values)], "format": code, "times": times, "line": times and len(steps) == 1, "left": left}  # with uneven years the slope of a line would mislead


def shape(d: dict) -> str:
    """A line for years and months, columns for uneven years or a few short names, bars that lie down for the rest."""
    return "line" if d["line"] else "columns" if d["times"] or len(d["names"]) <= 6 and max(map(len, d["names"])) <= 14 else "bars"


def written(code: str, v: float) -> str:
    """A number as the format of the chart shows it."""
    m = re.fullmatch(r'(?:"([^"]*)")?#,##0(\.0#)?(?:"([^"]*)")?', code)
    n = f"{abs(v):,.0f}" if not m[2] else re.sub(r"(\.\d)0$", r"\1", f"{abs(v):,.2f}")
    return f"{'-' * (v < 0)}{m[1] or ''}{n}{m[3] or ''}"


def says(d: dict) -> str:
    """The chart in words, for people who cannot see it."""
    return "Chart. " + " ".join(f"{n}: " + ", ".join(f"{a} {v:,.10g}" for a, v in zip(d["names"], vs)) + "." for n, vs in d["series"])


def what(d: dict, title: str) -> str:
    """What the numbers are, such as "Population (million)", to stand above a chart that has no legend."""
    name = d["series"][0][0]
    return "" if len(d["series"]) > 1 or re.fullmatch(r"(?:amount|value|number|figure|count|total)s?", name, re.I) or name.casefold() == title.casefold() else name


def sheet(d: dict) -> str:
    """The numbers behind it as a table, for the workbook that PowerPoint opens."""
    cell = lambda s: s.replace("|", "/")
    return "## Data\n\n| | " + " | ".join(cell(n) for n, _ in d["series"]) + " |\n|" + "---|" * (len(d["series"]) + 1) + "\n" + "\n".join(f"| {cell(a)} | " + " | ".join(f"{vs[i]:.10g}" for _, vs in d["series"]) + " |" for i, a in enumerate(d["names"]))


def chart(d: dict, color: str, ink: str, scale: float = 1) -> str:
    """The chart part of the file: bars that lie down for names, a line for years and months."""
    n, many = len(d["names"]), len(d["series"]) > 1
    colors = _PIECES if many else (color,)
    fill = lambda c: f'<a:solidFill><a:srgbClr val="{c}"/></a:solidFill>'
    text = lambda size, c, bold=0: f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{round(size * scale / 50) * 50}" b="{bold}">{fill(c)}<a:latin typeface="Calibri"/><a:cs typeface="Nirmala UI"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
    code = escape(d["format"], {'"': "&quot;"})
    upright = shape(d) == "columns"
    labels = n * len(d["series"]) <= 24
    small = 1600 if n * len(d["series"]) <= 8 else 1300
    sers = ""
    for i, (name, values) in enumerate(d["series"]):
        col, c = chr(66 + i), colors[i]
        show = (f'<c:dLbls><c:numFmt formatCode="{code}" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>{text(small, ink)}<c:dLblPos val="{"t" if d["line"] else "outEnd"}"/>' if labels else "<c:dLbls>") + f'<c:showLegendKey val="0"/><c:showVal val="{int(labels)}"/><c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>'
        look = f'<c:spPr><a:ln w="31750" cap="rnd">{fill(c)}<a:round/></a:ln></c:spPr><c:marker><c:symbol val="circle"/><c:size val="8"/><c:spPr>{fill(c)}<a:ln w="12700">{fill("FFFFFF")}</a:ln></c:spPr></c:marker>' if d["line"] else f'<c:spPr>{fill(c)}</c:spPr><c:invertIfNegative val="0"/>'
        points = lambda vs: "".join(f'<c:pt idx="{k}"><c:v>{escape(str(v))}</c:v></c:pt>' for k, v in enumerate(vs))
        sers += (f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/><c:tx><c:strRef><c:f>Data!${col}$1</c:f><c:strCache><c:ptCount val="1"/>{points([name])}</c:strCache></c:strRef></c:tx>{look}{show}'
                 f'<c:cat><c:strRef><c:f>Data!$A$2:$A${n + 1}</c:f><c:strCache><c:ptCount val="{n}"/>{points(d["names"])}</c:strCache></c:strRef></c:cat>'
                 f'<c:val><c:numRef><c:f>Data!${col}$2:${col}${n + 1}</c:f><c:numCache><c:formatCode>{code}</c:formatCode><c:ptCount val="{n}"/>{points(f"{v:.10g}" for v in values)}</c:numCache></c:numRef></c:val>' + ('<c:smooth val="0"/>' if d["line"] else "") + "</c:ser>")
    axes = '<c:axId val="111"/><c:axId val="222"/>'
    body = f'<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{sers}<c:marker val="1"/>{axes}</c:lineChart>' if d["line"] else f'<c:barChart><c:barDir val="{"col" if upright else "bar"}"/><c:grouping val="clustered"/><c:varyColors val="0"/>{sers}<c:gapWidth val="{70 if n > 3 else 110}"/><c:overlap val="{-6 if many else 0}"/>{axes}</c:barChart>'
    low = min(v for _, vs in d["series"] for v in vs)
    high = max(v for _, vs in d["series"] for v in vs)
    zero = '<c:min val="0"/>' if low >= 0 and (not d["line"] or low < high * .6) else ""  # bars always start at nothing
    flat = not d["line"] and not upright
    hair = lambda c: f'<c:spPr><a:ln w="9525">{fill(c)}</a:ln></c:spPr>'
    cat = (f'<c:catAx><c:axId val="111"/><c:scaling><c:orientation val="{"maxMin" if flat else "minMax"}"/></c:scaling><c:delete val="0"/><c:axPos val="{"l" if flat else "b"}"/><c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="low"/>{hair("CFC8BD")}{text(1600 if n < 8 else 1300, ink)}'
           '<c:crossAx val="222"/><c:crosses val="autoZero"/><c:auto val="0"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="1"/></c:catAx>')
    val = (f'<c:valAx><c:axId val="222"/><c:scaling><c:orientation val="minMax"/>{zero}</c:scaling><c:delete val="{int(labels)}"/><c:axPos val="{"b" if flat else "l"}"/>' + ("" if labels else f'<c:majorGridlines>{hair("E8E3DA")}</c:majorGridlines>') + f'<c:numFmt formatCode="{code}" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{text(1300, "5A544C")}'
           '<c:crossAx val="111"/><c:crosses val="autoZero"/><c:crossBetween val="between"/></c:valAx>')
    legend = f'<c:legend><c:legendPos val="t"/><c:overlay val="0"/>{text(1500, ink)}</c:legend>' if many else ""
    return (f'<c:chartSpace {NS} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>{body}{cat}{val}</c:plotArea>{legend}'
            '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr><c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>')
