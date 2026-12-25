"""Gold and silver rates in Indian cities, from the page that Goodreturns keeps for each. After "gold rate in hyderabad", a model answered "and silver" with 104 a gram "today". It was 165."""
import re

URL = "https://www.goodreturns.in/%s-rates/%s"
_SLUG = {"bengaluru": "bangalore", "vizag": "visakhapatnam", "bombay": "mumbai", "madras": "chennai", "calcutta": "kolkata", "new delhi": "delhi", "secunderabad": "hyderabad", "hyd": "hyderabad", "trivandrum": "kerala", "kochi": "kerala"}
CITIES = ("hyderabad|secunderabad|hyd|bangalore|bengaluru|mumbai|bombay|new delhi|delhi|chennai|madras|kolkata|calcutta|pune|ahmedabad|vijayawada|visakhapatnam|vizag|warangal|guntur|tirupati|nellore|kakinada|rajahmundry|kurnool|coimbatore|madurai|trichy|salem|"
          "mysore|mangalore|hubli|jaipur|lucknow|kanpur|patna|surat|vadodara|rajkot|nagpur|nashik|indore|bhopal|chandigarh|ludhiana|bhubaneswar|cuttack|guwahati|ranchi|raipur|kerala|kochi|trivandrum")
_METAL = r"(?P<metal>gold|silver|platinum)"
_RATE = r"(?:rates?|prices?|cost|bhav|dhara)"
_ASK = re.compile(rf"\b{_METAL}\b.{{0,30}}\b{_RATE}\b|\b{_RATE}\b.{{0,25}}\b(?P<m2>gold|silver|platinum)\b|\bhow much is\b.{{0,25}}\b(?P<m3>gold|silver|platinum)\b", re.I)
_NOT = re.compile(r"\b(?:will|should|would|why|when|predict\w*|forecast|expect\w*|next (?:week|month|year)|last (?:week|month|year)|yesterday|history|since|graph|chart|loan|etf|bonds?|sip|funds?|futures|invest\w*|jewell?ery|chains?|rings?|necklaces?|watch(?:es)?|plated|medal|coins?|buy|sell|dubai|usa?|london|usd|dollars?|ounce|"
                  r"tell me when|let me know|every|remind|alert|compare|vs|versus|19\d\d|20\d\d|mcx|shares?|stocks?|fall\w*|rise|rising|drop\w*|gone|go(?:ing)?)\b", re.I)
_AT = re.compile(rf"\b(?P<c>{CITIES})\b", re.I)
_GRAMS = re.compile(r"\b(\d{1,4})\s*(?:g|gm|gms|grams?)\b|\b(?P<tola>tolas?|sovereigns?|savaran|pavan)\b|\b(?P<kg>kgs?|kilo(?:gram)?s?)\b", re.I)
_REST = re.compile(r"\b(?:what|whats|is|are|the|today|todays|now|current(?:ly)?|latest|live|right|in|at|for|of|per|an?|and|or|also|please|pls|tell|show|give|me|check|get|rates?|prices?|cost|bhav|dhara|how|much|about|gold|silver|platinum|karat|carat|ct|kt?|(?:18|22|24)\s*(?:k|kt|ct|karat|carat)?|pure|india|here|ok|so|then|only|one|find|look|up|s)\b|[^\w]+|\d+\s*(?:g|gm|gms|grams?)\b", re.I)


def read(text: str, lives: str = "") -> dict | None:
    """{metal, city, grams}, or None if this is not about what it costs today."""
    t = " ".join(text.replace("’", "'").split())
    m = _ASK.search(t)
    if not m or len(t) > 100 or _NOT.search(t):
        return None
    at = _AT.search(t)
    if _REST.sub("", _GRAMS.sub(" ", _AT.sub(" ", t))):
        return None  # "in dubai", "gold rate by weight and purity table": another question
    return {"metal": (m["metal"] or m["m2"] or m["m3"]).lower(), "city": _city(at["c"] if at else (h["c"] if (h := _AT.search(lives)) else "")), "grams": _grams(t)}


def _city(c: str) -> str:
    c = c.lower()
    return _SLUG.get(c, c)


def _grams(t: str) -> float:
    m = _GRAMS.search(t)
    return 0 if not m else float(m[1]) if m[1] else 1000 if m["kg"] else 10 if m["tola"].lower().startswith("tola") else 8


def again(text: str, asked: list[str], lives: str = "") -> str:
    """"And silver", "in mumbai", "10 grams" after such a question: the whole question. Nothing if it is something else."""
    t = " ".join(text.split())
    if len(t) > 50 or read(t, lives) or _NOT.search(t) or _REST.sub("", _GRAMS.sub(" ", _AT.sub(" ", t))):
        return ""
    q = None
    for old in asked:
        q = read(old, lives) or (read(w, lives) if q and (w := _joined(old, q)) else None)
    return _joined(t, q) if q else ""


def _joined(t: str, q: dict) -> str:
    metal, at, grams = re.search(_METAL, t, re.I), _AT.search(t), _grams(t)
    if not (metal or at or grams) or _REST.sub("", _GRAMS.sub(" ", _AT.sub(" ", t))):
        return ""
    city, grams = at["c"] if at else q["city"], grams or q["grams"]
    return f"{(metal['metal'] if metal else q['metal']).lower()} rate today{f' in {city}' if city else ''}{f' for {grams:g} grams' if grams else ''}"


def address(q: dict) -> str:
    return URL % (q["metal"], f"{q['city']}.html" if q["city"] else "")


def rupees(n: float) -> str:
    s = f"{n:.0f}"
    head, tail = s[:-3], s[-3:]
    head = re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head)
    return f"₹{head},{tail}" if head else f"₹{tail}"


def answer(q: dict, text: str) -> str:
    """The figures out of the page's own table, or nothing."""
    num = lambda s: float(s.replace(",", ""))
    where = f"in {q['city'].title()}" if q["city"] else "in India"
    n = q["grams"] or (10 if q["metal"] == "gold" else 1000 if q["metal"] == "silver" else 10)
    many = "1 kg" if n == 1000 else f"{n:g} grams"
    if q["metal"] == "gold":
        m = re.search(r"^\s*1\s+₹([\d,]+)\s*\(([+-]?\s?[\d,]+)\)\s+₹([\d,]+)\s*(?:\([^)]*\))?\s+₹([\d,]+)", text, re.M)
        if not m:
            return ""
        k24, step, k22, k18 = num(m[1]), num(m[2].replace(" ", "")), num(m[3]), num(m[4])
        moved = f"24 karat is {rupees(abs(step))} a gram {'more' if step > 0 else 'less'} than yesterday." if step else "The same as yesterday."
        return (f"Gold {where} today: 22 karat **{rupees(k22)}** a gram, 24 karat **{rupees(k24)}**, 18 karat {rupees(k18)}.\n\n" + (f"{many}: {rupees(k22 * n)} in 22 karat, {rupees(k24 * n)} in 24 karat. " if n != 1 else "") + moved + " Jewellers add making charges and GST.")
    m = re.search(r"^\s*1\s+₹([\d,.]+)\s+₹([\d,.]+)", text, re.M)
    if not m:
        return ""
    now, before = num(m[1]), num(m[2])
    kg = re.search(r"^\s*1,?000\s+₹([\d,]+)", text, re.M)
    total = num(kg[1]) if kg and n == 1000 else now * n
    return f"{q['metal'].title()} {where} today: **₹{now:g}** a gram, {many} for **{rupees(total)}**. " + (f"That is ₹{abs(now - before):g} a gram {'more' if now > before else 'less'} than yesterday." if now != before else "The same as yesterday.")
