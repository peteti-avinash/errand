"""Loops: a request that repeats, such as "every morning at 8 tell me the news". They run while Errand is open."""
import re
import time

UNITS = {"min": 60, "h": 3600, "d": 86400, "w": 7 * 86400}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PARTS = {"morning": (8, 0), "noon": (12, 0), "afternoon": (15, 0), "evening": (18, 0), "night": (21, 0)}
# a clock time: "at 8", "8:30", "8 pm". A bare number is an amount: "every morning 3 facts"
_CLOCK = r"(?:(?:at|around|by)\s+(\d{1,2})(?:[:.](\d\d))?\s*(am|pm|a\.m\.|p\.m\.|o'?clock)?|(\d{1,2})(?=[:.]\d\d|\s*(?:am|pm|a\.m\.|p\.m\.|o'?clock))(?:[:.](\d\d))?\s*(am|pm|a\.m\.|p\.m\.|o'?clock)?)(?![\w%])"
_AT = rf"(?:\s*,?\s*\b{_CLOCK})?"
_EVERY = re.compile(rf"\b(?:every|each)\s+(?:(\d+|two|three|four|five|six|ten|fifteen|thirty|other|half)\s*(?:an?\s+)?)?(second|sec|minute|min|hour|hr|day|week|month|weekday|weekend|morning|noon|afternoon|evening|night|{'|'.join(DAYS)})s?\b(?P<more>(?:\s*(?:,|and|&)+\s*(?:every\s+)?(?:{'|'.join(DAYS)})s?\b)*){_AT}", re.I)
_ALSO = re.compile(rf"\b(?:(hourly)|(daily)|(weekly))\b{_AT}", re.I)
_SHORT = re.compile(r"^\s*/(?:loop|every)\s+(\d+)\s*(m|min|mins|minutes?|h|hr|hours?|d|days?)\b\s*(.+)$", re.I | re.S)
VAGUE = re.compile(r"\bevery\s+(x|n|few|some|couple of|__+|\?+)\s*(?:min(?:ute)?|hour|hr|day|sec(?:ond)?)s?\b", re.I)
_NUM = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "fifteen": 15, "thirty": 30, "other": 2, "half": 0.5}
_LEAD = r"^\W*(?:(?:please|can you|could you|i want you to|ok|okay|and|now)\s+)*"
_DO = re.compile(_LEAD + r"(?:(?:keep|continue)\s+(?:on\s+)?(?:checking|looking|watching|tracking|monitoring|searching)|check|tell me|remind|give me|show me|send me|look up|look at|monitor|watch|track|summari[sz]e|update|notify|alert|compare|report|refresh|get me|get the|list|make it|change it|set it|run it|run this|do it|do this|repeat|search|scan|find|post)\b", re.I)
_DO_OFTEN = re.compile(_LEAD + r"(?:open|play|ask|get|do|run|read|go to|see|say|sing|write|translate|speak)\b", re.I)  # only with minutes or hours
_THAT = re.compile(r"\b(?:open|available|held|published|shown|played|used|happening|new)\s*$|\b(?:that|which|who|when|why|how|if|runs?|leaves?|goes|departs?|happens?|rises?)\b[^,]*$", re.I)  # "trains that run every day"
_TELLS = re.compile(r"^(?:i|i'm|i’m|my|we|our|he|she|they|it|the|there|people|someone|is|was|are|were|has|have)\b", re.I)  # "every morning I go to the gym"
LEAST = 60  # seconds
STOP = re.compile(r"^\W*(?:(?:please|ok(?:ay)?|now|enough|no|bro)[\s,.!]+)*(?:(?:stop|cancel|end|pause|delete|remove|quit|(?:turn|switch) off|no more)(?:\s+(?:the|this|that|my|all|these|both|it))*(?:\s+(?:loops?|repeating(?: (?:it|this|that))?|reminders?|timers?|alarms?|messages?|updates?))?"
                  r"|stop (?:telling|sending|showing|giving|checking|reminding|searching|doing|saying|asking)\b.{0,60}|no more \w+(?: \w+)?|(?:turn|switch) (?:it|this|that|the loop) off)(?:\s+(?:now|please|here))*\W*$", re.I)  # only heard in a chat that has a loop
_CHANGE = re.compile(r"^(?:please\s+)?(?:make|change|set|do|run|repeat)\s+(?:it|this|that|the loop|this loop)(?:\s+(?:to|run|repeat|instead))*$", re.I)


