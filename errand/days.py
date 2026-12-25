"""Dates and clocks: "how many days until christmas", "what day is 14 march 2027", "45 days from today", "time in tokyo". Plain arithmetic, so no model and no website is asked:
a website's date calculator took a minute, and a model names the wrong day of the week."""
import calendar
import datetime as dt
import re
from functools import cache
from zoneinfo import ZoneInfo, available_timezones

DAYS = list(calendar.day_name)
MONTHS = list(calendar.month_name)[1:]
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DAY = rf"(?:{'|'.join(d[:3].lower() + '(?:' + d[3:] + ')?' for d in DAYS)}|tues|weds|thurs?)"
_FEASTS = {"christmas eve": (24, 12), "christmas": (25, 12), "xmas": (25, 12), "new year eve": (31, 12), "new year": (1, 1), "valentine day": (14, 2), "valentine": (14, 2), "halloween": (31, 10), "republic day": (26, 1), "gandhi jayanti": (2, 10),
           "children day": (14, 11), "teacher day": (5, 9), "women day": (8, 3), "labour day": (1, 5), "may day": (1, 5), "year end": (31, 12), "end of the year": (31, 12), "end of this year": (31, 12), "end of year": (31, 12)}
_FREEDOM = {"in": (15, 8), "us": (4, 7), "pk": (14, 8), "bd": (26, 3)}
_D = r"(?P<{0}>[\w ,./'’-]{{1,40}}?)"
_LEAD = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|so|now|can you|could you|tell me|calculate|find|check|do you know|what(?:['’]?s| is| are)?|give me|exactly|the)\b[\s,]*)*"
_END = r"\s*(?:(?:from now|exactly|please|pls|now)\b\s*)?[?.!\s]*$"
_UNIT = r"(?P<unit>working days?|business days?|weekdays?|days?|weeks?|months?|years?|hours?|time|long)"
_MANY = rf"(?:how (?:many|much)\s+(?:more\s+)?{_UNIT}|(?:the\s+)?(?:number|no\.?) of {_UNIT.replace('unit', 'unit2')}|how (?P<long>long)|{_UNIT.replace('unit', 'unit3')}|(?P<diff>difference|duration|gap|countdown))"
_BETWEEN = re.compile(_LEAD + _MANY + r"\s*(?:are there|is it|is there|is|are|do we have|in|there)?\s*(?:between|from)\s+" + _D.format("a") + r"\s+(?:and|to|till|until|-)\s+" + _D.format("b") + _END, re.I)
_UNTIL = re.compile(_LEAD + _MANY + r"\s*(?:(?:are|is|do|we|i|have|there|it|left|remaining|remain|to go|more)\s+)*(?:until|untill|till|til|to|for|before)\s+" + _D.format("b") + r"(?:\s+(?:left|remaining|comes|is|starts))?" + _END, re.I)
_SINCE = re.compile(_LEAD + _MANY + r"\s*(?:(?:has|have|is|it|been|passed|gone by|ago|was)\s+)*(?:since|was|from)\s+" + _D.format("a") + r"(?:\s+till (?:now|today))?" + _END, re.I)
_WHICH = re.compile(_LEAD + r"(?:(?:which|what)\s+)?(?:week\s?)?day(?:\s+of\s+the\s+week)?\s+(?P<how>is|was|will|does|did|falls?|comes?)(?:\s+be)?(?:\s+on)?\s+" + _D.format("a") + r"(?:\s+(?:fall|falls|be|come|comes|was|is)(?:\s+on)?)?" + _END, re.I)
_IS_WHICH = re.compile(_LEAD + _D.format("a") + r"\s+(?P<how>is|was|falls on|comes on|will be)?\s*(?:on\s+)?(?:which|what)\s+(?:week\s?)?day" + _END, re.I)
_AWAY = re.compile(_LEAD + r"(?:(?:which|what)\s+)?(?:date|day)?\s*(?:(?:is|was|will|it|be|comes?|falls?|exactly)\s+)*(?P<n>\d{1,5}|an?|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?P<unit>working days?|business days?|days?|weeks?|months?|years?)\s+"
                   r"(?:(?P<way>from|after|before|since)\s+" + _D.format("a") + r"|(?P<ago>ago)|(?P<on>later|ahead))\s*[?.!\s]*$", re.I)
_AFTER = re.compile(_LEAD + r"(?:(?:which|what)\s+)?(?:date|day)\s+(?:(?:is|will|it|be|comes?|falls?)\s+)*(?P<way>after|in)\s+(?P<n>\d{1,5})\s+(?P<unit>days?|weeks?|months?|years?)\s*[?.!\s]*$", re.I)
_AGE = re.compile(_LEAD + r"(?:how old|age)\s+(?:(?:is|are|am|i|would|will|be|of|if|a|an|the|someone|somebody|person|people|child|baby|he|she|they|who|was|were)\s+)*born\s+(?:on\s+|in\s+)?" + _D.format("a") + r"\s*(?:now|today)?[?.!\s]*$", re.I)
_CLOCK = re.compile(_LEAD + r"(?:(?:current|local|present|exact)\s+)?time\s*(?:(?:is it|now|right now|is|it|currently)\s*)*(?:\s(?:in|at)\s+(?P<a>[a-z .'’-]{2,30}?))?(?:\s+(?:right now|now|today|currently|at the moment))?[?.!\s]*$", re.I)
_NOW = re.compile(_LEAD + r"(?:(?:which|what)\s+)?(?:(?:today['’]?s?|current)\s+)?(?:date|day)(?:\s+(?:is|it|today|now|and time|time|and|of today|of the week|will it be|is it))*[?.!\s]*$", re.I)
_MORE = re.compile(r"^\W*(?:(?:and|ok|so|then|what about|how about)[\s,]+)*(?:in\s+(?P<unit>working days|business days|days|weeks|months|hours)|(?:until|till|to|for)?\s*(?P<b>[\w ,./'’-]{3,40}?))\W*$", re.I)
_LEFT = re.compile(_LEAD + rf"how many {_UNIT}\s+(?:(?:are|is|do we have|have we)\s+)*(?:left|remaining|remain|to go)\s+(?:in|of|for)\s+(?:this|the|the current)\s+(?P<b>year|month)" + _END, re.I)
_TILL = re.compile(_LEAD + r"how\s+(?:long|many\s+(?:hours?|minutes?|mins?))\s*(?:(?:is|it|are|there|left)\s+)*(?:until|till|til|to|before)\s+(?:(?P<h>\d{1,2})(?:[:.](?P<m>\d\d))?\s*(?P<half>[ap])\.?m\.?|(?P<h2>\d{1,2}):(?P<m2>\d\d)|(?P<w>midnight|noon))" + _END, re.I)
_WHEN = re.compile(_LEAD + r"(?:when|(?:which|what)\s+date)\s*(?:['’]s|\s(?:is|was|will be|does|falls?))?\s+" + _D.format("a") + r"(?:\s+(?:this year|fall|falls|celebrated))?" + _END, re.I)
_THAT = re.compile(_LEAD + r"(?:(?:which|what)\s+)?(?:date|day)\s*(?:(?:is|was|will|it|be|on|the)\s+)*(?P<a>(?:the\s+)?day after tomorrow|(?:the\s+)?day before yesterday|tomorrow|yesterday|(?:(?:this|next|coming)\s+)?(?:" + "|".join(DAYS) + r"))" + _END, re.I)
# "kitne din bache hain", "christmas ko kitne din hai", "inka enni rojulu unnayi", "how many days left": until a day that is in the question or in the message before
_LANG = re.compile(r"^\W*(?:(?P<b>.{3,40}?)\s+(?:ke liye|aane mein|aane me|ko|tak|mein|me|ki|ku|varaku)\s+)?(?:(?:aur|abhi|ab|to|toh|inka|ippudu)\s+)*(?:(?P<hi>kitn[ae]\s+din)|(?P<te>enni\s+rojulu))"
                   r"(?:\s+(?:aur|abhi|bache|bacha|bacche|baaki|baki|reh gaye|rah gaye|hain|hai|he|h|unnayi|unnai|undi|unnay|migilayi))*(?:\s+(?P<b2>.{3,40}?)\s+(?:ke liye|ko|tak|mein|me|ki|ku|varaku))?\W*$", re.I)
_TO_GO = re.compile(_LEAD + rf"how many {_UNIT}\s+(?:(?:are|is|do we have|do i have|there|more)\s+)*(?:left|remaining|remain|to go|until then|till then)(?:\s+(?:now|for (?:it|that)|until (?:it|that|then)|till (?:it|that|then)))*[?.!\s]*$", re.I)
_SAID = re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MON}\b(?:,?\s+\d{{4}}\b)?|\b{_MON}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?:,?\s+\d{{4}}\b)?|\b\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}\b", re.I)
_COUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
# places that the list of time zones does not name. Countries only if they have one time
_PLACES = {"india": "Asia/Kolkata", "hyderabad": "Asia/Kolkata", "delhi": "Asia/Kolkata", "new delhi": "Asia/Kolkata", "mumbai": "Asia/Kolkata", "bangalore": "Asia/Kolkata", "bengaluru": "Asia/Kolkata", "chennai": "Asia/Kolkata", "pune": "Asia/Kolkata",
           "uk": "Europe/London", "england": "Europe/London", "britain": "Europe/London", "scotland": "Europe/London", "germany": "Europe/Berlin", "france": "Europe/Paris", "italy": "Europe/Rome", "spain": "Europe/Madrid", "netherlands": "Europe/Amsterdam",
           "switzerland": "Europe/Zurich", "ireland": "Europe/Dublin", "poland": "Europe/Warsaw", "sweden": "Europe/Stockholm", "norway": "Europe/Oslo", "greece": "Europe/Athens", "munich": "Europe/Berlin", "frankfurt": "Europe/Berlin", "milan": "Europe/Rome",
           "barcelona": "Europe/Madrid", "uae": "Asia/Dubai", "abu dhabi": "Asia/Dubai", "saudi arabia": "Asia/Riyadh", "saudi": "Asia/Riyadh", "china": "Asia/Shanghai", "beijing": "Asia/Shanghai", "south korea": "Asia/Seoul", "korea": "Asia/Seoul",
           "pakistan": "Asia/Karachi", "bangladesh": "Asia/Dhaka", "sri lanka": "Asia/Colombo", "nepal": "Asia/Kathmandu", "thailand": "Asia/Bangkok", "vietnam": "Asia/Ho_Chi_Minh", "philippines": "Asia/Manila", "malaysia": "Asia/Kuala_Lumpur", "bali": "Asia/Makassar",
           "oman": "Asia/Muscat", "kenya": "Africa/Nairobi", "nigeria": "Africa/Lagos", "south africa": "Africa/Johannesburg", "cape town": "Africa/Johannesburg", "washington": "America/New_York", "washington dc": "America/New_York", "boston": "America/New_York",
           "miami": "America/New_York", "atlanta": "America/New_York", "nyc": "America/New_York", "philadelphia": "America/New_York", "dallas": "America/Chicago", "houston": "America/Chicago", "austin": "America/Chicago", "texas": "America/Chicago",
           "san francisco": "America/Los_Angeles", "california": "America/Los_Angeles", "seattle": "America/Los_Angeles", "san jose": "America/Los_Angeles", "las vegas": "America/Los_Angeles", "la": "America/Los_Angeles", "san diego": "America/Los_Angeles",
           "new zealand": "Pacific/Auckland", "wellington": "Pacific/Auckland", "canberra": "Australia/Sydney", "montreal": "America/Toronto", "ottawa": "America/Toronto", "calgary": "America/Edmonton", "utc": "UTC", "gmt": "UTC"}


