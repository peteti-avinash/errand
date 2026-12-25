"""Things to do once, later: "remind me in 10 minutes to drink water", "set a timer for 5 minutes", "tomorrow at 9 send me the weather". Kept as a loop that runs a single time."""
import datetime as dt
import re
import time

from .loops import DAYS, PARTS

_N = r"(\d+(?:\.\d+)?|an?|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|forty|forty[- ]five|half an?|a couple of|a few)"
_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "forty five": 45, "forty-five": 45, "half an": .5, "half a": .5, "a couple of": 2, "a few": 3}
_U = r"(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)"
_SPAN = re.compile(rf"\b(?:in|after|for)\s+(?:about\s+)?{_N}[\s-]*{_U}\b(?:\s+(?:from now|time))?(?:\s+and\s+{_N}[\s-]*{_U}\b)?|\b{_N}[\s-]*{_U}\s+from now\b", re.I)
_CLOCK = re.compile(r"\b(?:(?:at|by|around|for)\s+)(\d{1,2})(?:[:.](\d\d))?\s*(am|pm|a\.m\.?|p\.m\.?|o['’]?clock)?(?![\w%/-]|:\S)(?!\s+(?:people|minutes?|hours?|days?|rupees|rs|percent))|\b(\d{1,2})(?:[:.](\d\d))?\s*(am|pm|a\.m\.?|p\.m\.?)(?!\w)", re.I)
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DATE = re.compile(rf"\b(?:on\s+)?(?:the\s+)?(?:(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MON}|{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?)\b(?:,?\s+(20\d\d)\b)?", re.I)
_NTH = re.compile(rf"\b(?:(?:{'|'.join(DAYS)})\s+(?:the\s+)?|(?:on|by|before)\s+(?:the\s+)?|the\s+|(?<!\S)(?=\d{{1,2}}[a-z]))(\d{{1,2}})(?:(?:st|nd|rd|th)\b|(?<=\bon \d\d)(?!\d)|(?<=\bon \d)(?!\d))(?:\s+(?:of\s+)?(this|next)\s+month)?(?=\W*$|\s*[,:]|\s+(?:at|by|in|around|to|that|about|for|and|because|morning|noon|afternoon|evening|night|\d{{1,2}}(?:[:.]\d\d)?\s*(?:am|pm))\b)", re.I)  # "on 28th", with no month
_DAY = re.compile(rf"\b(?:(day after tomorrow)|(tomorrow)|(today)|(tonight)|(?:on\s+|this\s+|next\s+|coming\s+)?({'|'.join(DAYS)}))\b", re.I)
_PART = re.compile(r"\b(?:(?:in|at|this)\s+(?:the\s+)?)?(morning|noon|afternoon|evening|night)\b", re.I)
_LEAD = r"^\W*(?:(?:please|pls|plz|ok(?:ay)?|and|now|can you|could you|will you|hey|also)[\s,]+)*"
_REMIND = re.compile(_LEAD + r"remind\s+me\b", re.I)
_TIMER = re.compile(_LEAD + rf"(?:set|start|put|create)\s+(?:an?\s+|the\s+)?(?:timer\s+(?:for|of)\s+{_N}[\s-]*{_U}|{_N}[\s-]*{_U}\s+timer)(?:\s+(?P<how>for|to)\s+(?P<why>.+?))?\W*$", re.I)
_ALARM = re.compile(_LEAD + r"(?:(?:set|put|create)\s+(?:an?\s+|the\s+|my\s+)?(?:alarm|reminder)|wake\s+me(?:\s+up)?)\b", re.I)
# other work that is to be done later has to begin with the time: "at 6 pm tell me the news". "Find trains tomorrow at 9" is about the trains
_WORK = re.compile(r"^(?:check|tell|give|show|send|look|find|search|open|play|summari[sz]e|read|compare|get|remind)\b(?!\s+tim(?:ings?|es?)\b)", re.I)


FEAST = re.compile(_LEAD + r"(?:remind\s+me|(?:set|put|create)\s+(?:an?\s+|the\s+|my\s+)?(?:alarm|reminder)|wake\s+me)\b.*\b(?:on|before)\s+[a-z]", re.I | re.S)  # the day may be a festival


