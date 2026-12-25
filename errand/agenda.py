"""An entry for the user's own calendar: "add dentist appointment on 28 december at 11 am to my calendar". Errand has no way into a calendar, so it makes a file that every calendar opens, and a link that opens Google Calendar with everything filled in. The user saves it there."""
import datetime as dt
import re
import time
from urllib.parse import urlencode

from . import once

_CAL = r"(?:google\s+|outlook\s+|apple\s+|phone\s+)?calend[ae]r"
_ASK = [re.compile(x, re.I | re.S) for x in (
    rf"^\W*(?:(?:please|pls|can you|could you|ok|and|now|also|hey)\b[\s,]*)*(?:add|put|save|note|mark|enter|schedule|create|make|set|block)\s+(?:an?\s+|the\s+|my\s+)?(?:(?:new\s+)?(?:event|entry)\s+(?:for\s+|called\s+|:\s*)?)?(?P<x>.+?)\s+(?:to|in|into|on)\s+(?:my\s+|the\s+|our\s+)?{_CAL}(?P<y>\s+.+)?$",
    rf"^\W*(?:(?:please|pls|can you|could you|ok|and|now|also|hey)\b[\s,]*)*(?:add|put|save|create|make|set|give me)\s+(?:(?:it|this)\s+)?(?:(?:to|in|into|on)\s+(?:my\s+|the\s+)?{_CAL}|(?:an?\s+|the\s+|my\s+)?{_CAL}\s+(?:event|entry|file|invite|reminder))\s*(?:for|called|of|:|-)\s*(?P<x>.+)$")]
_RANGE = re.compile(r"\b(?:from\s+|at\s+)?(\d{1,2})(?:[:.](\d\d))?\s*(am|pm)?\s*(?:to|-|–|until|till)\s*(\d{1,2})(?:[:.](\d\d))?\s*(am|pm)\b", re.I)
_FOR = re.compile(rf"\bfor\s+{once._N}[\s-]*(minutes?|mins?|hours?|hrs?)\b", re.I)
_NIGHT = re.compile(r"(?<=[a-z]\s)(?<!this\s)(?<!the\s)(?<!today\s)(?<!tomorrow\s)(?<!day\s)(?<!in\s)(?<!at\s)(?<!am\s)(?<!pm\s)(?:night|evening|morning|afternoon)\b", re.I)
_YEARLY = re.compile(r"\b(?:birthday|anniversary)\b", re.I)


def read(text: str, now: float | None = None) -> dict | None:
    """{title, at, end, all_day, yearly} in seconds, or {title, "when": True} if the day is missing. None: this is about something else."""
    now, t = now or time.time(), " ".join(text.split())
    if len(t) > 250 or re.search(r"\b(?:every|each|daily|weekly|above|these|those|all of|them)\b", t, re.I):
        return None
    if not (m := next((m for rx in _ASK if (m := rx.match(t))), None)):
        return None
    what = f"{m['x']} {m.groupdict().get('y') or ''}".strip(" .!?")
    if re.fullmatch(r"(?:it|this|that|something|an? (?:event|entry|reminder))", what, re.I):
        return None
    long, span = 0.0, None
    if r := _RANGE.search(what):
        h1, h2 = int(r[1]) % 12 + 12 * ((r[3] or r[6]).lower() == "pm"), int(r[4]) % 12 + 12 * (r[6].lower() == "pm")
        if not r[3] and h1 > h2:
            h1 -= 12  # "11 to 1 pm"
        span = (h1 * 60 + int(r[2] or 0), h2 * 60 + int(r[5] or 0))
        if not 0 <= span[0] < span[1]:
            return None
        what = f"{what[:r.start()]}{what[r.end():]}"
    elif r := _FOR.search(what):
        long = once._seconds(r[1], r[2])
        what = f"{what[:r.start()]}{what[r.end():]}"
    clear = lambda x: re.sub(r"^\W*(?:(?:on|at|by|for|to|that|my|the|an?)\b\s*)+(?=\S)|(?:\s*\b(?:at|on|in|by|for|from|and))+\W*$|^\W+|[\s,.!?]+$", "", " ".join(x.split()), flags=re.I)
    if once._CLOCK.search(what):  # "movie night today at 9 pm": the night belongs to the film
        what = _NIGHT.sub(lambda m: f"{m[0][0]}\u2060{m[0][1:]}", what)
    got = once.moment(what, now)
    title = clear(once._without(what, got[1]) if got else what).replace("\u2060", "")
    title = title[:1].upper() + title[1:]
    if not title:
        return None
    if not got:
        return {"title": title, "when": True}
    clock = span or once._CLOCK.search(what) or once._PART.search(what) or (m := once._SPAN.search(what)) and re.search(r"min|hour|hr", m[0], re.I)
    day = dt.datetime.combine(dt.date.fromtimestamp(got[0]), dt.time())
    if not clock:
        return {"title": title, "at": day.timestamp(), "end": (day + dt.timedelta(1)).timestamp(), "all_day": True, "yearly": bool(_YEARLY.search(title))}
    at = (day + dt.timedelta(minutes=span[0])).timestamp() if span else got[0]
    return {"title": title, "at": at, "end": (day + dt.timedelta(minutes=span[1])).timestamp() if span else at + (long or 3600), "all_day": False, "yearly": False} if at > now else {"title": title, "when": True}


