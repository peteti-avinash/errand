"""Public holidays and festivals from the free calendar that Google keeps for each country: "is tomorrow a holiday?", "when is Diwali?", "long weekends in 2027".

The whole calendar is fetched once a week and kept. Nothing about the user is sent, only which country's calendar it is."""
import datetime as dt
import json
import os
import re
import time
from pathlib import Path

import httpx

from .days import _FEASTS, DAYS, MONTHS, date_of, long

URL = "https://calendar.google.com/calendar/ical/en.{}%23holiday%40group.v.calendar.google.com/public/basic.ics"
LANDS = {"in": ("indian", "India"), "co.uk": ("uk", "the United Kingdom"), "de": ("german", "Germany"), "fr": ("french", "France"), "it": ("italian", "Italy"), "es": ("spain", "Spain"), "co.jp": ("japanese", "Japan"),
         "ca": ("canadian", "Canada"), "ae": ("ae", "the Emirates"), "sg": ("singapore", "Singapore"), "com.au": ("australian", "Australia"), "us": ("usa", "the United States")}
_NAMES = {r"\b(?:the )?(?:usa?|united states|america)\b": "us", r"\b(?:the )?(?:uk|united kingdom|england|britain)\b": "co.uk", r"\bindia\b": "in", r"\bgermany\b": "de", r"\bfrance\b": "fr", r"\bitaly\b": "it", r"\bspain\b": "es", r"\bjapan\b": "co.jp", r"\bcanada\b": "ca", r"\b(?:the )?(?:uae|emirates|dubai)\b": "ae", r"\bsingapore\b": "sg", r"\baustralia\b": "com.au"}
_ADJ = {"indian": "in", "american": "us", "british": "co.uk", "english": "co.uk", "german": "de", "french": "fr", "italian": "it", "spanish": "es", "japanese": "co.jp", "canadian": "ca", "australian": "com.au", "us": "us", "usa": "us", "uk": "co.uk", "uae": "ae"}
WEEK = 7 * 86400
_ALIKE = {"deepavali": "diwali", "deewali": "diwali", "divali": "diwali", "xmas": "christmas", "dasara": "dussehra", "dasera": "dussehra", "dussera": "dussehra", "vijayadashami": "dussehra", "rakhi": "raksha bandhan", "rakshabandhan": "raksha bandhan", "rakhi purnima": "raksha bandhan", "vinayaka chavithi": "ganesh chaturthi", "vinayaka chaturthi": "ganesh chaturthi", "ganesh chaturthi": "ganesh chaturthi",
          "sankranti": "makar sankranti", "sankranthi": "makar sankranti", "makara sankranti": "makar sankranti", "shivratri": "maha shivaratri", "sivaratri": "maha shivaratri", "maha shivratri": "maha shivaratri", "shivaratri": "maha shivaratri", "ram navami": "rama navami", "sri rama navami": "rama navami", "eid": "ramzan id", "eid al fitr": "ramzan id", "eid ul fitr": "ramzan id", "ramzan": "ramzan id", "ramadan eid": "ramzan id",
          "eid al adha": "bakrid", "eid ul adha": "bakrid", "bakra eid": "bakrid", "bakreed": "bakrid", "gandhi jayanti": "mahatma gandhi jayanti", "navratri": "first day of sharad navratri", "navaratri": "first day of sharad navratri", "durga puja": "first day of durga puja festivities", "karwa chauth": "karaka chaturthi", "karva chauth": "karaka chaturthi", "krishna janmashtami": "janmashtami", "krishnashtami": "janmashtami",
          "guru nanak birthday": "guru nanak jayanti", "gurpurab": "guru nanak jayanti", "baisakhi": "vaisakhi", "ramadan": "ramadan start", "muharram": "muharram/ashura", "eid e milad": "milad un-nabi", "milad un nabi": "milad un-nabi", "chhath puja": "chhat puja", "chhath": "chhat puja", "vasant panchami": "vasant panchami", "basant panchami": "vasant panchami", "easter": "easter day", "new year": "new year's day", "new years": "new year's day", "thanksgiving": "thanksgiving day"}