def _count(s: str) -> float:
    s = " ".join(s.lower().split())
    return _WORDS[s] if s in _WORDS else float(s)


def _seconds(n: str, u: str) -> float:
    return _count(n) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 7 * 86400}[u[0].lower()]


def _next_nth(today: dt.date, n: int, which: str = "") -> dt.date | None:
    """The 28th that comes next. A month without a 31st is passed over."""
    for k in range(1 if which == "next" else 0, 2 if which == "next" else 1 if which else 4):
        y, m = divmod(today.month - 1 + k, 12)
        try:
            d = dt.date(today.year + y, m + 1, n)
        except ValueError:
            continue
        if d >= today:
            return d
    return None


def moment(text: str, now: float) -> tuple[float, list[tuple[int, int]]] | None:
    """The time that is named, and where it stands in the text."""
    m = _SPAN.search(text)
    g = [x for x in m.groups() if x] if m else []
    apart = m and f"{text[:m.start()]}{' ' * (m.end() - m.start())}{text[m.end():]}"
    if m and len(g) == 2 and re.match(r"day|week", g[1], re.I) and _CLOCK.search(apart):  # "in 3 days at 11 am": the day from the one, the hour from the other
        if re.match(r"for\b", m[0], re.I):
            return moment(apart, now)  # "book a hotel for 2 days at 5 pm"
        then = dt.datetime.fromtimestamp(now + _seconds(g[0], g[1]))
        got = moment(apart, dt.datetime.combine(then.date(), dt.time()).timestamp())
        return got and (got[0], [m.span(), *got[1]])
    if m:
        return now + sum(_seconds(g[i], g[i + 1]) for i in range(0, len(g), 2)), [m.span()]
    t, spans, day, part = dt.datetime.fromtimestamp(now), [], None, None
    if m := _DATE.search(text):
        try:
            day = t.date().replace(year=int(m[5] or t.year), month=[x[:3] for x in _MONTHS].index((m[2] or m[3]).lower()[:3]) + 1, day=int(m[1] or m[4]))
        except ValueError:
            return None
        day = day.replace(year=day.year + 1) if day < t.date() and not m[5] else day
        spans.append(m.span())
    elif (m := _NTH.search(text)) and 1 <= int(m[1]) <= 31:
        day = _next_nth(t.date(), int(m[1]), (m[2] or "").lower())
        if not day:
            return None
        spans.append(m.span())
    elif m := _DAY.search(text):
        if m[5]:
            ahead = (DAYS.index(m[5].lower()) - t.weekday()) % 7 or 7
        else:
            ahead = 2 if m[1] else 1 if m[2] else 0
        day, part = t.date() + dt.timedelta(days=ahead), "night" if m[4] else None
        spans.append(m.span())
    clock = next((m for m in _CLOCK.finditer(text) if not any(m.start() < b and a < m.end() for a, b in spans)), None)  # not the "by 30" of "by 30 December"
    if (p := _PART.search(text)) and (day or clock or re.match(r"(?:in|at|this)\b", p[0], re.I)):
        part = p[1].lower()
        spans.append(p.span())
    if not clock and not day and not part:
        return None
    if clock:
        h, mi, half = int(clock[1] or clock[4]), int(clock[2] or clock[5] or 0), (clock[3] or clock[6] or "").lower()
        if h > 23 or mi > 59 or (half[:1] in ("a", "p") and not 1 <= h <= 12):
            return None
        spans.append(clock.span())
        if half[:1] in ("a", "p"):
            h = h % 12 + (12 if half[0] == "p" else 0)
        elif h <= 12 and part in ("afternoon", "evening", "night", "noon"):
            h = h % 12 + (0 if part == "night" and h == 12 else 12)
        elif 1 <= h <= 11 and part != "morning":
            if day and day != t.date():
                h += 12 if h < 7 else 0  # "tomorrow at 5" is hardly ever at night
            elif (h, mi) <= (t.hour, t.minute):
                h += 12  # said at three in the afternoon, "at 6" is this evening
    else:
        h, mi = PARTS[part] if part else (9, 0)
    at = dt.datetime.combine(day or t.date(), dt.time(h, mi))
    if at.timestamp() <= now:
        if day:
            return None  # "today at 9" when it is ten already
        at += dt.timedelta(days=1)
    return at.timestamp(), spans