_DATES = re.compile(r"\b(?:(?:on|by)\s+)?(?:the\s+)?(?:\d{1,2}(?:st|nd|rd|th)(?:\s*(?:,|and|&)\s*(?:the\s+)?\d{1,2}(?:st|nd|rd|th))*(?:\s+(?:day\s+)?of\b)?|\d{1,2}\s+of\b|(?:last day|end)(?:\s+of\b)?)", re.I)


def changes(a: dict) -> bool:
    """"Make it every 5 minutes" changes the loop of this chat instead of starting another."""
    return bool(_CHANGE.match(a["task"]))


def read(text: str) -> dict | None:
    """"Check the price every 2 hours" gives how often, and the request without it. None if nothing is to be repeated."""
    if m := _SHORT.match(text):
        every = int(m[1]) * UNITS["min" if m[2][0].lower() == "m" else m[2][0].lower()]
        return {"every": max(LEAST, every), "at": None, "day": None, "task": m[3].strip()}
    m, short = _EVERY.search(text), False
    if not m:
        m, short = _ALSO.search(text), True
    if not m:
        return None
    starts = not re.sub(r"\W|\b(?:please|and|ok|okay|in|at|for)\b", "", text[:m.start()], flags=re.I)
    if short:
        unit, count, at = ("hour" if m[1] else "day" if m[2] else "week"), 1, m.groups()[3:9]
    else:
        unit, count, at = m[2].lower(), _NUM.get((m[1] or "1").lower()) or float(m[1] or 1), m.groups()[3:9]
    at = at[:3] if at[0] else at[3:]
    often = unit in ("second", "sec", "minute", "min", "hour", "hr")
    timed = at[0] is not None and not often
    cut = m.span() if timed or at[0] is None else (m.start(), m.end(2 if not short else 0))
    if not starts and (not (_DO.search(text) or (often and _DO_OFTEN.search(text))) or _THAT.search(text[:m.start()]) or text.rstrip().endswith("?")):
        return None  # only a clear order repeats; "write that I am free every Monday" does not
    rest = text[:cut[0]] + " " + text[cut[1]:]
    if not timed and not often and (c := re.search(rf"\b{_CLOCK}", rest, re.I)):  # "every day check the price at 6 pm"
        at, timed, rest = (c.groups()[:3] if c[1] else c.groups()[3:]), True, rest[:c.start()] + " " + rest[c.end():]
    dates = ""
    if unit == "month" and count == 1:  # "on the 5th of every month", "every month on the 1st and 15th", "on the last day of every month"
        if n := _DATES.search(rest):
            dates, rest = ",".join(f"m{min(31, int(x))}" for x in re.findall(r"\d+", n[0]) if int(x)) or "m31", rest[:n.start()] + " " + rest[n.end():]
        else:
            dates = f"m{time.localtime().tm_mday}"
    task = re.sub(r"\s{2,}", " ", rest).strip(" ,.:;-")
    task = re.sub(r"^(?:please\s+|and\s+|then\s+)+", "", task, flags=re.I)
    task = re.sub(r"^(?:keep|continue)\s+(?:on\s+)?checking\s+", "check ", task, flags=re.I)
    if len(task) < 3 or (starts and _TELLS.search(task)):
        return None
    if often:
        return {"every": max(LEAST, int(count * (1 if unit.startswith("s") else 60 if unit.startswith("m") else 3600))), "at": None, "day": None, "task": task}
    h, mi = PARTS.get(unit, (9, 0))
    if timed:
        h, mi = int(at[0]), int(at[1] or 0)
        pm = (at[2] or "").lower().startswith("p") or (not at[2] and h < 12 and unit in ("evening", "night", "afternoon"))
        h = h % 12 + 12 if pm and h <= 12 else 0 if (at[2] or "").lower().startswith("a") and h == 12 else h
        if h > 23 or mi > 59:
            return None
    also = [d for d in DAYS if not short and re.search(d, m["more"] or "", re.I)]
    day = dates or (",".join(d for d in DAYS if d == unit or d in also) if unit in DAYS else "weekday" if unit == "weekday" else "saturday,sunday" if unit == "weekend" else None)
    every = {"week": 7, "month": 30}.get(unit, 7 if unit in DAYS and not also else 1) * 86400 * (count if not day else 1)
    return {"every": int(every), "at": f"{h:02d}:{mi:02d}", "day": day, "task": task}


