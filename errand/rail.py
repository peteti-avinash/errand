"""Trains between two Indian cities, from the railway's own enquiry page. Search engines are often shut, and the ticket websites refuse every program: a question about trains ended after two minutes without an answer.

read() understands the question, trains() reads the page's list, say() writes the answer. The browser does the rest."""
import datetime as dt
import re

from . import once

URL = "https://enquiry.indianrail.gov.in/mntes/"
# The page also lists the trains of the other stations of a city, so one code for each is enough
_CODE = {c: k for k, cs in {"HYB": "hyderabad|hyd", "SC": "secunderabad|sec bad", "TPTY": "tirupati|tirupathi|tirumala", "BZA": "vijayawada|bezawada|vja", "VSKP": "visakhapatnam|vizag|visakha|vishakapatnam", "SBC": "bangalore|bengaluru|blr", "MAS": "chennai|madras", "CSMT": "mumbai|bombay", "NDLS": "delhi|new delhi", "HWH": "kolkata|calcutta|howrah",
      "PUNE": "pune", "GNT": "guntur", "WL": "warangal", "KZJ": "kazipet", "NLR": "nellore", "RJY": "rajahmundry|rajamahendravaram", "CCT": "kakinada", "KRNL": "kurnool", "ATP": "anantapur|ananthapur", "HX": "kadapa|cuddapah", "KMT": "khammam", "NZB": "nizamabad", "KRMR": "karimnagar", "OGL": "ongole", "EE": "eluru", "MAO": "goa|madgaon|margao", "ADI": "ahmedabad",
      "JP": "jaipur", "LKO": "lucknow", "BSB": "varanasi|banaras|kashi", "PNBE": "patna", "BPL": "bhopal", "NGP": "nagpur", "ERS": "kochi|cochin|ernakulam", "TVC": "trivandrum|thiruvananthapuram", "CBE": "coimbatore", "MDU": "madurai", "MYS": "mysore|mysuru", "ASR": "amritsar", "BBS": "bhubaneswar", "ST": "surat", "INDB": "indore", "SNSI": "shirdi", "AGC": "agra", "RU": "renigunta"}.items() for c in cs.split("|")}
_NOT = re.compile(r"\b(?:book\w*|tickets?|fares?|prices?|cost|cheap\w*|seats?|avail\w*|waiting|waitlist|rac|tatkal|pnr|running|status|late|delay\w*|platform|metro|local|bullet|toy|distance|how far|irctc|bus|buses|flights?|(?<!chair )car|drive|compare|vs|or|model|missed|miss|catch|caught|write|draft|e-?mail|letter|message|tell|translat\w*|convert|english|hindi|telugu|song|movie|film|note|add|accident|history|remind\w*|every|why|how do|sites?|websites?|apps?)\b|\w\.(?:com|in|test|org)\b|\btrain (?:my|the|a|an|for)\b", re.I)
_STOP = r"(?:fastest|quickest|shortest|earliest|first|last|sleeper|class|tomorrow|today|tonight|day after|on|at|after|before|by|in|this|next|coming|morning|afternoon|evening|night|late|early|early|trains?|please|for|with|and|which|that|\d|monday|tuesday|wednesday|thursday|friday|saturday|sunday|from|to|between|express|ki|ke|ka|ko|ku|tak|varaku|velle|vellataniki|velladaniki|jaane|unna|unnayi|hai|hain|repu|kal|aaj|ivala|eeroju|ratri|raat|udayam|subah|sayantram|shaam)"
_CITY = rf"(?!{_STOP}\b)[a-z]{{3,}}(?:\s+(?!{_STOP}\b)[a-z]{{2,}}){{0,2}}"
_WAYS = [re.compile(rf"\b(?P<a>{_CITY})\s+(?:nundi|nunchi|nunci|se)\s+(?P<b>{_CITY})", re.I), re.compile(rf"\bbetween\s+(?P<a>{_CITY})\s+(?:and|to|&)\s+(?P<b>{_CITY})", re.I), re.compile(rf"\bfrom\s+(?P<a>{_CITY})\s+to\s+(?P<b>{_CITY})", re.I), re.compile(rf"\bto\s+(?P<b>{_CITY})\s+from\s+(?P<a>{_CITY})", re.I), re.compile(rf"^\W*(?:(?:any|the|all|list|show|find|tell|me|what|are|is|next|first|last|fastest|quickest|night|overnight)\s+)*(?P<a>{_CITY})\s+to\s+(?P<b>{_CITY})", re.I)]
_PARTS = {"morning": (240, 719), "afternoon": (720, 1019), "evening": (960, 1259), "night": (1080, 1439)}
_CLOCK = re.compile(r"\b(after|before|by|around)\s+(\d{1,2})(?:[:.](\d\d))?\s*(am|pm)?\b", re.I)


