"""Questions about flights and hotels, and the travel sites' own search for it with everything filled in. The travel sites want proof of a person, and a model clicked about in their forms for two and a half minutes to find that out."""
import datetime as dt
import re
from urllib.parse import quote

from . import once, rail

_ASK = re.compile(r"\b(?:flights?|air ?fares?|plane tickets?)\b", re.I)
_NOT = re.compile(r"\b(?:book|status|delay\w*|cancel\w*|refund\w*|baggage|luggage|check[- ]?in|pnr|web|how long|duration|simulator|mode|return|round|both ways|landed|late|track|number|jobs?|academy|crew|every|remind|tell me when|let me know|hotels?|trains?|bus(?:es)?)\b", re.I)
_MORE = re.compile(r"\b(?:cheap(?:est)?|lowest|best|fares?|prices?|costs?|tickets?|one[- ]?way|direct|non-?stop|available|availability|air|plane|for (?:one|1)(?: person| adult)?)\b", re.I)


def read(text: str, today: dt.date | None = None) -> dict | None:
    """{a, b, day}: from where, to where, and the date or ""."""
    t = " ".join(text.split())
    if len(t) > 120 or not _ASK.search(t) or _NOT.search(t):
        return None
    t = " ".join(_MORE.sub(" ", _ASK.sub("trains", t)).split())
    q = rail.read(re.sub(r"\b(?:of|the)\s+(?=trains\b)", "", t), today)
    return {k: q[k] for k in ("a", "b", "day")} if q else None


def address(q: dict, cur: str = "INR") -> str:
    return f"https://www.google.com/travel/flights?hl=en&curr={cur}&q=" + quote(f"Flights to {q['b'].title()} from {q['a'].title()}{f' on {q['day']}' if q['day'] else ''} oneway")


def called(q: dict) -> str:
    d = dt.date.fromisoformat(q["day"]) if q["day"] else None
    return f"{q['a'].title()} to {q['b'].title()}" + (f", {d:%A} {d.day} {d:%B}" if d else "")


_STAY = re.compile(r"\b(?P<k>hotels?|resorts?|hostels?|home ?stays?|villas?|guest ?houses?|rooms?)\b(?P<mid>[^.?!]{0,40}?)\b(?:in|at|near)\s+(?P<p>[a-z][a-z .'-]{2,40}?)(?=\s+(?:under|below|within|less than|upto|up to|for|from|on|this|next|tomorrow|today|tonight|with|between)\b|\s*[,.?!]|\s*$)", re.I)
_MAX = re.compile(r"\b(?:under|below|within|less than|upto|up to|max(?:imum)?)\s*(?:rs\.?|inr|₹|\$|€)?\s*(?P<n>\d[\d,]*)\s*(?P<k>k\b)?", re.I)
_NIGHTS = re.compile(r"\b(?P<n>\d{1,2}|one|two|three|four|five|six|seven)\s+(?:nights?|days?)\b", re.I)
_STAY_NOT = re.compile(r"\b(?:book|reserve|cancel\w*|refund\w*|near me|jobs?|management|manager|food|restaurants?|biryani|review\w*|phone|address|number|every|remind|tell me when|rent|flat|flights?|trains?|temperature|escape|for sale|which is|better|vs)\b", re.I)


def stay(text: str, now: float | None = None) -> dict | None:
    """{place, max, nights, day} for "hotels in goa under 3000 for 2 nights". Without a price, nights or a day it is a question for a list of the best ones."""
    t = " ".join(text.split())
    m = _STAY.search(t)
    if len(t) > 140 or not m or _STAY_NOT.search(t):
        return None
    top, nights, d = _MAX.search(t), _NIGHTS.search(t), once._DATE.search(t) or once._DAY.search(t)
    if not (top or nights or d):
        return None
    got = once.moment(f"{re.sub('tonight', 'today', d[0], flags=re.I)} at 11:59 pm", now or dt.datetime.now().timestamp()) if d else None
    many = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
    n = 0 if not nights else many.get(nights["n"].lower()) or int(nights["n"])
    return {"place": m["p"].strip(), "max": int(top["n"].replace(",", "")) * (1000 if top["k"] else 1) if top else 0, "nights": n, "day": dt.date.fromtimestamp(got[0]).isoformat() if got else ""}


def rooms(q: dict, cur: str = "INR") -> str:
    a = dt.date.fromisoformat(q["day"]) if q["day"] else None
    when = f"&checkin={a}&checkout={a + dt.timedelta(days=q['nights'] or 1)}" if a else ""
    return f"https://www.booking.com/searchresults.html?ss={quote(q['place'].title())}{when}&group_adults=2&no_rooms=1&selected_currency={cur}" + (f"&nflt={quote(f'price={cur}-min-{q['max']}-1')}" if q["max"] else "")


def called_stay(q: dict) -> str:
    a = dt.date.fromisoformat(q["day"]) if q["day"] else None
    n = q["nights"]
    return f"{q['place'].title()}" + (f", up to {q['max']:,} a night" if q["max"] else "") + (f", from {a:%A} {a.day} {a:%B}" if a else "") + (f", {n} night{'s' if n > 1 else ''}" if n else "")