@cache
def _zones() -> dict[str, str]:
    real = (z for z in sorted(available_timezones()) if re.match(r"(?:Africa|America|Asia|Atlantic|Australia|Europe|Indian|Pacific)/", z))
    return {**{z.rsplit("/", 1)[1].replace("_", " ").lower(): z for z in real}, "japan": "Asia/Tokyo", "singapore": "Asia/Singapore", "hong kong": "Asia/Hong_Kong", **_PLACES}


def _near(day: int, month: int, today: dt.date, way: int) -> dt.date | None:
    """This day in the nearest year: way 1 today or later, -1 today or before, 0 in this year."""
    for y in range(today.year, today.year + 9 * (way or 1), way or 1):  # 29 February is not in every year
        try:
            d = dt.date(y, month, day)
        except ValueError:
            if not way:
                return None
            continue
        if not way or (d - today).days * way >= 0:
            return d
    return None


def date_of(text: str, today: dt.date, way: int = 1, home: str = "in") -> tuple[dt.date, bool, str] | None:
    """The date, whether its year was said, and the name of the feast if it is one."""
    t = re.sub(r"['’]s?\b|\b(?:the|on|of|date|this coming|coming)\b(?! (?:the |this )?year)|(?<=\d)(?:st|nd|rd|th)\b", " ", text.lower())
    t = " ".join(t.replace(",", " ").split()).strip(" .")
    if t in (near := {"today": 0, "now": 0, "tomorrow": 1, "yesterday": -1, "day after tomorrow": 2, "day before yesterday": -2}):
        return today + dt.timedelta(near[t]), True, ""
    if m := re.fullmatch(rf"(?:next |this )?({_DAY})", t):
        n = [d[:3].lower() for d in DAYS].index(m[1][:3])
        return today + dt.timedelta(((n - today.weekday()) % 7 or 7) if way >= 0 else -((today.weekday() - n) % 7 or 7)), True, ""
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):
        y, mo, d = map(int, m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d\d)", t):
        d, mo, y = map(int, m.groups())
        d, mo, y = *((mo, d) if mo > 12 or home == "us" and d <= 12 else (d, mo)), y + (2000 if y < 100 else 0)
    elif m := re.fullmatch(rf"(?:{_DAY} )?(?:(\d{{1,2}}) ?({_MON})|({_MON}) ?(\d{{1,2}}))(?: (\d{{4}}))?", t):
        d, mo, y = int(m[1] or m[4]), [x[:3].lower() for x in MONTHS].index((m[2] or m[3])[:3]) + 1, int(m[5] or 0)
    else:
        m = re.fullmatch(r"(.+?)(?: day)?(?: (\d{4}))?", t)
        feast = next((f for f in (re.sub(r"(?: day)?(?: \d{4})?$", "", t), m[1], f"{m[1]} day") if f in _FEASTS), "")
        at = _FEASTS.get(feast) or (_FREEDOM.get(home) if re.sub(r" \d{4}$", "", t) == "independence day" else None)
        if not at:
            return None
        got = date_of(f"{at[0]} {MONTHS[at[1] - 1]} {m[2] or ''}", today, way, home)
        return got and (got[0], got[1], " ".join(re.sub(r"\b\d{4}\b|^\W*(?:the|this|next)\b", "", text, flags=re.I).split()).strip(" ,.?"))
    if not y:
        return (at, False, "") if (at := _near(d, mo, today, way)) else None
    try:
        return dt.date(y, mo, d), True, ""
    except ValueError:
        return None