_SAYS = re.compile(r"\s(?:to|that|about|of)\b|:\s", re.I)
_VERB = re.compile(r"\b(?:check|tell|give|show|send|look|find|search|open|play|summari[sz]e|read|compare|get|remind)\b", re.I)


def _aimed(t: str, start: int, says: re.Pattern) -> str:
    """The text with every time blanked out that belongs to the thing itself: in "remind me tomorrow at 7 pm that my exam is on 5 January" that is the exam's day. The length stays the same."""
    cut = m.start() if (m := says.search(t, start)) else len(t)
    head, tail = t[:cut], t[cut:]
    days = lambda s: sorted((m.span() for rx in (_SPAN, _DATE, _NTH, _DAY) for m in rx.finditer(s)))
    gone = []
    if days(head):
        gone = days(tail) + ([m.span() for rx in (_CLOCK, _PART) for m in rx.finditer(tail)] if _CLOCK.search(head) or _PART.search(head) or _SPAN.search(head) else [])
    elif len(d := days(tail)) > 1:
        gone = [x for x in d[:-1] if x[1] <= d[-1][0]]  # "book the ticket for 5 January tomorrow at 10": the last one is when
    for a, b in gone:
        tail = tail[:a] + "_" * (b - a) + tail[b:]
    return head + tail


def _without(text: str, spans: list[tuple[int, int]]) -> str:
    for a, b in sorted(spans, reverse=True):
        text = text[:a] + " " + text[b:]
    return " ".join(text.split())


