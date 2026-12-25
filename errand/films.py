"""New films in the cinema: "movies releasing this week in telugu". The search engines refuse such questions often, and one answer copied a list of made-up dates.
Wikipedia keeps a dated list for every language and year, each film with a newspaper as its source."""
import datetime as dt
import html
import re
import time
from html.parser import HTMLParser

import httpx

URL, KEEP = "https://en.wikipedia.org/w/api.php", 6 * 3600
LANGS = {"Telugu": r"telugu|tollywood", "Hindi": r"hindi|bollywood", "Tamil": r"tamil|kollywood", "Kannada": r"kannada|sandalwood", "Malayalam": r"malayalam|mollywood", "American": r"english|hollywood|american"}
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
_FILM = re.compile(r"\b(?:movies?|films?|cinemas?|movie releases|film releases)\b", re.I)
_NEW = re.compile(r"\b(?:releas\w+|new|latest|recent|upcoming|coming|out|in (?:the )?(?:theat(?:er|re)s?|cinemas?)|playing|running)\b", re.I)
_SPAN = re.compile(rf"\b(?:(?P<day>today|tomorrow)|(?:on\s+)?(?:(?P<which>this|next|coming|last)\s+)?(?P<unit>weekend|week|month|friday)|(?P<soon>soon|upcoming|coming)|(?:on\s+)?(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<m>{'|'.join(_MONTHS)})|(?:in\s+)?(?P<mon>{'|'.join(_MONTHS)})(?:\s+(?P<y>20\d\d))?)\b", re.I)
_LEFT = re.compile(r"\b(?:what|whats|which|are|is|the|a|an|all|any|some|list|of|show|tell|give|me|please|pls|there|in|on|for|to|be|being|will|get|getting|and|or|now|right|currently|do|does|we|have|good|this|new|language|theat(?:er|re)s?|theatrical|india|date|dates|can|you|how|about|ok|also|then|i|watch|see|going|s|big)\b|[^\w]+", re.I)


def read(text: str, last: dict | None = None, home: str = "in", today: dt.date | None = None) -> dict | None:
    """{langs, a, b, when}: the languages, the first and the last day, and how that is said."""
    t, today = " ".join(text.replace("’", "'").split()), today or dt.date.today()
    langs = [k for k, rx in LANGS.items() if re.search(rf"\b(?:{rx})\b", t, re.I)]
    span = _SPAN.search(t)
    if len(t) > 110 or not last and not ((_FILM.search(t) or re.search(r"\breleases\b", t, re.I)) and (_NEW.search(t) or span and (span["mon"] or span["unit"] or span["day"] or span["d"]))):
        return None
    if last and not (langs or span):
        return None
    rest = _SPAN.sub(" ", re.sub("|".join(rf"\b(?:{rx})\b" for rx in LANGS.values()), " ", t, flags=re.I))
    if _LEFT.sub("", _NEW.sub(" ", _FILM.sub(" ", rest))):
        return None  # "by prabhas", "on netflix", "near me": another question
    if not span:
        if last:
            return {**last, "langs": langs}
        fresh = re.search(r"\b(?:new|latest|recent|out|playing|running|in (?:the )?(?:theat|cinema))", t, re.I) and not re.search(r"\breleasing\b", t, re.I)
        a, b, when = (today - dt.timedelta(13), today + dt.timedelta(6), "in the last two weeks and the next days") if fresh else (today, today + dt.timedelta(30), "in the next 30 days")
    else:
        g = {k: (v or "").lower() for k, v in span.groupdict().items()}
        monday = today - dt.timedelta(today.weekday())
        if g["day"]:
            a = b = today + dt.timedelta(g["day"] == "tomorrow")
            when = g["day"]
        elif g["unit"] in ("week", "weekend"):
            first = monday + dt.timedelta(7 * ((g["which"] == "next") - (g["which"] == "last")))
            a, b, when = first + dt.timedelta(4 * (g["unit"] == "weekend")), first + dt.timedelta(6), f"{g['which'] if g['which'] in ('next', 'last') else 'this'} {g['unit']}"
        elif g["unit"] == "friday":
            a = b = today + dt.timedelta((4 - today.weekday()) % 7 + 7 * (g["which"] == "next") - 7 * (g["which"] == "last"))
            when = "on Friday"
        elif g["d"]:
            m = _MONTHS.index(g["m"]) + 1
            try:
                a = b = dt.date(today.year + (m < today.month - 6), m, int(g["d"]))
            except ValueError:
                return None
            when = f"on {a.day} {a:%B}"
        elif g["soon"]:
            a, b, when = today, today + dt.timedelta(30), "in the next 30 days"
        else:
            if g["unit"] == "month":
                n = today.month - 1 + (g["which"] == "next") - (g["which"] == "last")
                y, m = today.year + n // 12, n % 12 + 1
            else:
                m = _MONTHS.index(g["mon"]) + 1
                y = int(g["y"] or today.year + (m < today.month - 6))
            a, b = dt.date(y, m, 1), dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(1)
            when = f"in {a:%B}" + (f" {y}" if y != today.year else "")
    return {"langs": langs or (last or {}).get("langs") or (["Telugu", "Hindi"] if home == "in" else ["American"]), "a": a.isoformat(), "b": b.isoformat(), "when": when}