def moved(text: str, e: dict, now: float | None = None) -> dict | None:
    """"Make it 12 pm", "change it to 29 december": the same entry at another time."""
    asked, new = once.moved(text, e["at"], now)
    return {**e, "at": new, "end": new + e["end"] - e["at"]} if asked and new and not e["all_day"] else None


def said(e: dict) -> str:
    a, b = dt.datetime.fromtimestamp(e["at"]), dt.datetime.fromtimestamp(e["end"])
    day = lambda d: f"{d:%A}, {d.day} {d:%B %Y}"
    when = f"{day(a)}, all day{' and every year' if e['yearly'] else ''}" if e["all_day"] else f"{day(a)}, {a:%H:%M} to {b:%H:%M}" + ("" if a.date() == b.date() else f" on {day(b)}")
    return f"**{e['title']}**: {when}.\n\nI can't write into your calendar myself, so save it with one press: [open it in Google Calendar]({google(e)}), or download the file below for any other calendar."


def offer(e: dict, now: float | None = None) -> list[str]:
    """What may be asked next: a reminder of Errand itself, an hour before."""
    d = dt.datetime.fromtimestamp(e["at"] - 3600)
    return [] if e["all_day"] or d.timestamp() < (now or time.time()) else [f"Remind me of {e['title'][:1].lower()}{e['title'][1:]} on {d.day} {d:%B} at {d.strftime('%I:%M %p').lstrip('0')}"]