def _two(a: str, b: str, today: dt.date, home: str) -> tuple[dt.date, dt.date] | None:
    """"5 jan and 23 dec 2026", "20 dec to 5 jan": a year that was said for one counts for both, and the first comes first."""
    if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?", a.strip()) and (m := re.search(rf"\b{_MON}\b.*", b, re.I)):  # "between 1 and 10 march"
        a = f"{a} {m[0]}"
    x, y = date_of(a, today, 0, home), date_of(b, today, 0, home)
    if not x or not y:
        return None
    (x, fx, _), (y, fy, _) = x, y
    try:
        if fy and not fx:
            x = x.replace(year=y.year)
            x = x.replace(year=y.year - 1) if x > y else x
        elif not fy:
            y = y.replace(year=x.year)
            y = y.replace(year=x.year + 1) if y < x else y
    except ValueError:
        return None
    return min(x, y), max(x, y)


def _add(day: dt.date, n: int, unit: str) -> dt.date:
    if unit[0] in "my":
        months = day.year * 12 + day.month - 1 + n * (12 if unit[0] == "y" else 1)
        y, m = divmod(months, 12)
        return dt.date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1]))
    if unit.startswith(("work", "bus")):
        step = 1 if n >= 0 else -1
        for _ in range(abs(n)):
            day += dt.timedelta(step)
            while day.weekday() > 4:
                day += dt.timedelta(step)
        return day
    return day + dt.timedelta(n * (7 if unit[0] == "w" else 1))