class _Tables(HTMLParser):
    """The tables of a page, each a list of rows of [text, rowspan, colspan]."""

    def __init__(self) -> None:
        super().__init__()
        self.tables, self.open, self.cell, self.skip = [], [], None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "sup"):
            self.skip += 1
        elif tag == "table":
            self.open.append([])
            self.tables.append(self.open[-1])
        elif tag == "tr" and self.open:
            self.open[-1].append([])
        elif tag in ("td", "th") and self.open and self.open[-1]:
            n = lambda k: min(int(m[0]) if (m := re.search(r"\d+", a.get(k) or "")) else 1, 400)
            self.cell = ["", n("rowspan") or 1, n("colspan") or 1]
            self.open[-1][-1].append(self.cell)
        elif tag in ("br", "li") and self.cell:
            self.cell[0] += "\n"

    def handle_endtag(self, tag):
        if tag in ("style", "script", "sup"):
            self.skip = max(0, self.skip - 1)
        elif tag == "table" and self.open:
            self.open.pop()
            self.cell = None
        elif tag in ("td", "th"):
            self.cell = None

    def handle_data(self, data):
        if self.cell and not self.skip:
            self.cell[0] += data


def films(page: str, year: int) -> list[dict]:
    """[{day, title, by, cast}] of one year's list."""
    p, out = _Tables(), []
    p.feed(page)
    for table in p.tables:
        head = [re.sub(r"\W+", " ", c[0]).strip().lower() for c in table[0]] if table else []
        if head[:2] != ["opening", "title"]:
            continue
        down: dict[int, list] = {}  # column: [text, rows still to go]
        for row in table[1:]:
            cells, col, todo = {}, 0, list(row)
            while todo or col in down:
                if col in down:
                    cells[col] = down[col][0]
                    down[col][1] -= 1
                    if not down[col][1]:
                        del down[col]
                    col += 1
                    continue
                text, rows, cols = todo.pop(0)
                for _ in range(cols):
                    cells[col] = text
                    if rows > 1:
                        down[col] = [text, rows - 1]
                    col += 1
            month = next((i for i, m in enumerate(_MONTHS, 1) if re.sub(r"[^a-z]", "", cells.get(0, "").lower())[:3] == m[:3]), 0)
            day = re.search(r"\d{1,2}", cells.get(1, ""))
            line = lambda x: " ".join(html.unescape(re.sub(r"\[\w+\]", "", x)).split())
            if not month or not day or not line(cells.get(2, "")):
                continue
            names = lambda x: ", ".join(n for n in (line(y).strip(" ,") for y in re.split(r"[\n,]", x)) if n)
            by, cast = names(cells.get(3, "")), names(cells.get(4, ""))
            if "cast and crew" in head:  # "Zak Hilditch (director/screenplay); Daisy Ridley, Brenton Thwaites"
                crew, _, cast = line(cells.get(4, "")).partition(";")
                by, cast = (m[1].strip() if (m := re.match(r"(.+?)\s*\(director", crew)) else ""), names(cast.rpartition(";")[2] or cast)
            try:
                out.append({"day": dt.date(year, month, int(day[0])).isoformat(), "title": line(cells[2]), "by": by, "cast": ", ".join(cast.split(", ")[:3])})
            except ValueError:
                continue
    return sorted(out, key=lambda f: f["day"])


async def _year(c: httpx.AsyncClient, lang: str, year: int, kept: dict) -> list[dict]:
    if (old := kept.get((lang, year))) and time.time() - old[0] < KEEP:
        return old[1]
    r = await c.get(URL, params={"action": "parse", "page": f"List of {lang} films of {year}", "prop": "text", "format": "json", "formatversion": "2", "redirects": "1", "disableeditsection": "1"})
    r.raise_for_status()
    got = r.json()
    rows = films(got["parse"]["text"], year) if "parse" in got else []  # there is no list for that year yet
    kept[(lang, year)] = (time.time(), rows)
    return rows


async def answer(q: dict, transport=None, kept: dict | None = None, today: dt.date | None = None) -> tuple[str, str] | None:
    """What is said, and the address of the first list. None: there is no list with films in it."""
    a, b, today = dt.date.fromisoformat(q["a"]), dt.date.fromisoformat(q["b"]), today or dt.date.today()
    kept, said, any_ = {} if kept is None else kept, [], False
    async with httpx.AsyncClient(timeout=12, transport=transport, headers={"User-Agent": "errand/1.0"}) as c:
        for lang in q["langs"][:3]:
            rows = [f for y in sorted({a.year, b.year}) for f in await _year(c, lang, y, kept)]
            any_ = any_ or bool(rows)
            fits, name = [f for f in rows if q["a"] <= f["day"] <= q["b"]], "Hollywood" if lang == "American" else lang
            say = lambda d: f"{d:%a} {d.day} {d:%b}"
            days = f"({say(a)} to {say(b)})" if a != b else f"({say(a)})"
            if not fits:
                after = next((f for f in rows if f["day"] > max(q["b"], today.isoformat())), None)
                said.append(f"Wikipedia lists no {name} film {q['when']} {days}." + (f" The next one is **{after['title']}** on {say(dt.date.fromisoformat(after['day']))}." if after else ""))
                continue
            line = lambda f: f"- {say(dt.date.fromisoformat(f['day']))}: **{f['title']}**" + (f", with {f['cast']}" if f["cast"] else "") + (f" (director: {f['by']})" if f["by"] else "")
            said.append(f"{name} films {q['when']} {days}:\n\n" + "\n".join(map(line, fits[:15])) + (f"\n- and {len(fits) - 15} more" if len(fits) > 15 else ""))
    if not any_:
        return None
    return "\n\n".join(said) + "\n\nFrom Wikipedia's lists. A date can still change.", f"https://en.wikipedia.org/wiki/List_of_{q['langs'][0]}_films_of_{a.year}"