def read(text: str, today: dt.date | None = None) -> dict | None:
    """{a, b, day, lo, hi, best}: the two cities, the date or "", the minutes of the day between which it leaves."""
    today, t = today or dt.date.today(), " ".join(text.split())
    if re.search(r"\b(?:nundi|nunchi|nunci|se)\b", t, re.I):  # "hyderabad nundi tirupati ki repu ratri trains"
        for rx, en in ((r"repu|kal", "tomorrow"), (r"ivala|eeroju|aaj", "today"), (r"ratri|raat", "night"), (r"udayam|subah", "morning"), (r"sayantram|shaam", "evening")):
            t = re.sub(rf"\b(?:{rx})\b", en, t, flags=re.I)
    if len(t) > 140 or not re.search(r"\btrains?\b", t, re.I) or _NOT.search(re.sub(r"\btrains? for\b", "", t, flags=re.I)):
        return None
    m = next((m for rx in _WAYS if (m := rx.search(re.sub(r"^\W*trains?\s+(?=from|between|to)", "", t, flags=re.I) if rx is _WAYS[-1] else t))), None)
    if not m or m["a"].lower() == m["b"].lower():
        return None
    lo, hi, day = 0, 1439, ""
    part = next((p for p in _PARTS if re.search(rf"\b{p}\b", t, re.I)), "night" if re.search(r"\btonight\b", t, re.I) else "")
    if part:
        lo, hi = _PARTS[part]
    if c := _CLOCK.search(t):
        h = int(c[2]) % 12 + 12 * ((c[4] or "").lower() == "pm" or not c[4] and (int(c[2]) == 12 or int(c[2]) < 12 and (part in ("evening", "night", "afternoon") or int(c[2]) < 5))) if int(c[2]) <= 12 else int(c[2])
        at = min(h, 23) * 60 + int(c[3] or 0)
        lo, hi = (at, 1439) if c[1].lower() == "after" else (max(at - 90, 0), min(at + 90, 1439)) if c[1].lower() == "around" else (0, at)
    d = once._DATE.search(t) or once._DAY.search(t)
    noon = dt.datetime.combine(today, dt.time(0, 1)).timestamp()
    if d and (got := once.moment(f"{re.sub('tonight', 'today', d[0], flags=re.I)} at 12 pm", noon)):
        day = dt.date.fromtimestamp(got[0]).isoformat()
    best = "fast" if re.search(r"\b(?:fastest|quickest|shortest)\b", t, re.I) else "first" if re.search(r"\b(?:first|earliest)\b", t, re.I) else "last" if re.search(r"\blast\b", t, re.I) else ""
    best = best or ("next" if not day and (lo, hi) == (0, 1439) and re.search(r"\bnext\s+(?:direct\s+|available\s+|possible\s+)?train\b", t, re.I) else "")
    return {"a": m["a"], "b": m["b"], "day": day, "lo": lo, "hi": hi, "best": best, "cls": next((c for c, rx in _CLASS.items() if re.search(rx, t, re.I)), "")}


_CLASS = {"1A": r"\b(?:1a|1st ac|first ac|first class)\b", "2A": r"\b(?:2a|2nd ac|second ac|2 ?tier)\b", "3A": r"\b(?:3a|3rd ac|third ac|3 ?tier)\b", "SL": r"\b(?:sl|sleeper)\b", "CC": r"\b(?:cc|chair ?car)\b", "GEN": r"\b(?:gen|general|unreserved)\b", "AC": r"\bac\b"}
_BEST = r"\b(?:fastest|quickest|shortest|first|earliest|last)\b"
_FILLER = re.compile(r"\b(?:and|also|ok|okay|then|what|how|about|which|one|ones|is|are|has|have|having|with|there|any|the|an|a|in|on|at|for|of|only|show|me|give|trains?|it|them|those|these|leaves?|leaving|instead|please|class|coach|runs?|day|same|but)\b|[^\w]+", re.I)
_BACK = re.compile(r"\b(?:return|returning|way back|come back|coming back|back|other way|opposite direction|reverse)\b", re.I)