def read(text: str, now: float | None = None) -> dict | None:
    """What to do and when. "late" if that time is over, "when" if the time is missing. None if nothing is to be done later."""
    now, t = now or time.time(), " ".join(text.split())
    t = re.sub(r"\b(morning|evening)\s+(?:at\s+)?(\d{1,2}(?:[:.]\d\d)?)(?=\W*$|\s*,|\s+(?:to|that|wake|remind|o'?clock|please)\b)", lambda m: f"{m[2]} {'am' if m[1].lower() == 'morning' else 'pm'}", t, flags=re.I)  # "tomorrow morning 6" was eight o'clock
    if len(t) > 300 or re.search(r"\b(?:every|each|daily|hourly|weekly)\b", t, re.I):
        return None
    if m := _TIMER.match(t):
        g = [x for x in m.groups()[:4] if x]
        return {"next": now + _seconds(g[0], g[1]), "task": f"remind me to {m['why']}" if m["how"] and m["how"].lower() == "to" else f"remind me that the timer for {m['why'] or f'{g[0]} {g[1]}'} is over"}
    remind, alarm, wake = _REMIND.match(t), _ALARM.match(t), re.search(r"\bwake\s+me\b", t, re.I)
    if wake and alarm and not _CLOCK.search(t) and re.search(r"\bwake\s+me(?:\s+up)?\b[^\d]{0,30}\s\d{1,2}(?:[:.]\d\d)?\W*$", t, re.I) and not re.search(r"\b(?:in|after|on|the)\s+\d+\W*$", t, re.I):
        t = re.sub(r"\s(\d{1,2}(?:[:.]\d\d)?)\W*$", r" at \1", t)  # "wake me up saturday 7"
    if wake and not alarm and (m := re.fullmatch(rf"((?:(?:today|tomorrow|day after tomorrow|tonight|on|at|by|this|next|coming|the|early|sharp|morning|{'|'.join(DAYS)}|\d{{1,2}}(?:[:.]\d\d)?\s?(?:am|pm|a\.m\.?|p\.m\.?|o'?clock)?)[\s,]+)+)(?:please\s+)?wake\s+me(?:\s+up)?(?:\s+(?:please|pls|bro))?\W*", t, re.I)) and re.search(r"\d", m[1]):
        return read("wake me up " + re.sub(r"(?<![\d:.])((?:1[0-2]|0?[1-9])(?:[:.]\d\d)?)(?!\s*(?:am|pm|a\.m|p\.m)|[\d:.])", r"\1 am", m[1], flags=re.I), now)  # "tomorrow 6 am wake me up"
    if remind and re.match(r"\s*(?:what|who|whom|whose|how|why|when|where|which|again)\b", t[remind.end():], re.I):
        return None  # "remind me what a noun is"
    aim = _aimed(t, remind.end(), _SAYS) if remind else t if alarm or wake else _aimed(t, len(re.match(_LEAD, t, re.I)[0]), _VERB)
    got = moment(re.sub(r"(?<![\d:.])((?:1[0-2]|0?[1-9])(?:[:.]\d\d)?)(?![\d:.]\d)(?=\W*$|\s+(?!am|pm|a\.m|p\.m)[a-z])", r"\1 am", t, count=1, flags=re.I) if wake and _CLOCK.search(t) and not _PART.search(t) else aim, now)
    if remind or alarm:
        if not got:
            gone = _DAY.search(t) or _NTH.search(t)
            return {"when": True} if remind and not gone and len(t.split()) > 2 else {"late": True} if gone else {"when": True} if alarm else None
        rest = "" if wake else _without(t, got[1])
        rest = re.sub(_LEAD + r"(?:remind\s+me|(?:set|put|create)\s+(?:an?\s+|the\s+|my\s+)?(?:alarm|reminder)|wake\s+me(?:\s+up)?)\b", "", rest, flags=re.I)
        rest = re.sub(r"^\W*(?:(?:at|on|in|by|for|to|that|about|of)\b\s*)+|(?:\s*\b(?:at|on|in|by|for))+\W*$|^\W+", "", rest, flags=re.I).strip(" ,.!")
        return {"next": got[0], "task": f"remind me {'to ' if re.search(r'\bto\b', t, re.I) and rest else ''}{rest}" if rest else "remind me that it is time" + (" to get up" if wake else "")}
    if got and min(a for a, _ in got[1]) <= len(re.match(_LEAD, t, re.I)[0]):  # the time comes first
        rest = re.sub(r"^\W+|^\W*(?:and|then)\s+", "", _without(t, got[1]))
        if _WORK.match(rest) and len(rest.split()) > 1:
            return {"next": got[0], "task": rest}
    return None


def spoken(at: float, now: float | None = None) -> str:
    """"at 18:00", "tomorrow at 09:00", "on Friday 25 December at 09:00", and with the year if that is far away."""
    now = now or time.time()
    d, days = dt.datetime.fromtimestamp(at), (dt.date.fromtimestamp(at) - dt.date.fromtimestamp(now)).days
    clock = d.strftime("%H:%M:%S" if at - now < 90 else "%H:%M")
    return f"at {clock}" if not days else f"tomorrow at {clock}" if days == 1 else f"on {d.strftime('%A')} {d.day} {d.strftime('%B')}{f' {d.year}' if days > 180 and d.year != dt.date.fromtimestamp(now).year else ''} at {clock}"