def file_name(e: dict) -> str:
    return (re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", e["title"]).replace("  ", " ").strip(" .")[:60] or "Entry") + ".ics"


def _stamp(at: float) -> str:
    return dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _days(e: dict) -> tuple[str, str]:
    return tuple(f"{dt.date.fromtimestamp(x + 7200):%Y%m%d}" for x in (e["at"], e["end"]))


def google(e: dict) -> str:
    dates = "/".join(_days(e) if e["all_day"] else (_stamp(e["at"]), _stamp(e["end"])))
    return "https://calendar.google.com/calendar/render?" + urlencode({"action": "TEMPLATE", "text": e["title"], "dates": dates, **({"recur": "RRULE:FREQ=YEARLY"} if e["yearly"] else {})})


def ics(e: dict, uid: str) -> bytes:
    """The file. Times are in UTC, so that every calendar shows them right."""
    safe = lambda s: re.sub(r"([\\;,])", r"\\\1", " ".join(s.split()))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Errand//EN"]
    for n, e in enumerate(e.get("all") or [e]):
        a, b = _days(e) if e["all_day"] else (_stamp(e["at"]), _stamp(e["end"]))
        kind = ";VALUE=DATE" if e["all_day"] else ""
        lines += ["BEGIN:VEVENT", f"UID:{uid}{f'-{n}' if n else ''}@errand", f"DTSTAMP:{_stamp(time.time())}", f"DTSTART{kind}:{a}", f"DTEND{kind}:{b}", f"SUMMARY:{safe(e['title'])}", *(["RRULE:FREQ=YEARLY"] if e["yearly"] else []),
             "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{safe(e['title'])}", f"TRIGGER:{'PT9H' if e['all_day'] else '-PT30M'}", "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    out = []
    for x in lines:  # a line holds at most 75 bytes; the rest goes on after a space
        raw = x.encode()
        while len(raw) > 74:
            cut = 74
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            out.append(raw[:cut])
            raw = b" " + raw[cut:]
        out.append(raw)
    return b"\r\n".join(out) + b"\r\n"


# ---- a whole plan: "put it on my calendar", after an answer with a line for each day
_ALL = re.compile(rf"^\W*(?:(?:please|pls|can you|could you|ok|and|now|also|hey|yes)\b[\s,]*)*(?:(?:add|put|save|note|mark|enter|schedule|set|export)\s+(?:(?:it|this|that|them|these|those|everything)(?:\s+all)?|all(?:\s+(?:of\s+)?(?:it|this|that|them|these|those))?|(?:all\s+)?(?:the|this|that|my|these|those)\s+(?:(?:whole|full|entire|above|\w+)\s+)?(?:plan|schedule|time ?table|dates?|days|events?|itinerary|programme|program|routine))\s+(?:in|to|on|into|onto)\s+(?:my\s+|the\s+)?{_CAL}|(?:make|create|give me)\s+(?:an?\s+|the\s+)?{_CAL}\s+(?:file|entries|events)\s+(?:for|of|from|out of|with)\s+(?:it|this|that|them|all of (?:it|them)|(?:the|this) (?:\w+\s+)?(?:plan|schedule)))(?:\s+(?:please|now|as well|too))*\W*$", re.I)
_SPREAD = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:-|–|—|to)\s*(\d{{1,2}})(?:st|nd|rd|th)?\s+{once._MON}\b|{once._MON}\s+(\d{{1,2}})\s*(?:-|–|—|to)\s*(\d{{1,2}})\b(?!\s*(?:am|pm|:))", re.I)
_WEEKDAY = r"(?:mon|tue|tues|wed|weds|thu|thur|thurs|fri|sat|sun)(?:day|nesday|rsday|urday|sday)?"
_BULLET = re.compile(r"^[\s>*\-•+#]+|^\s*\d{1,2}[.)]\s+")


def wants_all(text: str) -> bool:
    return bool(_ALL.match(" ".join(text.split())))


def plan(answer: str, today: dt.date | None = None) -> list[dict]:
    """The days in an answer, one entry for each: "Thu 24 Dec – Chapter 1", a table row, or a heading with points under it. All copied, nothing made up."""
    today, rows = today or dt.date.today(), []

    def day(d: str, mon: str, year: str | None = None) -> dt.date | None:
        month = next((i for i, x in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1) if mon.lower().startswith(x)), 0)
        for y in ([int(year)] if year else [today.year, today.year + 1, today.year - 1]):
            try:
                if year or -45 <= (dt.date(y, month, int(d)) - today).days <= 320:
                    return dt.date(y, month, int(d))
            except ValueError:
                return None
        return None
    for raw in re.sub(r"\*\*|__|`", "", answer).splitlines():
        line = _BULLET.sub("", raw.strip().strip("|").replace("|", " | ")).strip()
        if not line or re.fullmatch(r"[\s|:\-]+", line):
            continue
        spread = _SPREAD.search(line)
        m = spread or once._DATE.search(line)
        start = line[:m.start()] if m else ""
        if m and re.fullmatch(rf"(?:\W|\b(?:day|week|session|on|from)\b|\d{{1,2}}\b|\b{_WEEKDAY}\b)*", start, re.I):  # the date leads the line
            g = [x for x in m.groups() if x]
            nums, mon = [x for x in g if x.isdigit() and len(x) < 3], next(x for x in g if not x.isdigit())
            first, last = day(nums[0], mon, next((x for x in g if len(x) == 4 and x.isdigit()), None)), None
            rest = line[m.end():]
            if spread:
                last = day(nums[1], mon)
            elif t := re.match(rf"\s*(?:-|–|—|to)\s*(?:{_WEEKDAY},?\s+)?(?={once._DATE.pattern})", rest, re.I):  # "24 Dec – 26 Dec"
                e = once._DATE.search(rest)
                g = [x for x in e.groups() if x]
                last, rest = day(next(x for x in g if x.isdigit()), next(x for x in g if not x.isdigit())), rest[e.end():]
            if first:
                loose = bool(re.match(rf"\s*(?:{_WEEKDAY}\s+)?\w", rest, re.I))  # "On 5 January there is a holiday" is a sentence, not a line of a plan
                rest = re.sub(rf"^(?:\W|\b{_WEEKDAY}\b)+|[\s|.,;:–—-]+$", "", re.sub(r"\s*\|\s*", ", ", rest), flags=re.I)
                rows.append([first, last if last and last >= first else first, [rest] if rest else [], bool(rest), loose])
        elif rows and not rows[-1][3] and len(rows[-1][2]) < 4 and not raw.lstrip().startswith("#"):  # points under a heading with a date
            rows[-1][2].append(line.strip(" .;|"))
    out = []
    for first, last, parts, _, loose in rows[:60]:
        if loose and len(rows) < 3:
            continue
        if title := "; ".join(parts)[:140].strip():
            mid = lambda d: dt.datetime.combine(d, dt.time()).timestamp()
            out.append({"title": title[:1].upper() + title[1:], "at": mid(first), "end": mid(last + dt.timedelta(1)), "all_day": True, "yearly": False})
    return out


def said_all(es: list[dict]) -> str:
    day = lambda e: (d := dt.date.fromtimestamp(e["at"] + 7200)) and f"{d:%a} {d.day} {d:%b}"
    if len(es) == 1:
        return said(es[0])
    return f"**{len(es)} entries for your calendar**, from {day(es[0])} to {day(es[-1])}:\n\n" + "\n".join(f"- {day(e)}: {e['title']}" for e in es) + "\n\nI can't write into your calendar myself. Download the file below and open it: most calendars then put all of them in. In Google Calendar it goes through Settings, Import and export."
