"""What runs in the cinemas of a city, and at what times, from District. BookMyShow lets no program in, and a model needed a minute to find nothing."""
import datetime as dt
import re

URL = "https://www.district.in/movies/"
_SLUG = {"visakhapatnam": "vizag", "bangalore": "bengaluru", "hyd": "hyderabad", "secunderabad": "hyderabad", "bombay": "mumbai", "madras": "chennai", "calcutta": "kolkata", "delhi": "delhi-ncr", "new delhi": "delhi-ncr", "noida": "delhi-ncr", "gurgaon": "delhi-ncr"}
CITIES = "hyderabad|hyd|secunderabad|visakhapatnam|vizag|vijayawada|guntur|nellore|tirupati|warangal|kakinada|rajahmundry|kurnool|bengaluru|bangalore|mysore|mumbai|bombay|pune|nagpur|chennai|madras|coimbatore|madurai|kochi|kolkata|calcutta|new delhi|delhi|noida|gurgaon|jaipur|lucknow|indore|bhopal|ahmedabad|surat|chandigarh|amritsar"
_CITY = re.compile(rf"(?:[\s,]*\b(?:in|at|near|around)\s+|[\s,]+|^)(?P<c>{CITIES})\b", re.I)
_TIMES = re.compile(r"\b(?:show\s?(?:times?|timings?)|(?:movie|film|cinema)\s+(?:show\s?)?(?:timings?|times))\b(?:\s+(?:for|of))?", re.I)
_FILMS = re.compile(r"\b(?:movies?|films?|cinemas?)\b", re.I)
_ON = re.compile(r"\b(?:now\s+)?(?:running|playing|showing|screening)\b|\b(?:in|at)\s+(?:the\s+)?(?:theat(?:er|re)s?|cinemas?)\b", re.I)
_NOT = re.compile(r"\b(?:netflix|prime|hotstar|ott|youtube|tv|television|zee5|sony\s?liv|aha|book|tickets?|seats?|review\w*|who|why|cast|trailer|songs?|download|watch(?:ed|ing)?|releas\w+|upcoming|next (?:week|month)|last|old|remind|every|jobs?|trains?|bus(?:es)?)\b", re.I)
_WHEN = re.compile(r"\b(?:today|tonight|tomorrow|now|right now|currently|this (?:week|weekend|evening|morning|afternoon)|please|pls)\b", re.I)
_NEAR = re.compile(r"\b(?:near|around|at|in)\s+(?P<a>(?!me\b|my\b|the\b|here\b|english\b|hindi\b|telugu\b|tamil\b)[a-z][\w .'-]{2,30}?)\s*$", re.I)
_REST = re.compile(r"\b(?:what|which|whats|are|is|the|all|list|of|show|tell|give|me|near|nearby|here|in|on|for|and|also|any|good|my|city|area|then|ok|about|how|find|check|get|movies?|films?|cinemas?|theat(?:er|re)s?|right|there)\b|[^\w]+", re.I)


def read(text: str, lives: str = "") -> dict | None:
    """{do: films or times, film, city, area}, or None. "Movies releasing this week" is a question for the calendar of releases, not for this."""
    t = " ".join(text.replace("’", "'").split()).strip(" .?!")
    times = _TIMES.search(t)
    if len(t) > 100 or _NOT.search(t) or not times and not (_FILMS.search(t) and _ON.search(t)):
        return None
    t = " ".join(_WHEN.sub(" ", t).split())
    city = _CITY.search(t)
    near = re.search(r"\b(?:near(?:by)?(?: me)?|around (?:me|here)|here)\b", t, re.I)
    home = _CITY.search(f" {lives}") if lives else None
    if city:
        t = t[:city.start()] + " " + t[city.end():]
    t = (_TIMES if times else _ON).sub(" ", t).strip(" ,")
    area = _NEAR.search(t)
    if area:
        t = t[:area.start()]
    film = "" if not _REST.sub("", t) else " ".join(re.sub(r"^\W*(?:(?:what|which|are|is|the|show|tell|give|me|for|of|and)\s+)+|\b(?:movie|film)\b", " ", t, flags=re.I).split())
    if not times and (film or not (city or near)):
        return None  # "telugu movies running this week" is answered from the list of releases
    at = city["c"] if city else home["c"] if home else ""
    return {"do": "times" if times else "films", "film": film, "city": _SLUG.get(at.lower(), at.lower()), "area": area["a"].strip() if area else ""}


def again(text: str, asked: list[str], names: list[str] = (), lives: str = "") -> str:
    """"Showtimes near kukatpally", "and in vizag", "dada" after such a question: the whole question. Nothing if it is something else."""
    t, q = " ".join(text.split()).strip(" .?!"), None
    for old in asked:
        new = read(old, lives)
        q = {**new, "city": new["city"] or (q or {}).get("city", "")} if new else q if len(old.split()) <= 6 else None
    if not q or len(t) > 70:
        return ""
    new = read(t, lives)
    if new:
        return f"{t} in {q['city']}" if new["do"] == "times" and not _CITY.search(t) and q["city"] else ""
    said = [n for n in names if re.search(rf"(?<!\w){re.escape(n.split(':')[0])}(?!\w)", t, re.I)]
    if len(said) == 1 and not _NOT.search(t) and len(t.split()) <= len(said[0].split()) + 4:
        return f"showtimes for {said[0]}{f' near {q['area']}' if q['area'] else ''}{f' in {q['city']}' if q['city'] else ''}"
    if (c := _CITY.search(t)) and not _REST.sub("", t[:c.start()] + " " + t[c.end():]):
        return f"showtimes for {q['film']} in {c['c']}" if q["do"] == "times" and q["film"] else f"movies running in {c['c']}"
    return ""