# ---- questions and changes to what was set
SHOW = re.compile(_LEAD + r"(?:(?:show|list|see|tell|check)(?: me)?\s+|what(?:['’]?s| are| is)?\s+|which\s+|(?:do|have) i (?:have|set|got)\s+)(?:all\s+)?(?:of\s+)?(?:(?:my|the|active|any|other)\s+)*(?:reminders?|alarms?|timers?)(?:\s+(?:do i have|are (?:set|on|active|there|running)|have i set|did i set|set|now|do you have|for (?:today|me)))*[?.!\s]*$|^\W*(?:my|all)\s+(?:reminders|alarms|timers)\W*$", re.I)
LEFT = re.compile(_LEAD + r"(?:how (?:much (?:more )?time|long|many (?:more )?(?:minutes|seconds))(?:['’]?s| is| are)?(?: there)?\s*(?:left|remaining|to go|until it(?: rings| goes off| ends)?)|(?:what(?:['’]?s| is) the )?time (?:left|remaining))(?:\s+(?:on|for|in|of)\s+(?:the|my|it|this)?\s*(?:timer|alarm|reminder)?)?(?:\s+now)?[?.!\s]*$", re.I)
_MOVE = re.compile(_LEAD + r"(?:(?:no|actually|sorry|wait)[\s,]+)*(?:change|move|make|set|shift|push|reschedule|postpone|delay)\s+(?:it|this|that|(?:the|my)\s+(?P<what>alarm|reminder|timer))(?:\s+(?:back|instead))?\s+(?P<t>.+?)(?:\s+(?:instead|please|pls))*[.!\s]*$", re.I)
_BARE = re.compile(r"^(?:(?:to|for|at)\s+)?(\d{1,2})(?:[:.](\d\d))?\s*(am|pm|a\.m\.?|p\.m\.?|o['’]?clock)?$", re.I)
_BY = re.compile(rf"^(?P<by>by\s+)?{_N}[\s-]*{_U}(?:\s+(?P<way>later|earlier|sooner|back|more))?$", re.I)
_BEFORE = re.compile(_LEAD + rf"remind\s+me\s+{_N}[\s-]*{_U}\s+(?:before|prior to|ahead of)\b", re.I)


_CLOCKED = r"(?:(?:tomorrow|today|tonight)\s+)?(?:at\s+)?\d{1,2}(?:[:.]\d\d)?\s*(?:[ap]\.?m\.?|o['’]?clock)?(?:\s+(?:tomorrow|today|tonight|in the (?:morning|evening|afternoon)))?"
_RATHER = re.compile(rf"^\W*(?:(?:actually|no|nah|sorry|wait|oops|i mean|i meant|rather|better|nahi|nahin|kaadu)\b[\s,.]*)+(?:(?:at|to|for|it is|it's)\s+)?(?P<t>{_CLOCKED})(?:\s+(?:instead|please|not \d[\w:. ]{{0,8}}))?\W*$|^\W*(?:at\s+)?(?P<t2>{_CLOCKED})\s+instead\W*$", re.I)


def corrected(text: str) -> str:
    """"Actually 6:30", right after an alarm was set for 6, moves that alarm. It had made a second one, and the first still rang."""
    m = _RATHER.match(" ".join(text.split()))
    return f"change it to {m['t'] or m['t2']}" if m else text


def moved(text: str, old: float, now: float | None = None) -> tuple[bool, float]:
    """"Change it to 6:30": whether that is asked, and the new time (0 if it is not clear). "6:30" is the one that is nearest to the time before."""
    now, m = now or time.time(), _MOVE.match(" ".join(text.split()))
    if not m or re.search(r"\b(?:every|each|daily|hourly|weekly)\b", text, re.I):
        return False, 0
    t, was = m["t"], dt.datetime.fromtimestamp(old)
    if (b := _BY.match(re.sub(r"^(?:to|for)\s+", "", t, flags=re.I))) and (b["by"] or b["way"]):
        s = _seconds(b[2], b[3])
        new = old - s if (b["way"] or "").lower() in ("earlier", "sooner") else old + s
    elif b:
        new = now + _seconds(b[2], b[3])
    elif b := _BARE.match(t):
        h, mi, half = int(b[1]), int(b[2] or 0), (b[3] or "").lower()[:1]
        if h > 23 or mi > 59 or half in ("a", "p") and not 1 <= h <= 12:
            return True, 0
        hours = [h % 12 + 12 * (half == "p")] if half in ("a", "p") else [h] if h > 12 or h == 0 else [h % 12, h % 12 + 12]
        new = min((x for d in (-1, 0, 1) for y in hours if (x := dt.datetime.combine(was.date() + dt.timedelta(d), dt.time(y, mi)).timestamp()) > now), key=lambda x: abs(x - old), default=0)
    elif got := moment(t, now):
        new, c = got[0], _CLOCK.search(t)
        day = dt.datetime.fromtimestamp(new).date()
        if not c and not _PART.search(t) and not _SPAN.search(t):
            new = dt.datetime.combine(day, was.time()).timestamp()  # "to Friday" keeps the time of day
        elif c and not (c[3] or c[6]) and not _PART.search(t):  # "tomorrow at 6:30" for an alarm at 6 is in the morning
            h = dt.datetime.fromtimestamp(new)
            both = [x for y in (h.hour % 12, h.hour % 12 + 12) if (x := dt.datetime.combine(day, dt.time(y, h.minute)).timestamp()) > now] if h.hour % 12 else [new]
            new = min(both, key=lambda x: abs((d := dt.datetime.fromtimestamp(x)).hour * 60 + d.minute - was.hour * 60 - was.minute), default=0)
    else:  # "make it shorter" is about something else
        return bool(m["what"] or re.search(r"\b(?:half|quarter|past|o['’]?clock|later|earlier|sooner|morning|noon|afternoon|evening|night|midnight)\b", t, re.I)), 0
    return True, new if new > now else 0