def _parts(t: str) -> dict:
    """The words of a question that say the day, the time, which one, and the class."""
    t = re.sub(r"\btonight\b", "today night", t, flags=re.I)
    find = lambda rx: (m := re.search(rx, t, re.I)) and m[0] or ""
    day, clock = once._DATE.search(t) or once._DAY.search(t), _CLOCK.search(t)
    time = [find(r"\b(?:morning|afternoon|evening|night)\b"), clock[0] if clock else ""]
    return {"day": day[0] if day else "", "time": " ".join(x for x in time if x), "best": find(_BEST), "cls": next((m[0] for rx in _CLASS.values() if (m := re.search(rx, t, re.I))), "")}


def again(text: str, asked: list[str], today: dt.date | None = None) -> str:
    """"And on Sunday morning?", "which one has 2A", "and the way back?" after a question about trains: the whole question. Nothing if it is something else."""
    t, whole = " ".join(text.split()), ""
    if len(t) > 60 or read(t, today):
        return ""
    for old in asked:
        whole = old if read(old, today) else (_joined(old, whole, today) if whole else "")
    return _joined(t, whole, today) if whole else ""


def _joined(t: str, whole: str, today) -> str:
    q, new, old = read(whole, today), _parts(t), _parts(whole)
    a, b, rest = q["a"], q["b"], re.sub(r"\btonight\b", "today night", t, flags=re.I)
    if m := re.search(rf"\b(?P<way>from|to)\s+(?P<city>{_CITY})\W*$", rest, re.I):
        a, b = (m["city"], b) if m["way"].lower() == "from" else (a, m["city"])
        rest = rest[:m.start()]
    elif _BACK.search(rest):
        a, b, rest = b, a, _BACK.sub(" ", rest)
        old.update(time="", cls="")  # the way back has its own
    elif not any(new.values()):
        return ""
    for x in (new["day"], _CLOCK.search(rest) and _CLOCK.search(rest)[0], *new["time"].split()[:1], new["best"], new["cls"]):
        rest = rest.replace(x, " ", 1) if x else rest
    if _FILLER.sub("", rest):
        return ""
    joined = " ".join(x for x in (new["best"], "train from", a, "to", b, *((new[k] or old[k]) for k in ("day", "time")), "with" if new["cls"] or old["cls"] else "", new["cls"] or old["cls"]) if x)  # "to vijayawada fastest" was looked for as a town, for a minute and a half
    return joined if read(joined, today) else ""


def station(city: str) -> str:
    """What to type for a city: its code, or the name as it is."""
    return _CODE.get(" ".join(city.lower().split()), city)


def known(q: dict) -> bool:
    return all(station(q[k]) != q[k] for k in "ab")


_ONE = re.compile(r"^\W*(?P<no>\d{5})\s+(?P<name>[^\n]{2,40})\n(?P<rest>.*?)(?=^\W*\d{5}\s+[^\n]|\Z)", re.M | re.S)


def trains(text: str) -> list[dict]:
    """The list on the page: [{no, name, days, kind, out, off, takes, classes, at, to}] with times in minutes."""
    rows = []
    for m in _ONE.finditer(text):
        r = m["rest"]
        run = re.search(r"\b(Daily|(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?:\s*,\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun))*)\s*\|\s*([A-Z][\w ]{2,30})", r)
        long = re.search(r"-+\s*(\d{1,2}):(\d\d)\s*Hrs", r)
        if not run or not long:
            continue
        times = lambda part: re.search(r"\b(\d\d):(\d\d)\b\s*([A-Za-z][A-Za-z .()]*?)\s*\n?\s*\b([A-Z]{2,5})\b(?=\s|$)", part)
        a, b = times(r[run.end():long.start()]), times(r[long.end():])
        if not a or not b:
            continue
        cls = re.search(r"\b((?:1A|2A|3A|3E|EC|CC|EA|SL|2S|GEN|PWD|FC)(?:\s*,\s*(?:1A|2A|3A|3E|EC|CC|EA|SL|2S|GEN|PWD|FC))*)\b", r[long.end():])
        rows.append({"no": m["no"], "name": " ".join(m["name"].split()), "days": set() if run[1] == "Daily" else set(re.findall(r"[A-Z][a-z]{2}", run[1])), "kind": run[2].strip(), "out": int(a[1]) * 60 + int(a[2]), "off": a[3].strip(),
                     "takes": int(long[1]) * 60 + int(long[2]), "classes": ", ".join(c for c in re.split(r"\s*,\s*", cls[1]) if c != "PWD") if cls else "", "at": int(b[1]) * 60 + int(b[2]), "to": b[3].strip()})
    return rows