def long(d: dt.date) -> str:
    return f"{DAYS[d.weekday()]}, {short(d)}"


def short(d: dt.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _s(n: int, unit: str) -> str:
    return f"{n:,} {unit}{'' if n == 1 else 's'}"


def _parts(a: dt.date, b: dt.date) -> tuple[int, int, int]:
    """Whole years, months and days from a to b."""
    months = (b.year - a.year) * 12 + b.month - a.month
    if _add(a, months, "m") > b:
        months -= 1
    return months // 12, months % 12, (b - _add(a, months, "m")).days


def _length(a: dt.date, b: dt.date, unit: str) -> tuple[str, str]:
    """How long it is from a to b in the unit that was asked for, and the same in other words."""
    n = (b - a).days
    if unit.startswith(("work", "bus", "weekd")):
        return _s(sum((a + dt.timedelta(i)).weekday() < 5 for i in range(1, n + 1)), "working day"), "Monday to Friday, public holidays not taken out"
    if unit[0] == "h":
        return _s(n * 24, "hour"), _s(n, "day")
    y, m, d = _parts(a, b)
    exact = " and ".join(", ".join(x for x in (_s(v, u) if v else "" for v, u in ((y, "year"), (m, "month"), (d, "day"))) if x).rsplit(", ", 1))
    if unit[0] == "w":
        return " and ".join(x for x in (_s(n // 7, "week"), _s(n % 7, "day") if n % 7 else "") if x), _s(n, "day")
    if unit[0] in "my" and exact:
        return exact, _s(n, "day")
    return _s(n, "day"), exact if n > 59 else ""


def _unit(m: re.Match) -> str:
    g = m.groupdict()
    return (g.get("unit") or g.get("unit2") or g.get("unit3") or "days").lower()


_SHORT = {"ist": "Asia/Kolkata", "est": "America/New_York", "edt": "America/New_York", "et": "America/New_York", "pst": "America/Los_Angeles", "pdt": "America/Los_Angeles", "pt": "America/Los_Angeles", "cst": "America/Chicago", "cdt": "America/Chicago", "mst": "America/Denver",
          "cet": "Europe/Berlin", "cest": "Europe/Berlin", "bst": "Europe/London", "jst": "Asia/Tokyo", "sgt": "Asia/Singapore", "aest": "Australia/Sydney", "aedt": "Australia/Sydney"}
_T = r"(?:(?P<h>\d{1,2})(?:[:.](?P<m>\d\d))?\s*(?:(?P<half>[ap])\.?m\b\.?|(?:hrs|hours|o['’]?clock)\b)?|(?P<w>noon|midnight))"
_AT = r"(?:(?:in|at|as per)\s+)?(?:the\s+)?"
_ITS = r"(?:(?:if|when|suppose|say)\s+)(?:it\s+is|it['’]?s|its|the time is|it will be)\s+(?:at\s+)?"
_ASKS = r"(?:what|which)\s+(?:time|will be the time|is the time)\s*(?:(?:is|it|will|would|be|the time)\s+)*"
_PLACE = r"[a-z][a-z .'’-]{1,29}?"
_ZONES = [re.compile(r"^\W*(?:(?:and|so|then|ok|hey)[\s,]+)*" + _ITS + _T + rf"\s+{_AT}(?P<a>{_PLACE})(?:\s+time)?\s*,?\s+(?:then\s+)?{_ASKS}{_AT}(?P<b>{_PLACE})(?:\s+(?:then|now|time))?" + _END, re.I),
          re.compile(_LEAD + rf"(?:(?:what|which)\s+)?(?:time\s+)(?:(?:is|it|will|would|be)\s+)*{_AT}(?P<b>{_PLACE})(?:\s+time)?\s*,?\s+" + _ITS + _T + rf"\s+{_AT}(?P<a>{_PLACE})(?:\s+time)?" + _END, re.I),
          re.compile(_LEAD + r"(?:convert\s+|(?:time\s+)?(?:is\s+)?(?:it\s+)?(?:at\s+)?)" + _T + rf"\s+{_AT}(?P<a>{_PLACE})(?:\s+time)?\s+(?:to|in|into|is what(?: time)? in|for|at|=)\s+{_AT}(?P<b>{_PLACE})(?:\s+time)?" + _END, re.I),
          re.compile(_LEAD + r"(?:convert\s+|time\s+(?:is\s+)?(?:it\s+)?)" + _T + rf"\s+{_AT}(?P<a>{_PLACE})(?:\s+time)?\s+(?P<b>here)" + _END, re.I)]


def _zone(place: str, last: dict | None) -> str | None:
    """"" is here. None: not a place that is known."""
    p = " ".join(re.sub(r"\s+time$", "", place.strip().lower()).split())
    if p in ("here", "my", "my place", "our", "local", "my city", "my zone"):
        return ""
    if p in ("there", "that place"):
        return last.get("zone") or None if last and last["do"] == "clock" else last["b_zone"] or last["a_zone"] if last and last["do"] == "shift" else None
    return _SHORT.get(p) or _zones().get(p)


def shift(t: str, last: dict | None = None) -> dict | None:
    """"If it is 9 pm there, what time is it here", "3 pm IST to EST"."""
    for rx in _ZONES:
        if not (m := rx.match(t)):
            continue
        a, b = _zone(m["a"], last), _zone(m["b"], last)
        h = {"noon": 12, "midnight": 0}[m["w"].lower()] if m["w"] else int(m["h"])
        if a is None or b is None or a == b or h > 23 or int(m["m"] or 0) > 59 or m["half"] and not 1 <= h <= 12:
            continue
        if m["half"]:
            h = h % 12 + 12 * (m["half"].lower() == "p")
        said = lambda p, z: "here" if not z else p.strip().lower() if p.strip().lower() not in ("there", "that place") else last["from"] if last["do"] == "shift" and not last["b_zone"] else last["name"]
        return {"do": "shift", "h": h, "m": int(m["m"] or 0), "a_zone": a, "b_zone": b, "from": said(m["a"], a), "name": said(m["b"], b)}
    return None


def _in(place: str) -> str:
    return "here" if place == "here" else place.upper() if place in _SHORT else f"in {place.upper() if len(place) <= 3 else place.title()}"


def read(text: str, last: dict | None = None, today: dt.date | None = None, home: str = "in", first: bool = True, said: str = "") -> dict | None:
    """What is to be worked out, or None if this is anything else. last: the question before, for "and in weeks?". said: the message before, for "how many days left" after "my exam is on 5 March". first: nothing was said before, so "what is the date" can only mean today."""
    t, today = " ".join(text.split()), today or dt.date.today()
    if len(t) > 120:
        return None
    if q := shift(t, last):
        return q
    if m := (far := _LANG.match(t)) or _TO_GO.match(t):
        at = (m["b"] or m["b2"]) if far else ""
        days_ = [at] if at else list(dict.fromkeys(x.lower() for x in _SAID.findall(said[:400])))
        got = date_of(days_[0], today, 1, home) if len(days_) == 1 else None
        if not at and got and got[0] < today and re.search(r"\d{4}", days_[0]):
            got = date_of(re.sub(r"\W*\d{4}$", "", days_[0]), today, 1, home)  # "born on 5 march 1990": the next birthday
        return {"do": "until", "b": got[0].isoformat(), "name": got[2], "unit": "days" if far else _unit(m), **({"lang": "hi" if m["hi"] else "te"} if far else {})} if got and got[0] >= today else None
    if m := _BETWEEN.match(t):
        if two := _two(m["a"], m["b"], today, home):
            return {"do": "between", "a": two[0].isoformat(), "b": two[1].isoformat(), "unit": _unit(m)}
    if (m := _THAT.match(t)) and (got := date_of(m["a"], today, 1, home)):
        return {"do": "that", "a": got[0].isoformat(), "name": re.sub(r"^the\s+", "", m["a"].lower())}
    if m := _LEFT.match(t):
        return {"do": "until", "b": (dt.date(today.year, 12, 31) if m["b"].lower() == "year" else today.replace(day=calendar.monthrange(today.year, today.month)[1])).isoformat(), "name": f"the end of the {m['b'].lower()}", "unit": m["unit"].lower()}
    if (m := _TILL.match(t)) and not ((h := int(m["h"] or m["h2"] or 0)) > (12 if m["half"] else 23) or m["h"] == "0" or (mi := int(m["m"] or m["m2"] or 0)) > 59):
        h = h % 12 + (12 if m["half"].lower() == "p" else 0) if m["half"] else {"noon": 12, "midnight": 0}[m["w"].lower()] if m["w"] else h
        return {"do": "till", "h": h, "m": mi}
    if (m := _WHEN.match(t)) and (got := date_of(m["a"], today, -1 if re.search(r"\bwas\b", t, re.I) else 1, home)) and got[2]:
        return {"do": "when", "a": got[0].isoformat(), "name": got[2]}
    if (m := _UNTIL.match(t)) and (got := date_of(m["b"], today, 1, home)) and got[0] >= today:
        return {"do": "until", "b": got[0].isoformat(), "name": got[2], "unit": _unit(m)}
    if m := _WHICH.match(t) or _IS_WHICH.match(t):
        if got := date_of(m["a"], today, -1 if (m["how"] or "").lower() in ("was", "did") else 1, home):
            return {"do": "day", "a": got[0].isoformat(), "name": got[2]}
    if (m := _SINCE.match(t)) and (got := date_of(re.sub(r"\s+ago$", "", m["a"]), today, -1, home)) and got[0] <= today:
        return {"do": "since", "a": got[0].isoformat(), "name": got[2], "unit": _unit(m)}
    asks_date, now_ = re.search(r"\b(?:date|day|what|which|when)\b", t, re.I), re.search(r"\b(?:today|now|is it|current|right now)\b", t, re.I)
    if (m := _AWAY.match(t)) and (m["a"] or asks_date):
        n, way = _COUNT.get(m["n"].lower()) or int(m["n"]), (m["way"] or "").lower()
        got = date_of(re.sub(r"^(?:now|here)$", "today", m["a"], flags=re.I), today, 0, home) if m["a"] else (today, True, "")
        if got and n * (366 if m["unit"][0] in "yY" else 31) < 200000:
            return {"do": "away", "a": got[0].isoformat(), "n": -n if way == "before" or m["ago"] else n, "unit": m["unit"].lower()}
    if (m := _AFTER.match(t)) and int(m["n"]) < 6000:
        return {"do": "away", "a": today.isoformat(), "n": int(m["n"]), "unit": m["unit"].lower()}
    if (m := _AGE.match(t)) and (got := date_of(m["a"], today, -1, home)) and got[1] and got[0] <= today:
        return {"do": "age", "a": got[0].isoformat()}
    if m := _CLOCK.match(t):
        place = re.sub(r"^the\s+", "", (m["a"] or "").strip().lower())
        if place in _zones() or not place and (now_ or first and len(t.split()) > 1):
            return {"do": "clock", "zone": _zones().get(place, ""), "name": place}
    if _NOW.match(t) and (now_ or first and len(t.split()) > 1):
        return {"do": "today", **({"time": True} if re.search(r"\btime\b", t, re.I) else {})}
    if last and (m := _MORE.match(t)):
        if m["unit"] and last["do"] in ("between", "until", "since"):
            return {**last, "unit": m["unit"].lower()}
        if m["b"] and last["do"] == "until" and (got := date_of(m["b"], today, 1, home)) and got[0] >= today:
            return {**last, "b": got[0].isoformat(), "name": got[2]}
        if m["b"] and last["do"] == "day" and (got := date_of(m["b"], today, 1, home)):
            return {**last, "a": got[0].isoformat(), "name": got[2]}
        if last["do"] == "clock" and (place := re.sub(r"^(?:in|at)\s+", "", m["b"] or "", flags=re.I).lower()) in _zones():
            return {**last, "zone": _zones()[place], "name": place}
        if last["do"] == "shift" and (place := re.sub(r"^(?:in|at|to)\s+", "", m["b"] or "", flags=re.I).lower()) and (z := _zone(place, last)) is not None and z != last["a_zone"]:
            return {**last, "b_zone": z, "name": "here" if not z else place}
    return None


def answer(q: dict, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now().astimezone()
    today, a, b = now.date(), *(dt.date.fromisoformat(q[k]) if q.get(k) else None for k in "ab")
    name = " ".join(w[0].upper() + w[1:] for w in q["name"].split()) if q.get("name") else ""
    named = lambda d: f"{q['name'] if q['name'].startswith('the end') else name} ({long(d)})" if name else long(d)
    match q["do"]:
        case "between":
            n, other = _length(a - dt.timedelta(1) if q["unit"].startswith(("work", "bus", "weekd")) else a, b, q["unit"])  # the first day is worked, too
            return f"**{n}** from {short(a)} to {short(b)}" + (f" ({other})" if other else "") + "." + (f" If both days count, it is {(b - a).days + 1:,}." if q["unit"][0] == "d" else "")
        case "until":
            if q.get("lang") and b != today:
                n = (b - today).days
                return f"**{n} din** baaki hain: {named(b)}." if q["lang"] == "hi" else f"Inka **{n} rojulu** undi: {named(b)}." if n == 1 else f"Inka **{n} rojulu** unnayi: {named(b)}."
            if a == b or b == today:
                return f"That is **today**: {long(b)}."
            n, other = _length(today, b, q["unit"])
            if q["unit"][0] == "h":  # counted from this minute, not from last midnight
                n, other = _s(max(1, round((dt.datetime.combine(b, dt.time(), now.tzinfo) - now).total_seconds() / 3600)), "hour"), ""
            return f"**{n}** until {named(b)}." + (f" That is {other}." if other else "")
        case "since":
            if a == today:
                return f"That is **today**: {long(a)}."
            n, other = _length(a, today, q["unit"])
            return f"**{n}** since {named(a)}." + (f" That is {other}." if other else "")
        case "day":
            verb = "was" if a < today else "is"
            return f"{f'{name}, {short(a)},' if name else short(a)} {verb} a **{DAYS[a.weekday()]}**."
        case "away":
            d, n = _add(a, q["n"], q["unit"]), abs(q["n"])
            when = ("ago" if q["n"] < 0 else "from today") if a == today else f"{'before' if q['n'] < 0 else 'after'} {short(a)}"
            return f"{_s(n, q['unit'].rstrip('s'))} {when} {'was' if d < today else 'is'} **{long(d)}**."
        case "age":
            y, m, d = _parts(a, today)
            return f"**{_s(y, 'year')}** old" + (f", born on {long(a)}." if (m, d) == (0, 0) else f" ({_s(y, 'year')}, {_s(m, 'month')} and {_s(d, 'day')} since {short(a)}).")
        case "shift":
            tz = lambda z: ZoneInfo(z) if z else now.tzinfo
            at = now.astimezone(tz(q["a_zone"])).replace(hour=q["h"], minute=q["m"], second=0, microsecond=0)
            to = at.astimezone(tz(q["b_zone"]))
            off = (to.date() - at.date()).days
            return f"It is **{to:%H:%M}** {_in(q['name'])}" + (f", {'the next day' if off > 0 else 'the day before'}," if off else "") + f" when it is {at:%H:%M} {_in(q['from'])}."
        case "clock":
            if not q["zone"]:
                return f"It is **{now:%H:%M}** on {long(today)}."
            there = now.astimezone(ZoneInfo(q["zone"]))
            gap = int((there.utcoffset() - now.utcoffset()).total_seconds() // 60)
            far = " and ".join(x for x in (_s(abs(gap) // 60, "hour") if abs(gap) >= 60 else "", _s(abs(gap) % 60, "minute") if gap % 60 else "") if x)
            place = q["name"].upper() if len(q["name"]) <= 3 else q["name"].title()
            return f"It is **{there:%H:%M}** in {place} on {long(there.date())}" + (f", {far} {'ahead of' if gap > 0 else 'behind'} you." if gap else ", the same as here.")
        case "that":
            return f"{name if q['name'] in ('tomorrow', 'yesterday') else 'The ' + q['name'] if q['name'].startswith('day ') else 'That'} {'was' if a < today else 'is'} **{long(a)}**."
        case "when":
            return f"{name} {'was' if a < today else 'is'} on **{long(a)}**." + (f" That is in {_s((a - today).days, 'day')}." if a > today else " That is today." if a == today else "")
        case "till":
            at = now.replace(hour=q["h"], minute=q["m"], second=0, microsecond=0)
            at += dt.timedelta(1 if at <= now else 0)
            left = max(1, round((at - now).total_seconds() / 60))
            return f"**{' and '.join(x for x in (_s(left // 60, 'hour') if left >= 60 else '', _s(left % 60, 'minute') if left % 60 else '') if x)}** until {at:%H:%M}{' tomorrow' if at.date() != today else ''}."
    return f"Today is **{long(today)}**" + (f", and it is **{now:%H:%M}**." if q.get("time") else ".")


_DATE = rf"(?:(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<m>{_MON})|(?P<m2>{_MON})\s+(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?),?\s+(?P<y>\d{{4}})"
_NAMED = [re.compile(rf"\b(?P<w>{'|'.join(DAYS)})(?=(?:\*\*|__)?,?\s+(?:the\s+|on\s+)?(?:\*\*|__)?{_DATE}\b)", re.I),
          re.compile(rf"\b{_DATE}(?:\*\*|__)?(?:\s*[,(]\s*|\s+(?:is|was|falls on|fell on|will be)\s+)(?:an?\s+)?(?:\*\*|__)?(?P<w>{'|'.join(DAYS)})\b", re.I)]


_BORN = re.compile(rf"\bborn\b[^.\n]{{0,40}}?\b{_DATE}\b", re.I)
_OLD = re.compile(r"\b(?P<n>\d{1,3})(?=(?:\*\*|__)?[ -]years?[ -](?:old|of age)\b)|\b(?:aged?|turn(?:ed|s))\s+(?:\*\*|__)?(?P<n2>\d{1,3})\b", re.I)


def right_age(text: str, today: dt.date | None = None) -> str:
    """"Born on 21 December 1977, so he is 48 years old", two days after his birthday. A year too many or too few is put right, and up to five if both stand side by side, as in "66 years old (born 20 June 1958)": anything else may mean something else."""
    born, old = {m[0][m.start("d") - m.start() if m["d"] else m.start("m2") - m.start():]: m for m in _BORN.finditer(text)}, list(_OLD.finditer(text))
    if len(born) != 1 or len(old) != 1 or re.search(r"\b(?:died|dead|death|late|passed away|was \d+|at the age|when|until|will)\b", text, re.I):
        return text
    m, o = next(iter(born.values())), old[0]
    try:
        years = _parts(dt.date(int(m["y"]), [x[:3].lower() for x in MONTHS].index((m["m"] or m["m2"])[:3].lower()) + 1, int(m["d"] or m["d2"])), today or dt.date.today())[0]
    except ValueError:
        return text
    k = "n" if o["n"] else "n2"
    between = text[min(o.end(), m.end()):max(o.start(), m.start())]
    near = len(between) <= 25 and not re.search(r"[.\n]", between)
    return text[:o.start(k)] + str(years) + text[o.end(k):] if 1 <= abs(years - int(o[k])) <= (5 if near else 1) else text


_M3 = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_IN_PLAN = re.compile(rf"\b(?P<w>Mon(?:day)?|Tue(?:s(?:day)?)?|Wed(?:nesday)?|Thu(?:rs(?:day)?)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?)\b\.?(?:\*\*)?[,\s(]+(?:\*\*)?(?:(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<m>{_M3})|(?P<m2>{_M3})\s+(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?)\b(?!,?\s+(?:1\d|20)\d\d)", re.I)


def right_weekdays(text: str, today: dt.date | None = None, plans: bool = True) -> str:
    """A model that writes "Saturday, 14 March 2027" guessed the day of the week. The calendar knows it."""
    def fix(m: re.Match) -> str:
        try:
            day = DAYS[dt.date(int(m["y"]), [x[:3].lower() for x in MONTHS].index((m["m"] or m["m2"])[:3].lower()) + 1, int(m["d"] or m["d2"])).weekday()]
        except ValueError:
            return m[0]
        at = m.start("w") - m.start()
        return m[0] if day.lower() == m["w"].lower() else m[0][:at] + day + m[0][at + len(m["w"]):]
    for rx in _NAMED:
        text = rx.sub(fix, text)

    def short(m: re.Match) -> str:  # "Fri 2 Jan" in a plan, without a year: the next one, or the one just gone
        now, month = today or dt.date.today(), [x[:3].lower() for x in MONTHS].index((m["m"] or m["m2"])[:3].lower()) + 1
        for y in (now.year, now.year + 1, now.year - 1):
            try:
                d = dt.date(y, month, int(m["d"] or m["d2"]))
            except ValueError:
                return m[0]
            if -45 <= (d - now).days <= 300:
                day = DAYS[d.weekday()]
                w = m["w"]
                new = day if len(w) > 5 else day[:3]
                return m[0] if new[:3].lower() == w[:3].lower() else (new.upper() if w.isupper() else new.lower() if w.islower() else new) + m[0][len(w):]
        return m[0]
    if not plans or re.search(r"\b(?:in|of|on|year)\s+(?:1\d|20)\d\d\b|\bB\.?C\b", text, re.I) or len(re.findall(_IN_PLAN, text)) < 2:  # a story from another year has its own weekdays
        return text
    return _IN_PLAN.sub(short, text)


_ENDS = r"(?:expir(?:es?|ing|y)|ends?|ending|clos(?:es?|ing)|due|last (?:day|date)|deadline|runs? out)"
_SOON = re.compile(rf"\b{_ENDS}\b[^.;,\n\d]{{0,20}}?(?P<w>\b(?:today|tomorrow|(?:in|within)\s+(?:\d{{1,3}}|{'|'.join(_COUNT)})\s+days?)\b)", re.I)
_FILL = {"today", "tomorrow", "because", "important", "note", "immediately", "before", "until", "days", "this", "that", "your", "must", "should", "will", "with", "from", "have", "since", "make", "sure", "soon", "quickly", "expires", "expire", "ends", "closes", "deadline", "date", "last", "only", "free",
         *(d.lower() for d in DAYS), *(m.lower() for m in MONTHS)}


def right_soon(text: str, today: dt.date | None = None) -> str:
    """"Claim the voucher by 31 December 2026", and further down "it expires tomorrow", on the 25th. If the text gives exactly one date for the same thing, the days until then are counted here."""
    from .agent.dates import mentioned
    now = today or dt.date.today()
    if not _SOON.search(text):
        return text
    words = lambda s: {w for w in re.findall(r"[a-z]{4,}", s.lower())} - _FILL
    clauses = [(words(c), {dt.date.fromisoformat(x) for m in _SAID.finditer(re.sub(rf"\btoday\b[^;\n]{{0,25}}?(?:{_SAID.pattern})", " ", c, flags=re.I)) for x in mentioned(m[0], now)}) for c in re.split(r"[;\n]|(?<=[a-z\d)*]{2})[.!?]\s", text)]

    def fix(m: re.Match) -> str:
        start = max(text.rfind(x, 0, m.start()) for x in ("\n", ". ", "! ", "? ")) + 1
        end = min((i for x in ("\n", ".", ";") if (i := text.find(x, m.end())) >= 0), default=len(text))
        about = words(text[start:end])
        dates = {d for w, ds in clauses if w & about for d in ds}
        if len(dates) != 1 or (n := (next(iter(dates)) - now).days) < 0:
            return m[0]
        w, at = m["w"].lower(), m.start("w") - m.start()
        k = w.split()[1] if " " in w else ""
        said = 0 if w == "today" else 1 if w == "tomorrow" else int(k) if k.isdigit() else _COUNT[k]
        return m[0] if said == n else m[0][:at] + ("today" if n == 0 else "tomorrow" if n == 1 else f"in {n} days")
    return _SOON.sub(fix, text)