_ALSO = r"(?:too|also|as\s+well|again|additionally|bhi|kuda)"
_AGAIN = re.compile(rf"^\W*(?:(?:(?:and|plus|then|ok(?:ay)?|now|please|same|the\s+same(?:\s+(?:thing|alarm|reminder|time))?|{_ALSO}|(?:(?:set|add|put|create)\s+)?(?:one\s+more|another(?:\s+one)?|a\s+second(?:\s+one)?)(?:\s+(?:alarm|reminder))?|(?:do|set|add|repeat)\s+(?:it|that|the\s+same|this)|remind\s+me|wake\s+me(?:\s+up)?)\b[\s,]*)+)", re.I)
_TOO = re.compile(rf"[\s,]*\b{_ALSO}(?:\s+please)?\W*$", re.I)


def another(text: str, task: str, at: float, now: float | None = None) -> list[dict]:
    """"And on Saturday too", "also at 10 am tomorrow", right after a reminder: the same once more. A model said "I will remind you on Saturday too" and set nothing."""
    now, t = now or time.time(), " ".join(text.split())
    lead, tail = _AGAIN.match(t), _TOO.search(t)
    if len(t) > 80 or not (lead or tail) or re.search(r"\b(?:every|each|daily|hourly|weekly)\b", t, re.I):
        return []
    t = _TOO.sub("", t)[lead.end() if lead else 0:].strip(" ,.?!")
    was, rows = dt.datetime.fromtimestamp(at), []
    parts = [p for p in re.split(r"\s*(?:,|\band\b)\s*", t) if p]
    named = ""
    for p in parts:
        q = re.sub(rf"^(?=(?:{'|'.join(DAYS)}|tomorrow|today)\b)", "on ", re.sub(r"^(?=\d{1,2}(?:[:.]\d\d)?\s*(?:[ap]\.?m\b|\W*$))", "at ", p, flags=re.I), flags=re.I)
        q = re.sub(r"\bon (?=tomorrow|today)", "", q, flags=re.I)
        day, clock, span = _DAY.search(q) or _DATE.search(q) or _NTH.search(q), _CLOCK.search(q), _SPAN.search(q)
        if not span and not clock and not _PART.search(q):
            q += f" at {was:%I:%M %p}"  # another day, the same time
        elif not span and not day and (named or was.date() > dt.date.fromtimestamp(now)):
            q += f" {named or f'on {was.day} {_MONTHS[was.month - 1]}'}"  # another time, the same day
        named = day[0] if day else named
        got = moment(q, now)
        if not got or re.sub(r"\b(?:at|on|in|by|for|the|to|time|same|please|me)\b|\W+", "", _without(q, got[1]), flags=re.I):
            return []
        new = got[0]
        if clock and not (clock[3] or clock[6]) and not _PART.search(q) and not span:  # "at 6:30", after an alarm at 6 in the morning
            d = dt.datetime.fromtimestamp(new)
            both = [x for h in (d.hour % 12, d.hour % 12 + 12) if (x := dt.datetime.combine(d.date(), dt.time(h, d.minute)).timestamp()) > now]
            new = min(both, key=lambda x: abs((y := dt.datetime.fromtimestamp(x)).hour * 60 + y.minute - was.hour * 60 - was.minute), default=0)
        if new > now and abs(new - at) > 30:
            rows.append({"next": new, "task": task})
    return rows


