"""The weather, from Open-Meteo (free, no key, no account). Weather websites often refuse automated browsers, and this takes a second instead of a minute."""
import re
import time
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

PLACES, FORECAST = "https://geocoding-api.open-meteo.com/v1/search", "https://api.open-meteo.com/v1/forecast"
_ASK = re.compile(r"\b(?:weather|temperature|forecast|humidity|umbrella|(?:going to|gonna|will it|does it|is it|chance of|any|how) (?:be )?(?:rain\w*|snow\w*|hot|cold|sunny|windy|cloudy))\b", re.I)
_NOT = re.compile(r"\b(?:why|explain|mean\w*|poem|story|essay|caption|write|joke|song|history|average|record|climate|oven|fever|body|cpu|gpu|boil\w*|melt\w*|website|site|app|video|open|download|stock|sales|yesterday|last|20[01]\d|page|this one|it say|best|visit|wear|pack)\b", re.I)
_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_WHEN = rf"(?:right now|now|currently|today|tonight|tomorrow|tmrw|tmr|day after tomorrow|(?:this |next |coming )?(?:{'|'.join(_DAYS)}|weekend|week)|(?:next |the next )?\d+ days|this (?:morning|afternoon|evening))"
_POLITE = r"(?:please|pls|plz|bro|thanks|like|out|there|be|the|on|for|going|to|is|it|in|at|of|by)"
_MORE = re.compile(r"^\W*(?:and|what about|how about|wt about|then)?\s*(?:the\s*$)?(?:in|at|for|on)?\s*(?P<place>(?!(?:it|that|this|why|how|when|what|who|which|where|is|are|do|does|did|thanks?|ok(?:ay)?|yes|no)\b)[^\W\d][\w .,'’-]{1,40}?)?(?:\s+(?:in|at|for|on|the))*\W*$", re.I)
SKY = {0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "fog", 48: "fog", 51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
       66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow", 80: "light showers", 81: "showers", 82: "heavy showers", 85: "snow showers", 86: "heavy snow showers", 95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}


# "kal pune me barish hogi kya", "repu hyderabad lo varsham paduthunda": Hindi and Telugu in English letters
_SKY = r"mausam|mosam|baarish|barish|baris|garmi|thandi?|varsham|vaana|vana|vathavaranam|vatavaranam"
_DAY = {"day after tomorrow": "parson?|ellundi", "tomorrow": "kal|repu", "today": "aaj|aj|ivv?ala|ee ?roju"}
_SMALL = r"\b(?:kya|kaisa|kaisi|kesa|hai|he|hoga|hogi|honge|rahega|rahegi|ho|padega|padegi|ka|ki|ke|ela|undi|untundi|untadi|vuntundi|paduthunda|padutunda|padthunda|vasthunda|vastunda|a+|bhai|anna|yaar|batao|bata|do|cheppu)\b"


def in_english(text: str) -> str:
    if not re.search(rf"\b(?:{_SKY})\b|\bweather\b.*\b(?:kaisa|kaisi|ela|hai|undi|hoga)\b|\b(?:mein|lo)\s+weather\b", text, re.I) or re.search(r"\b(?:song|gaana|movie|play|open|download|meaning|recipe|translate)\b", text, re.I):
        return text
    for day, words in _DAY.items():
        text = re.sub(rf"\b(?:{words})\b", day, text, flags=re.I)
    text = re.sub(r"\b([A-Za-z]{3,}(?: [A-Za-z]{3,})?)\s+(?:mein|main|mai|me|lo)\b", r"in \1 ,", re.sub(rf"\b(?:{_WHEN})\b", lambda m: f"{m[0]} ,", text, flags=re.I), flags=re.I)
    return " ".join(("weather " + re.sub(_SMALL, " ", re.sub(rf"\b(?:{_SKY}|weather)\b", " ", text, flags=re.I), flags=re.I)).replace(" ,", ",").strip(" ,?").split())


def read(text: str, last: dict | None = None) -> dict | None:
    """"Will it rain in Goa tomorrow?" gives {"place": "Goa", "when": "tomorrow"}. last: what the previous question was about, for "and in Pune?"."""
    text = in_english(" ".join(text.split()))
    if len(text) > 110 or _NOT.search(text) or re.search(r"\b(?:and|then) (?:\w+ )?(?:book|open|find|send|tell|suggest|plan|write|compare|buy)\b", text, re.I):
        return None
    when = (re.findall(rf"\b{_WHEN}\b", text, re.I) or [""])[-1].lower()
    if not _ASK.search(text):
        m = _MORE.match(re.sub(rf"\b{_WHEN}\b", " ", text, flags=re.I)) if last and len(text.split()) <= 6 else None
        if not m or not (m["place"] or when) or (m["place"] and not last.get("asked") and not re.match(r"\W*(?:and|what about|how about|wt about|in|at|for)\b", text, re.I)):
            return None
        return {"place": (m["place"] or last.get("place") or "").strip(" .,"), "when": when or last.get("when", ""), **({"at": last["at"]} if last.get("at") and not m["place"] else {})}
    if re.search(r"\bwhere i (?:live|am|stay)\b|\bi (?:live|stay|am) in\b|\bmy (?:city|place|town|area)\b", text, re.I):
        return {"place": "", "when": when}
    rest = re.sub(rf"\b{_WHEN}\b", " , ", text, flags=re.I)
    m = re.search(r"\b(?:in|at|for|of|near|around)\s+(?!(?:the )?(?:weather|temperature|forecast|rain|chance)\b)([^\W\d][\w .'’-]*(?:,\s*[^\W\d][\w .'’-]+)?)", rest, re.I)
    place = m[1] if m else re.sub(r"\b(?:weather|temperature|forecast|humidity|umbrella|rain\w*|snow\w*|hot|cold|sunny|windy|cloudy|what(?:['’]?s)?|whats|hows|how(?:['’]?s)?|will|going|gonna|chance|any|need|do|does|i|an?|carry|take|should|tell|me|give|show|check|get|current|hey|hi|today['’]?s|report|update|outside|here|my|city|area)\b", " ", rest, flags=re.I)
    place = re.sub(rf"(?:^|\s|,)+{_POLITE}(?=\s|$|,)", " ", re.sub(r"[?!.]+$", "", place.strip()), flags=re.I)
    place = " ".join(place.split()).strip(" ,.?!")
    if len(place) < 2 and last and last.get("place"):  # "should I carry an umbrella?", right after the weather in Hyderabad
        return {"place": last["place"], "when": when or last.get("when", ""), **({"at": last["at"]} if last.get("at") else {})}
    return {"place": place if len(place) > 1 and len(place.split()) <= 5 else "", "when": when, **({"odd": True} if len(place.split()) > 5 else {})}


def _span(when: str, days: list[str]) -> tuple[int, int]:
    """Which days of the forecast are meant: first and number."""
    if n := re.search(r"\d+", when):
        return 0, max(1, min(int(n[0]), len(days)))
    if "day after" in when:
        return 2, 1
    if when in ("tomorrow", "tmrw", "tmr"):
        return 1, 1
    wd = [time.strptime(d, "%Y-%m-%d").tm_wday for d in days]
    for i, name in enumerate(_DAYS):
        if name in when:
            at = next((k for k, w in enumerate(wd) if w == i and (k or "next" not in when)), 0)
            return at, 1
    if "weekend" in when:
        at = next((k for k, w in enumerate(wd) if w in (5, 6)), 0)
        return at, 2 if wd[at] == 5 else 1
    return (0, 7) if "week" in when else (0, 1)


# States that people name like a city, and the city whose weather is shown for them
STATES = {"goa": "Panjim", "kerala": "Kochi", "karnataka": "Bengaluru", "tamil nadu": "Chennai", "telangana": "Hyderabad", "andhra pradesh": "Vijayawada", "andhra": "Vijayawada", "maharashtra": "Mumbai", "gujarat": "Ahmedabad", "rajasthan": "Jaipur",
          "punjab": "Ludhiana", "haryana": "Gurugram", "uttar pradesh": "Lucknow", "bihar": "Patna", "west bengal": "Kolkata", "odisha": "Bhubaneswar", "assam": "Guwahati", "himachal": "Shimla", "himachal pradesh": "Shimla", "uttarakhand": "Dehradun",
          "kashmir": "Srinagar", "ladakh": "Leh", "sikkim": "Gangtok", "meghalaya": "Shillong", "madhya pradesh": "Bhopal", "chhattisgarh": "Raipur", "jharkhand": "Ranchi", "california": "Los Angeles", "florida": "Miami", "texas": "Austin", "bali": "Denpasar"}


# Names the place search does not know, or knows only as another place somewhere else
ALSO = {"bangalore": "Bengaluru", "bombay": "Mumbai", "calcutta": "Kolkata", "madras": "Chennai", "pondicherry": "Puducherry", "pondy": "Puducherry", "trivandrum": "Thiruvananthapuram", "cochin": "Kochi", "mysore": "Mysuru", "mangalore": "Mangaluru",
        "gurgaon": "Gurugram", "banaras": "Varanasi", "benares": "Varanasi", "kashi": "Varanasi", "allahabad": "Prayagraj", "coorg": "Madikeri", "manali": "Manali, Himachal Pradesh", "calicut": "Kozhikode", "tanjore": "Thanjavur", "belgaum": "Belagavi",
        "bellary": "Ballari", "hyd": "Hyderabad", "blr": "Bengaluru", "panaji": "Panjim", "la": "Los Angeles", "sf": "San Francisco", "nyc": "New York", "peking": "Beijing", "saigon": "Ho Chi Minh City"}
_plain = lambda s: "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if c.isalnum() and not unicodedata.combining(c))


def _near(p: dict) -> bool:
    """In the same time zone as this computer, so most likely the one that is meant."""
    now = datetime.now().astimezone()
    try:
        return now.astimezone(ZoneInfo(p.get("timezone") or "UTC")).utcoffset() == now.utcoffset()
    except (KeyError, ValueError, OSError):
        return False


def _best(found: list[dict], name: str) -> dict:
    """Many places share a name: a larger one, one that is spelt exactly so and one nearby come first."""
    return max(found, key=lambda p: ((p.get("population") or 300) * (30 if _plain(p["name"]) == _plain(name) else 1) * (30 if _near(p) else 1)))


async def _find(c: httpx.AsyncClient, place: str) -> dict | None:
    name, _, region = (x.strip() for x in place.partition(","))
    if name.casefold() in ALSO:
        name, _, r2 = (x.strip() for x in ALSO[name.casefold()].partition(","))
        region = region or r2
    r = await c.get(PLACES, params={"name": STATES.get(name.casefold(), name), "count": 10, "language": "en", "format": "json"})
    r.raise_for_status()
    found = r.json().get("results") or []
    if name.casefold() in STATES or region:
        found = [p for p in found if (region or name).casefold() in f"{p.get('admin1', '')} {p.get('country', '')} {p.get('country_code', '')}".casefold()] or ([] if name.casefold() in STATES else found)
    p = _best(found, STATES.get(name.casefold(), name)) if found else None
    return p if p and ((p.get("population") or 0) >= 10000 or _plain(p["name"]) == _plain(name)) else None  # not "Bangalore Town" for Bangalore


async def answer(q: dict, transport=None) -> tuple[str, dict] | None:
    """The answer in words and the place, for the next question. None if there is no such place."""
    async with httpx.AsyncClient(timeout=8, transport=transport) as c:
        p = q.get("at") or await _find(c, q["place"])
        if not p:
            return None
        us = p.get("country_code") == "US"
        r = await c.get(FORECAST, params={"latitude": p["latitude"], "longitude": p["longitude"], "timezone": "auto", "forecast_days": 10, "current": "temperature_2m,apparent_temperature,weather_code,relative_humidity_2m,wind_speed_10m",
                                          "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max", **({"temperature_unit": "fahrenheit", "wind_speed_unit": "mph"} if us else {})})
        r.raise_for_status()
        f = r.json()
    d, now, deg = f["daily"], f["current"], "°F" if us else "°C"
    full = ", ".join(dict.fromkeys(x for x in (p["name"], p.get("admin1"), p.get("country")) if x))

    def day(i: int) -> str:
        rain = d["precipitation_probability_max"][i]
        return f"{SKY.get(d['weather_code'][i], 'mixed')}, {d['temperature_2m_min'][i]:.0f} to {d['temperature_2m_max'][i]:.0f} {deg}" + (f", {rain}% chance of rain" if rain is not None else "")
    first, n = _span(q["when"], d["time"])
    called = lambda i: ("Today, " if i == 0 else "Tomorrow, " if i == 1 else "") + time.strftime("%A %d %B", time.strptime(d["time"][i], "%Y-%m-%d")).replace(" 0", " ")
    out = [f"**{full}**"]
    if first == 0:
        out.append(f"Now: {SKY.get(now['weather_code'], 'mixed')}, {now['temperature_2m']:.0f} {deg} (feels like {now['apparent_temperature']:.0f} {deg}), humidity {now['relative_humidity_2m']:.0f}%, wind {now['wind_speed_10m']:.0f} {'mph' if us else 'km/h'}.")
    out.append("\n".join(f"- {called(i)}: {day(i)}" for i in range(first, min(first + n, len(d["time"])))) if n > 1 else f"{called(first)}: {day(first)}.")
    wet = [x for x in d["precipitation_probability_max"][first:first + max(1, n)] if x is not None]
    if wet and (m := re.search(r"\bumbrella\b|\b(?:will it|is it going to|going to|gonna|does it|should i)\b.*\brain", q.get("said", ""), re.I)):  # a yes or no first, then the figures
        top, take = max(wet), m[0].lower() == "umbrella"
        out.insert(0, (f"Yes, take one: up to {top}% chance of rain." if take else f"Probably yes: up to {top}% chance of rain.") if top >= 50 else f"Better take one, to be safe: {top}% chance of rain." if take and top >= 25 else f"Maybe: {top}% chance of rain." if top >= 25 else f"No{', you do not need one' if take else ', it looks dry'}: {top}% chance of rain.")
    return "\n\n".join([*out, "Source: [Open-Meteo](https://open-meteo.com)"]), {**{k: p.get(k) for k in ("name", "admin1", "country", "country_code", "latitude", "longitude")}, "full": full}