def soon(q: dict, rows: list[dict], now: dt.datetime) -> dict:
    """"The next train", at eleven at night: the first one that still leaves today, or the first of tomorrow. The list began at 01:35 with trains that do not run on that day."""
    for on in (0, 1, 2):
        day, lo = now.date() + dt.timedelta(days=on), 0 if on else now.hour * 60 + now.minute
        if any(r["out"] >= lo and (not r["days"] or f"{day:%a}" in r["days"]) for r in rows):
            return {**q, "day": day.isoformat(), "lo": lo}
    return q


def say(q: dict, rows: list[dict], today: dt.date | None = None, most: int = 12) -> str:
    today = today or dt.date.today()
    day = dt.date.fromisoformat(q["day"]) if q["day"] else None
    late = lambda r: (r["out"] + r["takes"]) // 1440
    clock = lambda n: f"{n // 60 % 24:02d}:{n % 60:02d}"
    runs = [r for r in rows if not day or not r["days"] or f"{day:%a}" in r["days"]]
    has = lambda r: set(r["classes"].split(", ")) & ({"1A", "2A", "3A", "3E", "CC", "EC", "EA"} if q["cls"] == "AC" else {q["cls"]}) if q["cls"] else True
    fits = sorted((r for r in runs if q["lo"] <= r["out"] <= q["hi"] and has(r)), key=lambda r: r["out"])
    blank = q["cls"] and sum(q["lo"] <= r["out"] <= q["hi"] and not r["classes"] for r in runs)
    when = f" on {day:%A}, {day.day} {day:%B}" if day else ""
    span = "" if (q["lo"], q["hi"]) == (0, 1439) else f" after {clock(q['lo'])}" if q["hi"] == 1439 else f" until {clock(q['hi'])}" if not q["lo"] else f" between {clock(q['lo'])} and {clock(q['hi'])}"
    a, b = q["a"].title(), q["b"].title()
    span += f" with {q['cls']}" if q["cls"] else ""
    if not runs:
        return f"The railway's enquiry page lists no direct train from {a} to {b}{when}."
    if not fits:
        near = min([r for r in runs if has(r)] or runs, key=lambda r: min(abs(r["out"] - q["lo"]), abs(r["out"] - q["hi"])))
        return f"No direct train leaves {a} for {b}{when}{span}. The nearest one is **{near['no']} {near['name']}** at {clock(near['out'])} from {near['off']}, there at {clock(near['at'])}{' the next day' if late(near) else ''}."
    if q["best"] == "fast":
        fits.sort(key=lambda r: r["takes"])
    elif q["best"] == "last":
        fits.reverse()
    most = 5 if q["best"] else most
    first = {"fast": min(fits, key=lambda r: r["takes"]), "first": fits[0], "last": fits[0], "next": fits[0]}.get(q["best"])
    special = lambda r: re.search(r"demand|special|\bspl\b", f"{r['kind']} {r['name']}", re.I)
    line = lambda r: f"| {r['no']} {r['name']} | {clock(r['out'])} {r['off']} | {clock(r['at'])} {r['to']}{f' (+{late(r)} day)' if late(r) == 1 else f' (+{late(r)} days)' if late(r) else ''} | {r['takes'] // 60} h {r['takes'] % 60:02d} min | {r['classes'] or 'not listed'}{' (special train)' if special(r) else ''} |" + ("" if day else f" {', '.join(d for d in ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun') if d in r['days']) or 'Daily'} |")
    head = (f"The {dict(fast='fastest', first='first', last='last', next='next')[q['best']]} one is **{first['no']} {first['name']}**: {clock(first['out'])}{f' {"today" if day == today else "tomorrow" if (day - today).days == 1 else f"on {day:%A}"}' if q['best'] == 'next' and day else ''} from {first['off']}, there at {clock(first['at'])}, {first['takes'] // 60} h {first['takes'] % 60:02d} min.\n\n" if first else "")
    n = len(fits)
    title = f"{n} direct train{'s' if n > 1 else ''} from {a} to {b}{when}{span}" + (f", the {dict(fast='fastest', last='latest').get(q['best'], 'first')} {most}:" if n > most else ":")
    note = " Special trains do not always run." if any(map(special, fits[:most])) else ""
    note += f" {blank} more train{'s show' if blank > 1 else ' shows'} no classes, so I left {'them' if blank > 1 else 'it'} out." if blank else ""
    return head + title + "\n\n| Train | Leaves | Arrives | Takes | Classes |" + ("" if day else " Runs |") + "\n|---|---|---|---|---|" + ("" if day else "---|") + "\n" + "\n".join(line(r) for r in fits[:most]) + "\n\nThis is the timetable. It does not show free seats or fares, so check those before you go." + note