_SAID = re.compile(r"\bI(?:['’]ll|\s+will)\s+(?:also\s+|now\s+|then\s+)?(?:remind|wake|alert|notify|ping)\s+you\b|\bI(?:['’]ve|\s+have)?\s+(?:also\s+|now\s+|just\s+)?(?:set|added|created|scheduled|updated|changed|moved)\s+(?:up\s+)?(?:an?|the|your|another|both|two|that|this|it)?\s*(?:\w+\s+){0,3}(?:reminders?|alarms?|timers?|calendar)\b|\b(?:reminders?|alarms?|timers?)\s+(?:(?:is|are|has been|have been|was)\s+)?(?:now\s+)?(?:set|scheduled|created|updated|changed)\b", re.I)


def promised(reply: str, asked: str) -> bool:
    """A model says that it set a reminder. It cannot, so nobody would be woken. Not when it was asked to write such a sentence."""
    return bool(_SAID.search(reply)) and len(reply) < 600 and not re.search(r"\b(?:write|draft|rewrite|reply|message|e-?mail|letter|text|story|poem|dialog\w*|script|translate|say|meaning|mean|how (?:do|can|to)|code|program)\b", asked, re.I)


def before_it(text: str, said: str, now: float | None = None, earlier: str = "") -> dict | None:
    """"Remind me 15 minutes before it", after "Your second meeting is at 12:00". earlier: where the day is named, if not there."""
    now = now or time.time()
    if not (m := _BEFORE.match(" ".join(text.split()))):
        return None
    said = re.sub(r"\b(?:12\s*)?noon\b", "12 pm", said, flags=re.I)
    clocks = {c.lower() for c in re.findall(r"\b\d{1,2}(?:[:.]\d\d)?\s*(?:[ap]\.?m\b\.?)|\b\d{1,2}:\d\d\b|(?<=\bat )\d{1,2}\b(?![:.]\d)", said, re.I)}
    days = {d[0].lower() for t in (said, earlier) for d in [*_DATE.finditer(t), *_DAY.finditer(t)]} if not (_DATE.search(said) or _DAY.search(said)) else {(_DATE.search(said) or _DAY.search(said))[0]}
    if len(clocks) != 1 or len(days) > 1 or not (got := moment(f"{' '.join(days)} at {clocks.pop()}", now)):
        return None
    at = got[0] - _seconds(m[1], m[2])
    return {"next": at, "task": f"remind me that it starts in {m[1]} {m[2]}, at {dt.datetime.fromtimestamp(got[0]):%H:%M}"} if at > now else {"late": True}


_EACH = re.compile(_LEAD + r"(?:remind\s+me|(?:set|put|create)\s+(?:an?\s+|the\s+|my\s+)?(?:reminders?|alarms?)(?:\s+for\s+me)?)\s+(?:(?P<n>an?|one|two|three|\d{1,2})\s+(?P<u>days?|weeks?)|(?P<the>the\s+(?:day|evening|night)))\s+(?:before|prior to|ahead of)\s+(?:(?:each|every|all)(?:\s+(?:one|of (?:them|these|those)|the|my))*|them|these|those)(?:\s+(?:exams?|tests?|papers?|dates?|events?|meetings?|deadlines?|birthdays?|ones?))?(?:\s+at\s+(?P<at>\d{1,2}(?:[:.]\d\d)?\s*(?:[ap]\.?m\.?)?))?\W*$", re.I)