_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|so|also|tell me|do you know|can you tell me|show me|give me|list|what(?:['’]?s| are| is)?|the|all)\b[\s,]*)*"
_H = r"(?:(?:public|bank|national|gazetted|government|govt|official|school|office)\s+)*holidays?"
_IN = r"(?:\s+(?:in|of|for|during)?\s*(?P<at>[\w' ]{3,40}?))?"
_IS = [re.compile(rf"{_L}(?:is|will)\s+(?:it\s+|there\s+)?(?P<d>[\w ,./'’-]{{3,30}}?)\s+(?:be\s+)?(?:an?\s+)?{_H}(?:\s+(?:in|for)\s+(?P<land>[a-z ]{{2,20}}))?\W*$", re.I), re.compile(rf"{_L}(?:is|will)\s+(?:it|there)\s+(?:be\s+)?(?:an?\s+|any\s+)?{_H}\s+(?:on\s+)?(?P<d>[\w ,./'’-]{{3,30}}?)(?:\s+in\s+(?P<land>[a-z ]{{2,20}}))?\W*$", re.I),
       re.compile(rf"{_L}(?:is\s+)?(?P<d>today|tomorrow|{'|'.join(DAYS)})\s+(?:is\s+)?(?:an?\s+)?{_H}\s*\?\W*$", re.I)]
_NEXT = re.compile(rf"{_L}(?:when(?:['’]?s| is| are)?\s+)?(?:(?:our|my|the)\s+)?(?:next|upcoming|coming)\s+(?P<n>\d{{1,2}}\s+)?(?P<w>{_H}|long weekends?|festivals?)(?:\s+in\s+(?P<land>[a-z ]{{2,20}}))?\W*$", re.I)
_LIST = re.compile(rf"{_L}(?:when are\s+|which are\s+|how many\s+)?(?:the\s+)?(?:list of\s+)?(?:the\s+)?(?:(?P<y>20\d\d)\s+)?(?P<w>{_H}|long weekends?|festivals?)(?:\s+list)?(?:\s+(?:are there|do we have|will there be))?{_IN}\W*$", re.I)
_WHEN = re.compile(rf"{_L}(?:when(?:['’]?s| is| was| does| will)?|(?:what|which)\s+(?:day|date)(?:\s+(?:is|does|will))?|(?:(?:what is\s+)?the\s+)?(?:date|day) (?:of|for))\s+(?:the\s+)?(?P<next>next\s+)?(?P<x>[a-z][\w '’/-]{{2,30}}?)(?:\s+(?:be|fall|falls|come|comes|on|celebrated))*(?:\s+(?:in\s+)?(?P<y>20\d\d|this year|next year))?(?:\s+(?:be|fall|falls|celebrated))?\W*$", re.I)
_DATE_OF = re.compile(rf"{_L}(?P<x>[a-z][\w '’/-]{{2,30}}?)\s+(?:(?P<y>20\d\d|this year|next year)\s+)?(?:date|kab hai|eppudu)(?:\s+(?:in\s+)?(?P<y2>20\d\d|this year|next year))?\W*$", re.I)
_THEN = re.compile(r"^\W*(?:(?:and|or|ok|so|what about|how about)\b[\s,]*)+(?:(?:in|for|on)\s+)?(?:(?P<y>20\d\d|this year|next year)|(?P<x>[a-z\d][\w '’/-]{2,30}?))\W*$", re.I)
_ON = re.compile(r"^\W*(?:(?:and|or|ok|so|what about|how about)\b[\s,]*)*(?:from (?:today|now)\s+)?(?:until|till|til|to)\s+(?:the\s+)?(?:next\s+)?(?P<x>[a-z][\w '’/-]{2,30}?)\W*$", re.I)
_AFTER = re.compile(r"^\W*(?:(?:and|or|ok|so|then|but)\b[\s,]*)*(?:(?:what|which|when)(?:['’]?s| is| are| comes?)?\s+)?(?:the\s+)?(?:next\s+)?(?:ones?\s+|holidays?\s+)?(?:after (?:that|this|it|them|those)(?:\s+one)?|(?:the )?next ones?|then)\W*$", re.I)
_UNTIL = re.compile(rf"{_L}(?:how (?:many days|long|many weeks|much time)|days)\s+(?:(?:is|are|left|there|it|more|to go|remaining|from (?:today|now))\s+)*(?:until|till|til|to|for|before)\s+(?:the\s+)?(?:next\s+)?(?P<x>[a-z][\w '’/-]{{2,30}}?)\W*$", re.I)


_BANK = re.compile(rf"{_L}(?:is|are|will|do|does)\s+(?:the\s+|all\s+)?(?:banks?|(?:sbi|hdfc|icici|axis)(?:\s+banks?)?)\s+(?:(?P<d2>today|tomorrow)\s+)?(?:be\s+|stay\s+)?(?P<how>open|closed?|shut|working|work|function\w*)(?:\s+(?:on\s+)?(?P<d>[\w ,./'’-]{{3,30}}?))?\W*$", re.I)


def shut_saturdays(a: dt.date, b: dt.date) -> list[dt.date]:
    """Banks in India are closed on the second and the fourth Saturday of a month."""
    return [d for i in range((b - a).days + 1) if (d := a + dt.timedelta(days=i)).weekday() == 5 and (d.day - 1) // 7 in (1, 3)]


def bank(q: dict, rows: list[dict], today: dt.date) -> str:
    """"Is tomorrow a bank holiday?" got a no, and it was a fourth Saturday: the calendar of holidays does not know that."""
    d = dt.date.fromisoformat(q["d"])
    day = {0: "today, ", 1: "tomorrow, "}.get((d - today).days, "on ") + long(d)
    on = [r for r in rows if r["d"] == q["d"]]
    public = [r for r in on if r["public"]]
    why = "it is a Sunday" if d.weekday() == 6 else f"it is the {'second' if d.day < 15 else 'fourth'} Saturday of the month" if shut_saturdays(d, d) else f"**{' and '.join(_said(r) for r in public)}** is a public holiday" if public else ""
    yes = "Yes" if bool(why) == (q.get("ask") != "open") else "No"
    if why:
        return f"**{yes}**, banks in India are closed {day}: {why}.{' A few states keep them open on some holidays.' if public and d.weekday() < 6 and not shut_saturdays(d, d) else ''} UPI, ATMs and net banking work as always."
    return f"**{yes}**, banks in India are open {day}." + (f" It is {' and '.join(_said(r) for r in on)}, though, and some states close them for that." if on else " Only a local holiday of your state could change that.")


def read(text: str, today: dt.date | None = None, last: dict | None = None) -> dict | None:
    """What is asked about holidays, or None. "when is …" is a guess: answer() says nothing if that is no holiday. last: the question before, for "and in 2028?" and "what about Holi?"."""
    t, today = " ".join(text.split()), today or dt.date.today()
    if len(t) > 90:
        return None
    land = ""
    for rx, code in _NAMES.items():
        if m := re.search(rf"\s*\b(?:in|of|for)\s+{rx}", t, re.I):
            t, land = (t[:m.start()] + t[m.end():]).strip(), code
            break
    if not land and (m := re.search(rf"\b(?P<c>{'|'.join(_ADJ)})\s+(?=(?:{_H}|festivals?|long weekends?)\b)", t, re.I)):  # "the next indian holiday": a model gave Good Friday two weeks late
        t, land = t[:m.start()] + t[m.end():], _ADJ[m["c"].lower()]
    more = {"land": land} if land else {}
    if re.search(r"\b(?:banks?|sbi|hdfc|icici)\b", t, re.I) and land in ("", "in"):
        more["bank"] = True
        if (m := _BANK.match(t)) and (d := date_of((m["d"] or m["d2"] or "today").strip(), today)):
            return {"do": "is", "d": d[0].isoformat(), "ask": "open" if re.match(r"open|work|function", m["how"], re.I) else "closed", **more}
    if last and last["do"] == "list" and last.get("till") and _AFTER.match(t):
        a = dt.date.fromisoformat(last["till"]) + dt.timedelta(days=1)
        return {**{k: v for k, v in last.items() if k != "till"}, "from": a.isoformat(), "to": (a + dt.timedelta(days=400)).isoformat(), "n": min(last["n"], 5), "name": "", "after": True}
    for rx in _IS:
        if (m := rx.match(t)) and not m.groupdict().get("land"):
            d = date_of(m["d"].strip(), today)
            return {"do": "is", "d": d[0].isoformat(), **more} if d else {"do": "kind", "x": _same(m["d"].strip()), "y": 0, **more}
    if (m := _NEXT.match(t)) and not m["land"]:
        w = m["w"].lower()
        many = w.endswith("s") or m["n"]
        return {"do": "list", "what": _what(w), "from": today.isoformat(), "to": (today + dt.timedelta(days=400)).isoformat(), "n": min(20, int(m["n"])) if m["n"] else 5 if many else 1, "name": "", **more}
    if m := _LIST.match(t):
        if span := _span(((m["at"] or "") + " " + (m["y"] or "")).strip().lower(), today):
            return {"do": "list", "what": _what(m["w"].lower()), "from": span[0].isoformat(), "to": span[1].isoformat(), "n": 60, "name": span[2], **more}
        return None
    if last and last["do"] in ("until", "when") and (m := _ON.match(t)):
        return {"do": "until", "x": _same(m["x"]), "y": 0, **more}
    if last and (m := _THEN.match(t)):
        if m["y"] and last["do"] in ("when", "until", "kind"):
            return {**last, "do": "when", "y": int(m["y"]) if m["y"].isdigit() else today.year + (m["y"].lower() == "next year"), **more}
        if m["y"] and last["do"] == "list":
            span = _span(m["y"].lower(), today)
            return {**last, "from": span[0].isoformat(), "to": span[1].isoformat(), "name": span[2], "n": 60, **more}
        if m["x"] and last["do"] in ("when", "until", "kind"):
            return {**last, "x": _same(m["x"]), "y": 0, **more}
        if m["x"] and last["do"] == "is" and (d := date_of(m["x"].strip(), today)):
            return {**last, "d": d[0].isoformat(), **more}
    for rx, do in ((_WHEN, "when"), (_DATE_OF, "when"), (_UNTIL, "until")):
        if m := rx.match(t):
            g = m.groupdict()
            y = (g.get("y") or g.get("y2") or "").lower()
            year = {"": 0, "this year": today.year, "next year": today.year + 1}.get(y) if not y.isdigit() else int(y)
            return {"do": do, "x": _same(g["x"]), "y": year, **more}
    return None


def of(ending: str) -> str:
    """The country whose calendar counts here: by the ending that shops use, and for America by the clock."""
    if ending in LANDS:
        return ending
    try:
        zone = "/".join(os.path.realpath("/etc/localtime").split("/")[-2:])
    except OSError:
        return ""
    return "us" if zone in ("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Phoenix", "America/Detroit", "Pacific/Honolulu", "America/Anchorage") else ""


_BEFORE = {"the day": 1, "a day": 1, "one day": 1, "1 day": 1, "two days": 2, "three days": 3, "a week": 7, "one week": 7, "two weeks": 14}


def dated(text: str, rows: list[dict], today: dt.date | None = None) -> str:
    """"Remind me on Diwali to call my uncle" with the day in place of the name. The text as it was if no festival is meant as the day."""
    if re.search(r"\b(?:today|tonight|tomorrow|on (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", text, re.I):
        return text
    today = today or dt.date.today()
    names = {*_ALIKE, *_FEASTS, *(x for r in rows for n in [_bare(r["name"])] for x in (n, *n.split("/")))}
    rx = re.compile(rf"\b(?:(?P<n>\d{{1,2}} days|{'|'.join(_BEFORE)})\s+before\s+|(?P<b>before)\s+|on\s+)(?:the\s+)?(?P<x>{'|'.join(sorted((re.escape(n) for n in names if len(n) > 2), key=len, reverse=True))})(?:\s+day)?(?:\s+(?P<y>20\d\d))?\b", re.I)
    m = next((m for m in rx.finditer(text.replace("’", "'"))), None)
    if not m:
        return text
    x, back = _same(m["x"]), int(m["n"].split()[0]) if m["n"] and m["n"][0].isdigit() else _BEFORE.get((m["n"] or "").lower(), 1 if m["b"] else 0)
    days = [dt.date.fromisoformat(r["d"]) for r in rows if _is(x, r["name"])]
    if not days and (f := date_of(m["x"], today)):
        days = [f[0]]
    day = next((d for d in (d - dt.timedelta(days=back) for d in days) if d >= today and (not m["y"] or str(d.year) == m["y"])), None)
    return f"{text[:m.start()]}on {day.day} {MONTHS[day.month - 1]} {day.year}{text[m.end():]}" if day else text


def today(rows: list[dict], day: dt.date) -> str:
    """For the morning brief: what is celebrated today, and whether tomorrow is off."""
    on = lambda d, public: [_said(r) for r in rows if r["d"] == d.isoformat() and (r["public"] or not public)]
    a, b = on(day, True) or on(day, False), on(day + dt.timedelta(days=1), True)
    off = ", a public holiday" if on(day, True) else ""
    return " ".join(x for x in (f"Today is **{' and '.join(a)}**{off}." if a else "", f"Tomorrow is **{' and '.join(b)}**, a public holiday." if b else "") if x)


def _what(w: str) -> str:
    return "long" if w.startswith("long") else "all" if w.startswith("fest") else "public"


def _span(t: str, today: dt.date) -> tuple[dt.date, dt.date, str] | None:
    """"january 2027", "this month", "2027", "next year" or nothing, which is the rest of this year (in December also the next one)."""
    year = lambda y: (dt.date(y, 1, 1), dt.date(y, 12, 31), str(y))
    def month(y: int, m: int):
        return dt.date(y, m, 1), dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1), f"{MONTHS[m - 1]} {y}"
    t = re.sub(r"^(?:the )?(?:month of |year )", "", t)
    if t in ("", "this year", "the year"):
        return year(today.year) if t or today.month < 12 else year(today.year + 1)
    if t == "next year":
        return year(today.year + 1)
    if t in ("this month", "the month"):
        return month(today.year, today.month)
    if t == "next month":
        return month(today.year + today.month // 12, today.month % 12 + 1)
    if re.fullmatch(r"20\d\d", t):
        return year(int(t))
    if m := re.fullmatch(r"(?:next |this )?([a-z]{3,9})(?: (20\d\d))?", t):
        if (i := next((i for i, n in enumerate(MONTHS, 1) if n.lower() == m[1] or n[:3].lower() == m[1]), 0)):
            return month(int(m[2]) if m[2] else today.year + (i < today.month), i)
    return None


def _same(x: str) -> str:
    x = re.sub(r"\s+(?:festival|celebration|celebrations|holiday|pooja|day)$", "", " ".join(x.lower().replace("’", "'").replace("-", " ").split()))
    return _ALIKE.get(x, x)


def events(ics: str) -> list[dict]:
    """[{d, name, public, maybe}] of an .ics calendar, by day."""
    out = []
    for e in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", re.sub(r"\r?\n[ \t]", "", ics), re.S):
        d, s, about = re.search(r"DTSTART[^:\n]*:(\d{8})", e), re.search(r"SUMMARY[^:\n]*:(.*)", e), re.search(r"DESCRIPTION[^:\n]*:(.*)", e)
        if d and s:
            name = re.sub(r"\\(.)", r"\1", s[1].strip())
            out.append({"d": f"{d[1][:4]}-{d[1][4:6]}-{d[1][6:]}", "name": re.sub(r"\s*\(tentative\)", "", name)[:80], "public": bool(about) and about[1].lower().startswith("public holiday"), "maybe": "tentative" in name.lower()})
    return sorted(out, key=lambda x: (x["d"], not x["public"], x["name"]))


def put_right(rows: list[dict]) -> list[dict]:
    """Makar Sankranti is kept on the day of Pongal. The calendar has it a day early in years when the sun changes its sign after sunset, such as 2027."""
    pongal = {r["d"] for r in rows if r["name"] == "Pongal"}
    late = lambda r: (dt.date.fromisoformat(r["d"]) + dt.timedelta(days=1)).isoformat()
    return sorted(({**r, "d": late(r)} if r["name"] == "Makar Sankranti" and r["d"] not in pongal and late(r) in pongal else r for r in rows), key=lambda x: (x["d"], not x["public"], x["name"]))


async def load(home: Path, land: str, transport=None) -> list[dict]:
    """The calendar of a country: fresh once a week, and the old one as long as there is no other."""
    f = home / f"holidays-{re.sub(r'[^a-z]', '', land)}.json"
    try:
        kept = json.loads(f.read_text("utf-8"))
        if time.time() - f.stat().st_mtime < WEEK:
            return put_right(kept)
    except (OSError, ValueError):
        kept = []
    try:
        async with httpx.AsyncClient(timeout=8, transport=transport) as c:
            r = await c.get(URL.format(LANDS[land][0]))
            r.raise_for_status()
        if got := events(r.text):
            f.write_text(json.dumps(got, ensure_ascii=False), "utf-8")
            return put_right(got)
    except httpx.HTTPError:
        if not kept:
            raise
    return put_right(kept)


def _bare(name: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", name.lower().replace("’", "'")).strip()


def _is(x: str, name: str) -> bool:
    n = _bare(name)
    return x == n or x in n.split("/") or x + " day" == n or x + "'s day" == n


def _said(r: dict) -> str:
    return r["name"].split("/")[0].strip()


def _line(rows: list[dict]) -> str:
    d = dt.date.fromisoformat(rows[0]["d"])
    return f"- **{d.day} {MONTHS[d.month - 1]}** ({DAYS[d.weekday()]}): {', '.join(_said(r) + (' (expected, it depends on the moon)' if r['maybe'] else '') for r in rows)}"


def _breaks(rows: list[dict]) -> list[str]:
    """Long weekends: a public holiday on a Friday or Monday, or on a Thursday or Tuesday with one day off."""
    out, free = [], {}
    for r in rows:
        if r["public"]:
            free.setdefault(dt.date.fromisoformat(r["d"]), []).append(_said(r) + (" (expected)" if r["maybe"] else ""))
    for d, names in sorted(free.items()):
        what, w = f"{', '.join(names)} on {DAYS[d.weekday()]}", d.weekday()
        a, b, off = {4: (0, 2, ""), 0: (-2, 0, ""), 3: (0, 3, "Friday"), 1: (-3, 0, "Monday")}.get(w, (0, 0, "-"))
        if off == "-" or off and d + dt.timedelta(days=1 if off == "Friday" else -1) in free:
            continue
        a, b = d + dt.timedelta(days=a), d + dt.timedelta(days=b)
        when = f"{a.day}–{b.day} {MONTHS[b.month - 1]}" if a.month == b.month else f"{a.day} {MONTHS[a.month - 1]} – {b.day} {MONTHS[b.month - 1]}"
        out.append(f"- **{when}**, {(b - a).days + 1} days: {what}" + (f", if you take {off} off" if off else ""))
    return out


def answer(q: dict, rows: list[dict], land: str, today: dt.date | None = None) -> str:
    """The answer, or nothing if the calendar does not know it. For banks, with the Saturdays that no calendar has."""
    said, today = _answer(q, rows, land, today), today or dt.date.today()
    if not said or not q.get("bank") or land != "in" or q["do"] != "list" or q["what"] != "public":
        return said
    a, b = max(today, dt.date.fromisoformat(q["from"])), dt.date.fromisoformat(q["to"])
    days = shut_saturdays(a, min(b, a + dt.timedelta(days=62)))
    if q["n"] == 1:
        return f"Banks are closed next on **{long(days[0])}**, a {'second' if days[0].day < 15 else 'fourth'} Saturday (and on every Sunday). {said}" if days and days[0].isoformat() < q.get("till", "9") else said
    named = f" ({', '.join(f'{d.day} {d:%B}' for d in days)})" if days and (b - a).days <= 62 else ""
    return f"{said}\n\nBanks are also closed on the second and fourth Saturday of a month{named} and on Sundays."


def _answer(q: dict, rows: list[dict], land: str, today: dt.date | None = None) -> str:
    """The answer, or nothing if the calendar does not know it."""
    today, where = today or dt.date.today(), LANDS[land][1]
    if not rows:
        return ""
    last, state = rows[-1]["d"], " States, banks and schools add their own days." if land == "in" else ""
    if q["do"] == "is":
        d = dt.date.fromisoformat(q["d"])
        if q["d"] > last or q["d"] < rows[0]["d"]:
            return ""
        if q.get("bank") and land == "in":
            return bank(q, rows, today)
        on = [r for r in rows if r["d"] == q["d"]]
        said = {0: "Today, ", 1: "Tomorrow, "}.get((d - today).days, "") + long(d)
        if public := [r for r in on if r["public"]]:
            return f"**Yes.** {said} is **{' and '.join(_said(r) for r in public)}**, a public holiday in {where}." + (" The date is expected: it depends on the moon." if any(r["maybe"] for r in public) else "")
        after = next((r for r in rows if r["public"] and r["d"] > q["d"]), None)
        n = dt.date.fromisoformat(after["d"]) if after else None
        return f"**No**, {said[:1].lower() + said[1:] if said.startswith('To') else said} is not a public holiday in {where}." + (f" It is {' and '.join(_said(r) for r in on)}, when most offices stay open." if on else "") + (f" The next one is **{_said(after)}** on {n.day} {MONTHS[n.month - 1]}{f' {n.year}' if n.year != d.year else ''}." if after else "") + state
    if q["do"] in ("when", "until", "kind"):
        hits = [r for r in rows if _is(q["x"], r["name"]) and (r["d"][:4] == str(q["y"]) if q["y"] else r["d"] >= today.isoformat())]
        if not hits:
            return ""
        r = hits[0]
        d = dt.date.fromisoformat(r["d"])
        left = (d - today).days
        far = "today" if left == 0 else "tomorrow" if left == 1 else f"in {left} days" if left > 0 else f"{-left} days ago"
        moon = " The date is expected: it depends on the moon." if r["maybe"] else ""
        if q["do"] == "kind":
            return f"**{'Yes' if r['public'] else 'No'}**, {_said(r)} is {'' if r['public'] else 'not '}a public holiday in {where}. It is on {long(d)}, {far}.{moon}{'' if r['public'] else state}"
        if q["do"] == "until":
            return f"**{left} day{'s' * (left != 1)}** until {_said(r)}, on {long(d)}.{moon}" if left > 1 else f"{_said(r)} is **{far}**."
        return f"**{_said(r)}** {'is' if left >= 0 else 'was'} on **{long(d)}**, {far}.{moon}"
    if q["from"][:4] > last[:4] or q["to"] < rows[0]["d"]:
        return ""
    some = [r for r in rows if q["from"] <= r["d"] <= q["to"]]
    if q["what"] == "long":
        got = _breaks(some)[:q["n"]]
        return (f"Long weekends in {where}{', ' + q['name'] if q['name'] else ''}:\n\n" if len(got) > 1 else "") + "\n".join(got) if got else f"There is no long weekend in {where}{' in ' + q['name'] if q['name'] else ' in the calendar'}."
    if q["what"] == "public":
        some = [r for r in some if r["public"]]
    by = {}
    for r in some:
        by.setdefault(r["d"], []).append(r)
    days = list(by.values())[:q["n"]]
    kind = "festivals and special days" if q["what"] == "all" else "public holidays"
    if days:
        q["till"] = days[-1][0]["d"]  # for "and after that"
    if not days:
        return f"There are no {kind} in {where} in {q['name']}." + state if q["name"] else ""
    if q["n"] == 1:
        d = dt.date.fromisoformat(days[0][0]["d"])
        left = (d - today).days
        return f"{'After that, the' if q.get('after') else 'The'} next {'festival' if q['what'] == 'all' else 'public holiday'} in {where} is **{' and '.join(_said(r) for r in days[0])}**, on {long(d)}, {'today' if not left else 'tomorrow' if left == 1 else f'in {left} days'}."
    if len(days) == 1:
        kind = kind.replace("festivals", "festival").replace("days", "day").replace("holidays", "holiday")
    return f"{len(days)} {kind} in {where}{' in ' + q['name'] if q['name'] else ' after that' if q.get('after') else ', the next ones'}:\n\n" + "\n".join(_line(x) for x in days) + (f"\n\n{state.strip()}" if state and q["what"] == "public" else "")