_PART = re.compile(r"^\W*(?:(?:no|ok(?:ay)?|please|and|actually|sorry)[\s,.]+)*(?:make|change|set|move|shift|switch|update|push)\s+(?:it|this|that|(?:the|this|my)\s+(?:loop|reminder|time|date|day))(?:\s+(?:to|for|on|at|be))*\s+(?P<x>[^?]{1,40}?)(?:\s+(?:instead|please|now))*\W*$", re.I)


def partly(text: str, loop: dict) -> dict | None:
    """"Change it to 2nd" or "make it 8 pm": the rest stays as it was. The model said that it had changed it, and nothing had changed."""
    m = _PART.match(text)
    if not m or not loop.get("every") or not loop.get("at"):
        return None
    x, new = m["x"], {"every": loop["every"], "at": loop["at"], "day": loop["day"], "task": "make it"}
    if c := re.search(rf"\b{_CLOCK}", x if re.search(r"\b(?:at|around|by)\b", x, re.I) or re.search(r"\d\s*(?:am|pm|a\.m|p\.m|o'?clock)|\d[:.]\d\d", x, re.I) else "", re.I):
        h, mi, half = c.groups()[:3] if c[1] else c.groups()[3:]
        h, half = int(h), (half or "").lower()
        h = h % 12 + 12 if half.startswith("p") and h <= 12 else 0 if half.startswith("a") and h == 12 else h
        if h > 23 or int(mi or 0) > 59:
            return None
        new["at"], x = f"{h:02d}:{int(mi or 0):02d}", x[:c.start()] + " " + x[c.end():]
    days = [d for d in DAYS if re.search(rf"\b{d}s?\b", x, re.I)]
    if days:
        new.update(day=",".join(days), every=7 * 86400 if len(days) == 1 else 86400)
        x = re.sub(rf"\b(?:{'|'.join(DAYS)})s?\b", " ", x, flags=re.I)
    elif (n := _DATES.search(x)) and (loop["day"] or "").startswith("m") and (loop["day"] or "")[1:2].isdigit():
        new["day"] = ",".join(f"m{min(31, int(d))}" for d in re.findall(r"\d+", n[0]) if int(d)) or "m31"
        x = x[:n.start()] + " " + x[n.end():]
    if re.sub(r"\b(?:on|at|the|of|and|every|each|month|week)\b|[^\w]+", "", x, flags=re.I) or all(new[k] == loop[k] for k in ("every", "at", "day")):
        return None  # something else is said there
    return new


def following(loop: dict, after: float) -> float:
    """When it runs next, by the clock on the wall, also when the clocks change."""
    if not loop["at"]:
        return after + loop["every"]
    h, mi = map(int, loop["at"].split(":"))
    y, mo, d = time.localtime(after)[:3]
    step = 1 if loop["day"] else max(1, loop["every"] // 86400)
    for i in range(0, 400):
        t = time.mktime((y, mo, d + i, h, mi, 0, 0, 0, -1))
        wd = time.localtime(t).tm_wday
        if (loop["day"] or "").startswith("m") and loop["day"][1:2].isdigit():
            n, last = time.localtime(t).tm_mday, time.localtime(t + 86400).tm_mday == 1  # the 31st is the last day where there is none
            if t > after + 1 and any(n == int(x[1:]) or last and int(x[1:]) > n for x in loop["day"].split(",")):
                return t
            continue
        if t > after + 1 and (i == 0 or i % step == 0 or not loop.get("last")) and (not loop["day"] or (wd < 5 if loop["day"] == "weekday" else DAYS[wd] in loop["day"].split(","))):
            return t
    return after + loop["every"]


def in_words(loop: dict) -> str:
    if loop.get("until"):
        return f"{in_words({**loop, 'until': None})}, until {loop['until']}"
    n = loop["every"]
    if not n:
        return "once"
    if not loop["at"]:
        k, u = (n // 3600, "hour") if n % 3600 == 0 else (n // 60, "minute")
        return f"every {k} {u}s" if k > 1 else f"every {u}"
    d = n // 86400
    if (loop["day"] or "").startswith("m") and loop["day"][1:2].isdigit():
        nth = [int(x[1:]) for x in loop["day"].split(",")]
        return f"every month on the {' and the '.join('last day' if x == 31 else f'{x}{"th" if 10 < x < 14 else {1: "st", 2: "nd", 3: "rd"}.get(x % 10, "th")}' for x in nth)} at {loop['at']}"
    return (f"every {loop['day'] if loop['day'] == 'weekday' else ' and '.join(', '.join(loop['day'].title().split(',')).rsplit(', ', 1))}" if loop["day"] else "every day" if d == 1 else "every week" if d == 7 else f"every {d} days") + f" at {loop['at']}"