def before_each(text: str, told: str, now: float | None = None) -> list[dict]:
    """"Remind me one day before each", after "maths 5 jan, physics 8 jan": one reminder for each of the days in told, which are the user's own words."""
    now = now or time.time()
    if not (m := _EACH.match(" ".join(text.split()))):
        return []
    n = 1 if m["the"] else {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3}.get(m["n"].lower()) or int(m["n"])
    back = n * (7 if (m["u"] or "").lower().startswith("week") else 1)
    hour = m["at"] or ("7 pm" if m["the"] and not re.search(r"day", m["the"], re.I) else "9 am")
    out, end = [], 0
    for d in _DATE.finditer(told):
        name = re.split(r"[,;:\n.]|\band\b", re.sub(r"[\s:–—-]*(?:\b(?:is|are|on|by|at|exam is|falls)\b[\s:–—-]*)*$", "", told[end:d.start()], flags=re.I))[-1].strip(" -–—*|")
        name = re.sub(r"^(?:(?:my|the|our|i have(?: got)?|there (?:is|are))\s+)*(?:\w+\s+)?(?:exams?|tests?|papers?|dates?|meetings?|bills?|birthdays?|deadlines?)\s+(?:are|is)\s+(?:on\s+)?|^(?:my|our|the|i have(?: got)?)\s+", "", name, flags=re.I)
        end = d.end()
        got = moment(f"{d[0]} at {hour}", now)
        if not got or not name or len(name) > 60:
            continue
        at = (dt.datetime.fromtimestamp(got[0]) - dt.timedelta(days=back)).timestamp()
        on = dt.datetime.fromtimestamp(got[0])
        far = "tomorrow" if back == 1 else f"in {back} days"
        if at > now:
            out.append({"next": at, "task": f"remind me that {name[:1].upper() + name[1:]} is {far}, on {on:%A} {on.day} {on:%B}"})
    return out[:12]


_THEN = re.compile(_LEAD + r"(?:(?:set|put|create|keep)\s+(?:an?\s+|the\s+|my\s+)?(?P<w>alarm|reminder)\s+(?:for|at|to)\s+(?:that|it|then|this|(?:that|this|the same) time)|(?P<w2>wake\s+me(?:\s+up)?|remind\s+me)\s+(?:then|at (?:that|this) time))(?:\s+(?:please|pls|too|also))*\W*$", re.I)


def at_it(text: str, said: str, earlier: str = "", now: float | None = None) -> dict | None:
    """"Set an alarm for that", after "Aim to wake up by 5:00 am". A time to get up counts before the other times in the answer."""
    now = now or time.time()
    if not (m := _THEN.match(" ".join(text.split()))):
        return None
    clock = r"(\d{1,2}(?:[:.]\d\d)?\s*[ap]\.?m\b|\d{1,2}:\d\d(?!\s*(?:hours|hrs)))"
    said = re.sub(r"[*_]+", "", said)
    up = re.search(rf"\b(?:wake|get|be)\s+up\b[^.\n]{{0,25}}?\b{clock}|\balarm\b[^.\n]{{0,20}}?\b{clock}", said, re.I) if (m["w"] or m["w2"]).lower() != "reminder" else None
    up = up or (re.search(rf"\b(?:leave|start|set (?:off|out)|depart|go)\b[^.\n]{{0,30}}?\b(?:at|by|around)\s+()?{clock}", said, re.I) if not re.search(rf"\b(?:wake|get|be)\s+up\b", said, re.I) else None)  # "Leave home at 4:00 am. That gets you there by 4:45"
    clocks = {c.lower() for c in re.findall(rf"\b{clock}", said, re.I)}
    at = (up[1] or up[2]) if up else clocks.pop() if len(clocks) == 1 else ""
    days = {d[0].lower() for t in ([said] if _DATE.search(said) or _DAY.search(said) else [earlier]) for d in [*_DATE.finditer(t), *_DAY.finditer(t)]}
    if not at or len(days) > 1 or not (got := moment(f"{' '.join(days)} at {at}", now)):
        return None
    return {"next": got[0], "task": "remind me that it is time" + (" to leave" if up and re.match(r"leave|start|set|depart|go", up[0], re.I) else " to get up" if up or (m["w2"] or "").lower().startswith("wake") else "")}


def left(at: float, now: float | None = None) -> str:
    s = max(0, round(at - (now or time.time())))
    h, mi, s = s // 3600, s % 3600 // 60, s % 60
    show = [f"{n} {u}{'s' * (n != 1)}" for n, u in ((h, "hour"), (mi, "minute"), (0 if h else s, "second")) if n]
    return " and ".join(show) or "less than a second"