def films(text: str) -> list[dict]:
    """[{name, kind}] from the page with all films, in its order."""
    text = re.split(r"^\s*(?:Upcoming movies|Explore More|Discover Movie|Find the Best)\b", text, maxsplit=1, flags=re.M)[0]
    out = []
    for m in re.finditer(r"^\s*(?P<n>[^\n|]{1,80})\n\s*(?P<k>(?:UA?\d{0,2}\+?|A|S|U/A[^|\n]*)\s*(?:\|[^\n]{2,80})?)\s*\n", text, re.M):
        cert, _, kind = m["k"].partition("|")
        if m["n"].strip() not in [f["name"] for f in out] and m["n"].strip() != "Book now":
            out.append({"name": m["n"].strip(), "cert": cert.strip(), "kind": re.sub(r"\s*\+\d+ more", "", kind).strip()})
    return out


def times(text: str) -> dict:
    """{day, long, langs, halls: [{name, times}]} from the page of one film."""
    lines = [x.strip() for x in text.split("\n") if x.strip()]
    halls, at = [], None
    clock = re.compile(r"(\d{1,2}):(\d\d)\s*([AP])M$")
    for i, x in enumerate(lines):
        if m := clock.match(x):
            if at is not None:
                at["times"].append((int(m[1]) % 12 + 12 * (m[3] == "P")) * 60 + int(m[2]))
        elif i + 1 < len(lines) and re.match(r"[\d.]+ k?m away$", lines[i + 1]):
            halls.append(at := {"name": x, "times": []})
    day = next((f"{lines[i + 1]} {lines[i]}" for i, x in enumerate(lines[:-1]) if re.fullmatch(r"JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC", x) and lines[i + 1].isdigit()), "")
    long = next((x for x in lines[:40] if re.fullmatch(r"\d+h(?: \d+m)?", x)), "")
    return {"day": day, "long": long, "halls": [h for h in halls if h["times"]]}


def date(day: str, today: dt.date | None = None) -> str:
    """"26 DEC" gives "Saturday, 26 December"."""
    today = today or dt.date.today()
    try:
        d = dt.datetime.strptime(f"{day.title()} {today.year}", "%d %b %Y").date()
    except ValueError:
        return ""
    d = d.replace(year=d.year + 1) if (today - d).days > 180 else d
    return {0: "today, ", 1: "tomorrow, "}.get((d - today).days, "") + f"{d:%A}, {d.day} {d:%B}"


_clock = lambda n: f"{n // 60:02d}:{n % 60:02d}"
place = lambda slug: {"delhi-ncr": "Delhi"}.get(slug, slug.title())


def in_area(halls: list[dict], area: str) -> list[dict]:
    flat = lambda s: re.sub(r"\W+", "", s).casefold()
    return [h for h in halls if flat(area) in flat(h["name"])]


def say_films(rows: list[dict], city: str) -> str:
    return f"Running in {place(city)} now:\n\n" + "\n".join(f"{i}. **{f['name']}**" + (f": {', '.join(x for x in (f['kind'], f['cert']) if x)}" if f["kind"] or f["cert"] else "") for i, f in enumerate(rows, 1)) + "\n\nName one, and I will tell you where and when it runs."


def say_times(film: str, got: dict, q: dict, today: dt.date | None = None, most: int = 8) -> str:
    near = in_area(got["halls"], q["area"]) if q["area"] else []
    halls, day = near or got["halls"], date(got["day"], today)
    head = f"**{film}**{f' ({got['long']})' if got['long'] else ''} in {q['area'].title() + ', ' if near else ''}{place(q['city'])}{f', {day}' if day else ''}:"
    if q["area"] and not near:
        head = f"No cinema with {q['area'].title()} in its name shows it. Elsewhere, {head[0].lower() + head[1:]}"
    more = len(halls) - most
    return head + "\n\n" + "\n".join(f"- **{h['name']}**: {', '.join(_clock(t) for t in sorted(set(h['times'])))}" for h in halls[:most]) + (f"\n\n{more} more cinema{'s show' if more > 1 else ' shows'} it. Name an area to see the ones there." if more > 0 else "")


def say_area(rows: list[tuple[str, dict]], q: dict, today: dt.date | None = None) -> str:
    """rows: (film, what times() read). All that runs in one area."""
    by: dict[str, list[str]] = {}
    for film, got in rows:
        for h in in_area(got["halls"], q["area"]):
            by.setdefault(h["name"], []).append(f"  - {film}: {', '.join(_clock(t) for t in sorted(set(h['times'])))}")
    day = next((date(g["day"], today) for _, g in rows if g["day"]), "")
    return f"In {q['area'].title()}, {place(q['city'])}{f', {day}' if day else ''}:\n\n" + "\n".join(f"- **{n}**\n" + "\n".join(x) for n, x in by.items()) if by else ""
