"""A chart from the numbers that are there: in the answer above, in the message, or in a table that the model writes for it. The screen draws it, so no number is ever read off a picture."""
import re

from . import make
from .files import number

_KIND = r"(?:(?P<k>bar|line|pie|column|area|donut|doughnut|trend)\s+)?(?:charts?|graphs?|plots?|diagrams?)"
_LEAD = r"^\W*(?:(?:please|pls|plz|ok(?:ay)?|now|and|also|can you|could you|will you|i (?:want|need)(?: to see)?|let me see|give|show|make|draw|create|display|put|turn|convert|see|get|do|visuali[sz]e|compare|plot|chart|graph|me|us)\b[\s,]*)*"
_IT = r"(?:it|this|that|these|those|them|the (?:above|same|table|numbers?|data|figures?|answer|list|results?|values?|comparison)(?: above)?|everything)"
_THAT = re.compile(_LEAD + rf"(?:{_IT}\s*)?(?:(?:as|in|into|to|on|with|using|like)\s+)?(?:an?\s+|the\s+)?(?:simple\s+|nice\s+)?{_KIND}(?:\s+(?:of|for|from|with)\s+{_IT})?\s*(?:please|pls|also|too|now|instead)?\W*$", re.I)
_PLOT = re.compile(rf"^\W*(?:(?:please|pls|can you|could you|now|and)\b[\s,]*)*(?:plot|graph|chart|visuali[sz]e)\s+{_IT}\W*$", re.I)
_OF = re.compile(_LEAD + rf"(?:an?\s+|the\s+)?(?:simple\s+|nice\s+)?{_KIND}\s+(?:of|for|about|showing|comparing|that shows|with|on|from)\s+(?P<x>.{{3,600}})$", re.I | re.S)
_NOT = re.compile(r"\b(?:what|how|why|which|when|explain|define|meaning|flow|org\w*|birth|kundli|diet|seat\w*|music|song|billboard|gantt|mind|eye|feelings|chore|colou?r|size|excel|sheets?|word|ppt|venn|circuit|ray|labell?ed|er|uml|class diagram|api|open|download|app|website|code|python|matplotlib|js)\b|\by\s*=|\bf\s*\(|\^|\bsin\b|\bcos\b|\b(?:anatomy|heart|cell|brain|plant|body)\b|\btop (?:charts|songs)\b", re.I)
_PAIR = re.compile(r"(?:^|[,;\n]|\band\b)\s*(?:[-*•]\s*)?(?P<n>[^\d,;:=\n\x00][^,;:=\n\x00]{0,38}?)\s*(?:[:=–-]|\bis\b|\bwas\b)?\s*(?P<v>(?:₹|rs\.?\s?|\$|€|£)?\s?-?\d[\d,\x00]*(?:\.\d+)?\s?(?:%|k\b|lakhs?\b|crores?\b|cr\b)?)(?=\s*(?:$|[,;\n.]|\band\b))", re.I)


_MONTH = r"(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*"


def wants(text: str) -> dict | None:
    """{kind, rows, ask}: rows if the numbers stand in the message, ask if a model has to write them down first."""
    t = text.strip()
    kind = lambda k: "line" if (k or "").lower() in ("line", "trend", "area") else "bar" if k else ""
    if len(t) > 900 or _NOT.search(re.split(r"[:\n]", t)[0][:160]):
        return None
    if m := _THAT.match(t):
        return {"kind": kind(m["k"]), "rows": [], "ask": ""}
    if _PLOT.match(t):
        return {"kind": "", "rows": [], "ask": ""}
    if (m := re.match(r"(?s)(?P<x>.{8,700}?)[.;,!\n]\s*(?:and\s+|then\s+)*(?P<ask>[^.;,!\n]{4,60}?)\W*$", t)) and (k := _THAT.match(m["ask"]) or _PLOT.match(m["ask"])):  # "rent 8000, food 6000. Make a chart"
        name, _, tail = m["x"].partition(":")
        if len(rows := pairs(tail or m["x"])) > 1:
            return {"kind": kind(k.groupdict().get("k")), "rows": rows, "ask": m["x"], "name": re.sub(r"^\W*(?:these are |here are |this is )?(?:my |our |the )?", "", name, flags=re.I).strip() if tail else ""}
    if m := _OF.match(t):
        x = m["x"].strip(" .!?")
        name, _, tail = x.partition(":")
        rows = pairs(tail if tail else x)
        if len(rows) < 2:
            rows = []
        return {"kind": kind(m["k"]), "rows": rows, "ask": x, "name": (name if tail else "").strip()}
    return None


def pairs(text: str) -> list[tuple[str, str]]:
    """"rent 8000, food 6000 and travel 3,000" """
    text = re.sub(r"(?<=\d),(?=\d{2,3}(?:\D|$))", "\x00", text)
    out = [(m["n"].strip(" -–"), " ".join(m["v"].replace("\x00", ",").split())) for m in _PAIR.finditer(text)]
    if len(out) > 2 and (m := re.fullmatch(rf".*\bin ({_MONTH})", out[0][0], re.I)) and re.fullmatch(_MONTH, out[1][0], re.I):
        out[0] = (m[1], out[0][1])  # "sales in jan 100, feb 120"
    return [(a[:1].upper() + a[1:], b) for a, b in out if re.search(r"[^\W\d_]", a)][:40]


def table(rows: list, head: tuple[str, ...] = ("Item", "Amount")) -> str:
    cell = lambda c: str(c).replace("|", "/")
    return "\n".join(["| " + " | ".join(map(cell, head)) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(cell, r)) + " |" for r in rows)])


def amounts(cells: list[str]) -> int:
    return sum(number(re.sub(r"^(?:about|around|approx\.?|~)\s*|\s*(?:%|k|lakhs?|crores?|cr|million|billion|[a-z]{1,8})$", "", c.strip(), flags=re.I)) is not None for c in cells)


def above(text: str) -> str:
    """The table of an answer that can be drawn, or its list of names and amounts as a table."""
    best = ""
    for b in make.blocks(text):
        if b[0] == "table" and len(b[1]) > 2 and any(amounts([r[c] for r in b[1][1:]]) >= max(2, (len(b[1]) - 1) * .75) for c in range(1, len(b[1][0]))):
            best = table(b[1][1:], tuple(b[1][0]))
    if best:
        return best
    items = [make.plain(b[3]) for b in make.blocks(text) if b[0] == "li"]
    rows = [p for i in items if len(p := re.split(r"\s*(?::|\s[–—-]\s|=)\s*", i, maxsplit=1)) == 2 and amounts([re.split(r"\s+\(|,\s|;\s", p[1])[0]])]
    return table([(p[0], re.split(r"\s+\(|,\s|;\s", p[1])[0]) for p in rows]) if len(rows) > 1 and len(rows) >= len(items) * .6 else ""


HOW = ("Write one Markdown table for a chart: the first column holds the names or the years, the other one or two columns hold plain numbers in one unit, and the unit stands in the header. 3 to 12 rows. "
       "Below it one sentence that says what stands out. Nothing before the table, no picture, no words about a chart.")
FROM_ABOVE = "Take the numbers from what was said above, and only those. If there are none, answer only: NONE"


def known(text: str, said: str) -> bool:
    """Every number of the table was said before."""
    have = {n for x in re.findall(r"\d[\d,]*(?:\.\d+)?", said) if (n := number(x)) is not None}
    cells = [c for b in make.blocks(text) if b[0] == "table" for r in b[1][1:] for c in r[1:]]
    return bool(cells) and all(number(x) in have for c in cells for x in re.findall(r"\d[\d,]*(?:\.\d+)?", c))
