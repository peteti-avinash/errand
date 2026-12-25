""""Top 10 ROG Strix laptops by price and specs from Amazon and Flipkart", then "top 10 best under 2 lakhs": read from the shops' own lists and put in order by the program.
A model clicked through product pages for four and a half minutes, gave 8 of 10, and took the second message for a new question: its answer was a list of motorcycles."""
import re
import unicodedata

from . import buys
from .agent.checks import LIMIT, amount
from .agent.tools import _EXTRAS, _NO_GOODS, price_in_shops

SHOPS = ("flipkart", "amazon", "croma", "reliancedigital", "snapdeal", "meesho", "myntra", "ajio", "nykaa", "ebay")
_SHOP = re.compile(rf"\b(?:{'|'.join(SHOPS)})(?:\.(?:in|com|co\.\w+))?\b", re.I)
_LAPTOP = r"laptops?|notebooks?(?! paper)|macbooks?|ultrabooks?|chromebooks?"
_GOODS = re.compile(rf"\b(?:(?:laptop|phone|mobile|tablet|monitor|tv|table|bike|microphone|mic) (?:stands?|holders?|mounts?|covers?|cases?|bags?|sleeves?|chargers?|coolers?)|cooling pads?|power ?banks?|washing machines?|air (?:conditioners?|coolers?|fryers?|purifiers?)|vacuum cleaners?|water (?:bottles?|purifiers?|heaters?)|"
                    rf"hard (?:disks?|drives?)|pen ?drives?|memory cards?|graphics cards?|gaming (?:chairs?|mouse|mice|keyboards?|headsets?|consoles?)|office chairs?|study (?:tables?|lamps?)|mixer grinders?|induction (?:cooktops?|stoves?)|electric kettles?|room heaters?|smart ?(?:watch(?:es)?|phones?|tvs?|bulbs?)|"
                    rf"{_LAPTOP}|phones?|mobiles?|tablets?|ipads?|iphones?|monitors?|tvs?|televisions?|projectors?|printers?|cameras?|webcams?|microphones?|mics?|speakers?|soundbars?|headphones?|headsets?|earphones?|earbuds|airpods|neckbands?|keyboards?|mouse|mice|routers?|ssds?|chargers?|cables?|adapters?|"
                    r"fridges?|refrigerators?|acs?|coolers?|fans?|geysers?|heaters?|irons?|mixers?|grinders?|juicers?|blenders?|toasters?|ovens?|microwaves?|cookers?|kettles?|stoves?|dishwashers?|trimmers?|shavers?|hair ?dryers?|watches|"
                    r"shoes|sneakers|sandals|slippers|backpacks?|bags?|suitcases?|trolleys?|wallets?|jackets?|t-?shirts?|shirts?|jeans|sarees?|kurtas?|sunglasses|helmets?|mattress(?:es)?|pillows?|chairs?|sofas?|desks?|tables?|lamps?|bottles?|dumbbells?|treadmills?|cycles?|guitars?|drones?|toys?|perfumes?|sunscreens?)\b", re.I)
_LAP = re.compile(rf"\b(?:{_LAPTOP})\b(?! (?:stand|holder|mount|cover|case|bag|sleeve|charger|cooler|table|cooling|skin|desk|backpack))", re.I)
_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15}
_NUM = rf"(?:\d{{1,2}}|{'|'.join(_WORDS)})"
_COUNT = re.compile(rf"\b(?:top|best|cheapest|first|list(?: of)?|give(?: me)?|show(?: me)?|find(?: me)?(?: the)?|the)\s+(?P<a>{_NUM})\b(?!\s*(?:gb|tb|k\b|inch|lakh|thousand|star|%|hz|mah|w\b))|\b(?P<b>{_NUM})\s+(?:best|top|cheapest|good|options|highest)\b", re.I)
_RATED = re.compile(r"\b(?:best|top|highest|well|most|good)[- ]?rated\b|\b(?:highest|best|good|top)\s+(?:customer\s+|user\s+|buyer\s+)?(?:ratings?|reviews?|reviewed)\b|\bby\s+(?:ratings?|reviews?)\b", re.I)
_VALUE = re.compile(r"\b(?:at |for |on |with )?(?:the )?(?:(?:best|good|right|cheapest|lowest) )?(?:prices?|cost)?\s*(?:acc(?:ording|\.)?|based|depending|wrt|compared|vs|versus|to|for|and|with|as per)\s*(?:to |on |the |its |their |per )*(?:specs?|specifications?|performance|configuration)\b|\bvalue[- ]for[- ]money\b|\bvfm\b|\bbest value\b|\b(?:most )?worth(?: the| its)? (?:money|price)\b|\bprice[- ]to[- ]performance\b|\bbang for (?:the |my )?buck\b", re.I)
_SPECS = re.compile(r"\b(?:best|highest|strongest|top|by|good|most)\s+(?:specs?|specifications?|performance|configuration|powerful)\b", re.I)
_CHEAP = re.compile(r"\b(?:cheap(?:est|er)?(?: first)?|lowest prices?(?: first)?|low(?:est)? to high(?:est)?|least expensive|best prices?|best deals?|low price|sort(?:ed)? by price|by price)\b", re.I)
_ASKS = re.compile(r"\b(?:best|top|good|suggest|recommend\w*|cheap\w*|list|find|show|rated|compare|check|search|which|options|give|need|want|looking)\b", re.I)
_NOT = re.compile(r"^\W*(?:open|click|play|write|draft|remind|add|track|cancel|order|remember|note|why|how|explain|translate|when|who|where|is|are|does|do|did|has|have|my|the (?:first|second|third|last|one))\b|\b(?:repair|service cent(?:er|re)|second[- ]?hand|used|refurbished|rent|near me|nearby|shops? (?:in|near)|store near|manual|driver|wallpapers?|review of|youtube|videos?|"
                  r"difference|vs|versus|every (?:day|hour|morning|week)|tell me when|let me know|drops?|email|word file|excel|pdf|ppt|table of|exam|recipe|picture|photo|under warranty|brands?|compan(?:y|ies))\b", re.I)
_WHO = re.compile(r"\bfor (men|women|boys|girls|kids|children|babies)\b", re.I)
_PURPOSE = re.compile(r"\bfor\s+(?!gaming\b|me\b|the\b|best\b|under\b|top\b|a\b)\w+|\b(?:good|better|great|nice|long|big|best)\s+(?:camera|battery|display|screen|sound|bass|mic|build|quality|cooling)\b|\b(?:student|college|coding|programming|editing|office work|travel(?:ling)?)\b", re.I)
_USE = re.compile(r"\b(?:for|to (?:do|use for))\s+(?:(?:my|a|the|his|her|daily|everyday|basic|normal|online)\s+)*(?P<a>college|university|school|studies|studying|study|students?|coding|programming|office(?: work)?|work|home|browsing|(?:every ?day|daily|general|home|office) use)\b(?:\s+(?:students?|use|work))?|\b(?P<b>student|college|programming|coding)(?= laptops?\b)", re.I)
_HARD = re.compile(r"\bfor\s+(?:my\s+)?(?P<a>(?:video|photo|film) editing|editing|3d (?:modell?ing|rendering|work|design)|rendering|animation|auto ?cad|cad|machine learning|data science|graphic design(?:ing)?|live ?streaming|streaming)\b", re.I)
_KIN = re.compile(r"\bfor\s+(?:my|our|a|an|the|his|her)?\s*(?:(?:old|elderly|little|younger|elder)\s+)?(?:mother|mom|mum|mummy|amma|father|dad|papa|nanna|parents?|brother|sister|wife|husband|son|daughter|kid|grand(?:mother|father|ma|pa|parents)|friend|boyfriend|girlfriend|uncle|aunt(?:y|ie)?|boss|teacher|senior citizens?|elderly|old (?:people|person))\b", re.I)
_LASTS = re.compile(r"\b(?:with|and|having|has)\s+(?:an?\s+)?(?:very\s+)?(?:good|great|big|best|long|nice|strong|better|huge)\s+(?:battery(?:\s+(?:life|backup))?|backup)\b", re.I)
_SPEC = re.compile(r"\b(?:\d{1,3}\s?gb(?:\s?(?:ram|ssd|storage|vram))?|\d\s?tb(?:\s?(?:ssd|storage))?|(?:rtx|gtx|rx)\s?-?\d{3,4}(?:\s?ti)?|(?:core\s)?(?:i[3579]|ultra\s?[579])|ryzen\s?[3579]|amd|intel|oled|\d{2,3}\s?hz|5g)\b", re.I)
_BRANDS = {"asus", "rog", "strix", "tuf", "hp", "omen", "victus", "dell", "alienware", "lenovo", "legion", "loq", "acer", "nitro", "predator", "msi", "apple", "macbook", "samsung", "gigabyte", "aorus", "infinix", "honor", "xiaomi", "redmi", "mi", "realme", "oneplus", "vivo", "oppo", "poco", "iqoo", "motorola", "moto", "nothing", "google", "pixel", "nokia",
           "boat", "noise", "jbl", "sony", "bose", "sennheiser", "zebronics", "portronics", "logitech", "lg", "whirlpool", "haier", "godrej", "voltas", "daikin", "bosch", "ifb", "prestige", "philips", "bajaj", "havells", "usha", "crompton", "canon", "nikon", "epson", "tcl", "vu", "hisense", "puma", "nike", "adidas", "reebok", "zephyrus", "vivobook", "zenbook", "thinkpad", "ideapad", "inspiron", "pavilion"}
_FILL = re.compile(r"\b(?:hey|hi|please|pls|plz|ok(?:ay)?|so|now|today|currently|can|could|you|u|i|we|me|us|my|want|need|looking|to|buy|get|give|show|tell|find|check|search|see|list|out|suggest|recommend(?:ed|ations?)?|suggestions?|options?|which|what|whats|is|are|the|an?|some|any|all|best|top|good|great|nice|new|latest|popular|available|"
                   r"of|on|in|from|at|for|by|with|and|or|also|then|only|just|both|them|these|those|this|that|it|ones?|compare|comparison|compared|make|sort(?:ed)?|first|prices?|priced|cost|rates?|range|budget|rupees|rs|inr|india|online|shops?|stores?|sites?|websites?|around|about|how|under|below|within|within my|20\d\d|models?|items?|products?|things?|again|instead|there|but|not|do|does|should|would|like|lakhs?|k|each|deals?|offers?|acc|according|as|per|wise|based|specs?|specifications?)\b|[^\w\s.+-]+|(?<!\w)[-.+]+|[-.+]+(?!\w)", re.I)


def _fix(text: str) -> str:
    """"2lakths", "1.5 lacs" and "80k" as a limit is read."""
    t = re.sub(r"(\d)\s*(?:la(?:k(?:h|th|ht|t)?|ckh?|c)s?)\b", r"\1 lakh", " ".join(text.split()), flags=re.I)
    t = re.sub(r"\b(under|below|within|upto|up to)(?=\d|₹)", r"\1 ", t, flags=re.I)
    return re.sub(r"\bupto\b", "up to", re.sub(r"\bfor gaming\b", "gaming", t, flags=re.I), flags=re.I)


def _limits(t: str) -> tuple[int, int]:
    lo = hi = 0
    if m := re.search(r"\b(?:between|from)\s+(?:₹|rs\.?\s*)?(\d[\d,.]*)\s*(k|thousand|lakh)?\s*(?:and|to|-)\s*(?:₹|rs\.?\s*)?(\d[\d,.]*)\s*(k|thousand|lakh)?\b", t, re.I):
        by = {"k": 1e3, "thousand": 1e3, "lakh": 1e5, None: 1}
        two = (m[4] or "").lower() or None
        return int(amount(m[1].rstrip(".,")) * by[(m[2] or "").lower() or two]), int(amount(m[3].rstrip(".,")) * by[two])
    for m in LIMIT.finditer(t):
        n = int(amount(m["n"]) * {"k": 1000, "t": 1000, "l": 100000}.get((m["k"] or " ")[0].casefold(), 1))
        lo, hi = (lo, n) if m["max"] else (n, hi)
    return lo, hi


def _wants_more(text: str) -> bool:
    """A purpose or a quality that no list can be sorted by. "Best camera under 50000" is about cameras, "phone with the best camera" is not."""
    t = _fix(text)
    m = _PURPOSE.search(t)
    return bool(m) and not (re.search(r"\b(?:camera|mic)$", m[0], re.I) and len({_stem(g[0].casefold()) for g in _GOODS.finditer(t)}) == 1)


def _bare(text: str) -> bool:
    """"Laptops under 60000" is a wish, too. "Phones under 10000 are bad" is not."""
    t = _fix(text)
    end = max((m.end() for m in LIMIT.finditer(t)), default=0)
    return bool(end) and len(t.split()) < 10 and not re.sub(r"[^\w]+", "", _FILL.sub(" ", _SHOP.sub(" ", t[end:])))


def _parsed(text: str) -> dict:
    t = _fix(text)
    lo, hi = _limits(t)
    m = _COUNT.search(t)
    n = (m["a"] or m["b"]).lower() if m else ""
    by = "value" if _VALUE.search(t) else "rating" if _RATED.search(t) else "specs" if _SPECS.search(t) else "price" if _CHEAP.search(t) else ""
    rest = re.sub(r"\b(?:between|from)\s+\S+\s*(?:k|thousand|lakh)?\s*(?:and|to|-)\s*\S+\s*(?:k|thousand|lakh)?", " ", t, flags=re.I) if lo and hi else t
    for rx in (LIMIT, _COUNT, _VALUE, _RATED, _SPECS, _CHEAP, _SHOP):
        rest = rx.sub(" ", rest)
    must = [" ".join(x.lower().split()) for x in _SPEC.findall(rest)]
    rest = " ".join(_FILL.sub(" ", _SPEC.sub(" ", rest)).split()).casefold()
    shops = list(dict.fromkeys(re.split(r"\.", x.lower())[0] for x in _SHOP.findall(t)))
    return {"min": lo, "max": hi, "n": max(1, min(15, _WORDS.get(n) or int(n))) if n else 0, "by": by, "shops": shops, "must": must, "thing": rest}


def read(text: str, had: dict | None = None) -> dict | None:
    """{thing, n, min, max, by, shops, must}, or None. had: the list before, for a message that only changes it."""
    if len(text) > 200 or "\n" in text.strip() or _NOT.search(_HARD.sub(" ", text)) or price_in_shops(text):
        return None
    who = _WHO.search(text)
    text = _WHO.sub(" ", text)
    text = _KIN.sub(" ", text)  # for whom it is changes nothing in a shop's list
    lasts, hard = _LASTS.search(text), _HARD.search(text) if laptop(text) else None
    text = _LASTS.sub(" ", text)
    use = hard or _USE.search(text) if laptop(text) else None  # "best laptop for college under 60000" went to old blogs, with prices of last year
    if use:
        text = text[:use.start()] + " " + text[use.end():]
        x = {**_parsed(text), "use": re.sub(r"^(?:study|studying|students?)$", "studies", " ".join((use["a"] or use["b"]).lower().split()))}
        x["by"] = x["by"] or ("specs" if hard else "everyday")
        x["hard"] = bool(hard)
    else:
        x = _parsed(text)
    if lasts:
        x["by"] = x["by"] or "battery"
    goods = _GOODS.search(x["thing"])
    if goods and not _NO_GOODS.search(x["thing"]) and (_ASKS.search(text) or x["max"] and _bare(text)) and (x["n"] or x["max"] or x["by"] or x["shops"] or x["must"]) and not _wants_more(text):
        rest = " ".join((x["thing"][:goods.start()] + " " + x["thing"][goods.end():]).split())
        if len(rest.split()) > 4:
            return None
        return {**x, "thing": f"{rest} {goods[0]}{' ' + who[0].lower() if who else ''}".strip(), "n": x["n"] or 5}
    if not had or len(text.split()) > 14 or _PURPOSE.search(_fix(text)):
        return None
    if who:
        return {**had, "thing": f"{_WHO.sub('', had['thing']).strip()} {who[0].lower()}", **{k: v for k, v in x.items() if v and k != "thing"}} if not x["thing"] and not laptop(had["thing"]) else None
    if not x["thing"]:
        if not (x["max"] or x["min"] or x["n"] or x["shops"] or x["by"] or x["must"]) or buys.wish(text) and not re.search(r"\b(?:first|sort(?:ed)?|list|top|all)\b", text, re.I):
            return None
        by = x["by"] or ("specs" if had["by"] == "value" and x["max"] else had["by"])
        return {**had, "min": x["min"] or (had["min"] if not x["max"] or x["max"] > had["min"] else 0), "max": x["max"] or had["max"], "n": x["n"] or had["n"], "by": by, "shops": x["shops"] or had["shops"], "must": [*dict.fromkeys([*had["must"], *x["must"]])]}
    words = x["thing"].split()
    if len(words) < 4 and all(w in _BRANDS for w in words):  # "what about dell"
        kind = _GOODS.search(had["thing"])
        return {**had, "thing": f"{x['thing']} {kind[0] if kind else had['thing']}", "max": x["max"] or had["max"], "min": x["min"] or had["min"], "n": x["n"] or had["n"], "by": x["by"] or had["by"], "shops": x["shops"] or had["shops"], "must": x["must"] or had["must"]}
    return None


# ---- gifts: no shop has a shelf for them, and "gift for sister" is what sellers write in the names
_SIDE = {"mother": "f", "mom": "f", "mum": "f", "mummy": "f", "amma": "f", "sister": "f", "wife": "f", "daughter": "f", "girlfriend": "f", "aunt": "f", "aunty": "f", "grandmother": "f", "grandma": "f",
         "father": "m", "dad": "m", "papa": "m", "nanna": "m", "brother": "m", "husband": "m", "son": "m", "boyfriend": "m", "uncle": "m", "grandfather": "m", "grandpa": "m", "friend": "", "boss": "", "teacher": "", "parents": "", "colleague": "", "couple": "", "kids": "", "kid": ""}
_FOR_WHOM = re.compile(rf"\bfor\s+(?:(?:my|our|a|an|the|his|her)\s+)?(?:(?:old|elderly|little|younger|elder|best|new|newly married|\d{{1,2}}[- ]years?[- ]old)\s+)*(?P<who>{'|'.join(_SIDE)})\b(?:['’]s)?", re.I)
_GIFTS = re.compile(r"\b(?:gifts?|presents?|gifting)\b(?!\s*(?:cards?|vouchers?|wrap\w*|shops?|tax|deed|city))", re.I)
_OCCASION = re.compile(r"\b(birthday|anniversary|wedding|rakhi|raksha bandhan|diwali|christmas|valentine|farewell|house ?warming|graduation|new year)\b", re.I)
_REAL = re.compile(r"\b(?:real|actual)\s+(?:ones?|products?|things|items|gifts?)\b|\b(?:with|the)\s+(?:links?|prices?)\b|\b(?:show|find|get)\s+(?:me\s+)?(?:them|these|some)\b", re.I)
_NO_GIFT = re.compile(r"\b(?:gift\s+(?:wrap\w*|bags?|box(?:es)?\s+(?:empty|for packing)|tags?|ribbons?|cards?|vouchers?|packing|paper)|wrapping|greeting cards?|e-?gift|return gifts?|pack of (?:1\d|[2-9]\d))\b", re.I)
GIFT_TRY = "Show real ones from Amazon and Flipkart"


def gift_wish(text: str) -> dict | None:
    """"Gift ideas for my sister under 1000"."""
    if len(text) > 200 or not _GIFTS.search(text) or not (m := _FOR_WHOM.search(text)) or re.search(r"\b(?:write|draft|message|card|poem|remind|add|track|wrote|gave|got|bought|sent|liked|loved)\b", text, re.I):
        return None
    t = _fix(text)
    lo, hi = _limits(t)
    n = _COUNT.search(t)
    n = (n["a"] or n["b"]).lower() if n else ""
    day = _OCCASION.search(t)
    shops = list(dict.fromkeys(re.split(r"\.", s.lower())[0] for s in _SHOP.findall(t)))
    return {"min": lo, "max": hi, "n": max(3, min(15, _WORDS.get(n) or int(n))) if n else 6, "by": "price" if _CHEAP.search(t) else "rating", "shops": shops, "must": [], "gift": m["who"].lower(), "thing": f"{day[0].lower() + ' ' if day else ''}gift for {m['who'].lower()}"}


def gift(text: str, before: list[dict]) -> dict | None:
    """The same when a shop is meant: it is named here, or in the message after the ideas ("only from amazon"). Ideas alone come from the model, at once."""
    if x := gift_wish(text):
        return x if x["shops"] or _REAL.search(text) else None
    if not before or before[-1]["meta"].get("shop") or len(text.split()) > 9 or not (_SHOP.search(text) or _REAL.search(text)):
        return None
    if re.sub(r"[^\w]+", "", _FILL.sub(" ", _REAL.sub(" ", _SHOP.sub(" ", LIMIT.sub(" ", _fix(text)))))):
        return None
    last = next((m["content"] for m in reversed(before) if m["role"] == "user" and gift_wish(m["content"])), "")
    if not last or last not in [m["content"] for m in before[-4:]]:
        return None
    x, (lo, hi) = gift_wish(last), _limits(_fix(text))
    return {**x, "min": lo or x["min"], "max": hi or x["max"], "shops": list(dict.fromkeys(re.split(r"\.", s.lower())[0] for s in _SHOP.findall(text))) or x["shops"]}


def is_gift(name: str, full: str, x: dict) -> bool:
    """A gift, and none that says it is for somebody else. Wrapping paper is no gift."""
    where = f"{name} {full}"
    if not re.search(r"\b(?:gifts?|gifting|presents?|hampers?)\b", where, re.I) or _NO_GIFT.search(name):
        return False
    who = {w.lower() for w in re.findall(rf"\b(?:{'|'.join(_SIDE)})\b", name, re.I)}
    side = _SIDE[x["gift"]]
    return not who or x["gift"] in who or not side or side in {_SIDE[w] for w in who}


def mixed(rows: list[dict], n: int, limit: int = 0) -> list[dict]:
    """Two mugs at most: a list of six of the same is no choice. And who says "under 2000" does not mean a keyring for 195."""
    kinds, out, rest = {}, [], []
    rows = sorted(rows, key=lambda r: r["cost"] < limit * .25)
    for r in rows:
        k = next(iter(re.findall(r"\b(mugs?|cups?|bottles?|tumblers?|lamps?|frames?|candles?|bracelets?|necklaces?|pendants?|earrings?|jewell?ery|keychains?|key ?rings?|watch(?:es)?|perfumes?|chocolates?|teddy|soft toys?|diar(?:y|ies)|notebooks?|planners?|pens?|cushions?|pillows?|bags?|purses?|wallets?|plants?|skincare|makeup|clocks?|statues?|showpieces?|hampers?|plaques?|trophy|blankets?)\b", r["title"], re.I)), r["title"].split()[0]).lower().rstrip("s")
        kinds[k] = kinds.get(k, 0) + 1
        (out if kinds[k] <= 2 else rest).append(r)
    return [*out, *rest][:max(n, 0)]


def so_far(before: list[dict]) -> dict | None:
    """The list that the last answer was about, or that the user was asking for in the last messages. After a question about the news, "top 5" is not about laptops any more."""
    if not before:
        return None
    if had := before[-1]["meta"].get("shop"):
        return had
    x = None
    for m in before[-8:]:
        if m["role"] == "user":
            x = read(m["content"], x) or (x if buys.wish(m["content"]) else None)
    return x


def vague(text: str) -> bool:
    """"Top 10 best under 2 lakhs", with nothing before it: of what? The web answered with motorcycles."""
    if len(text.split()) > 10 or _NOT.search(text):
        return False
    x = _parsed(text)
    return not x["thing"] and bool(x["max"]) and _ASKS.search(text) is not None


def rupees(n: float) -> str:
    s = f"{int(n)}"
    return "₹" + (re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", s[:-3]) + "," + s[-3:] if len(s) > 3 else s)


def called(x: dict) -> str:
    """"ROG Strix laptops under ₹2,00,000 with 16gb ram"."""
    if x.get("gift"):
        return f"{x['thing'].replace('gift for ', 'gifts for your ')}" + (f" between {rupees(x['min'])} and {rupees(x['max'])}" if x["min"] and x["max"] else f" under {rupees(x['max'])}" if x["max"] else f" over {rupees(x['min'])}" if x["min"] else "")
    thing = " ".join(w.upper() if w in ("rog", "tuf", "hp", "msi", "loq", "lg", "jbl", "tcl", "tv", "ssd", "ac") else w.capitalize() if w in _BRANDS else w for w in _WHO.sub("", x["thing"]).split())
    who = _WHO.search(x["thing"])
    thing = {"mouse": "mice"}.get(thing, thing if re.search(r"(?:s|mice|buds)$", thing) else re.sub(r"\bmouse$", "mice", thing) if thing.endswith("mouse") else thing + ("es" if thing.endswith("ch") else "s"))
    return thing + (f" {who[0]}" if who else "") + (f" for {x['use']}" if x.get("use") else "") + (f" with {' and '.join(x['must'])}" if x["must"] else "") + (f" between {rupees(x['min'])} and {rupees(x['max'])}" if x["min"] and x["max"] else f" under {rupees(x['max'])}" if x["max"] else f" over {rupees(x['min'])}" if x["min"] else "")


def whole(x: dict) -> str:
    """The wish as one sentence, for a search on the web when no shop lets us in."""
    return f"top {x['n']} best {' '.join(x['must'])} {x['thing']}{f' for {x["use"]}' if x.get('use') else ''}".replace("  ", " ") + (f" under {x['max']}" if x["max"] else "")


def words(x: dict) -> str:
    """What is typed into the shop. "Laptop" alone gives office laptops, and editing videos needs a graphics chip."""
    thing = re.sub(rf"\b(?={_LAPTOP}\b)", "gaming ", x["thing"], count=1, flags=re.I) if x.get("hard") and not re.search(r"\bgaming\b|macbook", x["thing"], re.I) else x["thing"]
    return " ".join([thing, *x["must"]])


def address(url: str, shop: str, x: dict, page: int = 1) -> str:
    """The shop's own price filter, so that its list is not full of what costs too much."""
    if shop == "amazon" and (x["max"] or x["min"]):
        url += f"&low-price={x['min'] or ''}&high-price={x['max'] or ''}"
    if shop == "flipkart" and (x["max"] or x["min"]):
        url += f"&p%5B%5D=facets.price_range.from%3D{x['min'] or 'Min'}&p%5B%5D=facets.price_range.to%3D{x['max'] or 'Max'}"
    return url + (f"&page={page}" if page > 1 else "")


# ---- what a product is
_GPU = re.compile(r"\b(RTX|GTX)[\s-]*(\d{4})\s*-?\s*(ti)?\b", re.I)
_CPU = re.compile(r"\b(?:(?:core\s+)?ultra\s+[579]\s*-?\s*\d{3}\w{0,2}|(?:core\s+)?i[3579][\s-]*(?:\d{1,2}th\s+gen\s+)?\d{4,5}\w{0,2}|core\s+[3579]\s+\d{3}\w{0,2}|ryzen\s+(?:ai\s+)?(?:max\s+)?[3579]\s+(?:(?:\d{1,2}|octa|hexa|deca|quad)[\s-]core\s+)?\d{3,4}\w{0,2}|ryzen\s+r?[3579]\s+\d{3,4}\w{0,2}|ryzen\s+[3579]|(?:core\s+)?i[3579]|(?:core\s+)?ultra\s+[579]|m[1-5](?:\s+(?:pro|max))?(?=\s+chip|\b.{0,20}\bmac))\b", re.I)
_CHIP = {"5090": 235, "5080": 205, "5070ti": 170, "5070": 130, "5060": 118, "5050": 92, "4090": 210, "4080": 180, "4070": 118, "4060": 100, "4050": 78, "3080ti": 140, "3080": 125, "3070ti": 115, "3070": 105, "3060": 80, "3050ti": 55, "3050": 50, "2050": 38, "1650": 33}  # how laptops with them compare, roughly


def specs(text: str) -> dict:
    """Graphics, processor, memory and storage of a laptop, as the shop prints them."""
    t = re.sub(r"\s+", " ", text)
    out = {}
    if m := _GPU.search(t):
        out["gpu"] = f"{m[1].upper()} {m[2]}{' Ti' if m[3] else ''}"
    if m := max(_CPU.finditer(t), key=lambda m: len(re.findall(r"\d", m[0])), default=None):
        c = re.sub(r"\s*\b(?:\d{1,2}|octa|hexa|deca|quad)[\s-]core\b|\s*\b\d{1,2}th\s+gen\b", "", re.sub(r"^core\s+(?=i\d|ultra)", "", m[0], flags=re.I), flags=re.I)
        c = re.sub(r"^(i[3579])[\s-]+(?=\d)", r"\1-", c, flags=re.I)
        out["cpu"] = " ".join(w if re.match(r"i\d", w) else w.upper() if re.search(r"\d", w) or w.lower() == "ai" else w.capitalize() for w in (c[:1].lower() + c[1:] if re.match(r"i\d", c, re.I) else c).split())
    ram = re.search(r"\b(\d{1,3}) ?GB(?= ?(?:LP)?DDR| ?RAM|[ /:,(]+(?:\d+ ?(?:GB|TB)))(?! ?DDR\d ?(?:graphics|vram))", re.sub(r"\b\d{1,2} ?GB[ -]*(?=RTX|GTX|GDDR|VRAM|Graphics|NVIDIA)|(?<=\d{4})[ -]*\d{1,2} ?GB\b(?! ?RAM)", " ", t, flags=re.I), re.I)
    if ram and int(ram[1]) in (4, 8, 12, 16, 18, 24, 32, 36, 48, 64, 96, 128):
        out["ram"] = int(ram[1])
    if m := re.search(r"\b(\d{1,4}) ?(TB|GB)(?= ?(?:PCIe|NVMe|M\.2|Gen ?\d|\d\.\d|[ ])* ?SSD)", t, re.I) or re.search(r"\b\d{1,3} ?GB[ /:,]+(?:RAM[ /:,]+)?(\d{1,4}) ?(TB|GB)\b", t, re.I):
        out["ssd"] = f"{m[1]} {m[2].upper()}"
    return out


def power(s: dict) -> float:
    """One figure for what is inside. The graphics chip counts most, as it does for the price."""
    gpu = _CHIP.get(re.sub(r"\D*(\d{4})\s*(ti)?.*", lambda m: m[1] + (m[2] or "").lower(), s.get("gpu", ""), flags=re.I), 12)
    c = s.get("cpu", "").lower()
    tier = next((int(m[1]) for m in [re.search(r"(?:i|ultra |core |ryzen (?:ai )?(?:max )?)([3579])\b", c)] if m), 5 if c.startswith("m") else 0)
    return gpu + {9: 30, 7: 24, 5: 18, 3: 9}.get(tier, 4) + (14 if s.get("ram", 0) >= 32 else 10 if s.get("ram", 0) >= 24 else 7 if s.get("ram", 0) >= 16 else 2) + (5 if "TB" in s.get("ssd", "") else 0)


def everyday(s: dict) -> float:
    """What counts for studies, office work and coding: processor and its age, memory, storage. A graphics chip makes a laptop heavy and empties its battery, so it gives nothing here."""
    c = s.get("cpu", "").lower()
    tier = next((int(m[1]) for m in [re.search(r"(?:i|ultra |core |ryzen (?:ai )?(?:max )?)([3579])\b", c)] if m), 7 if c.startswith("m") else 0)
    old = 0
    if m := re.search(r"i\d-(\d{4,5})", c):
        old = 13 - int(m[1][:2] if len(m[1]) == 5 or m[1][0] == "1" else m[1][0])
    elif m := re.search(r"ryzen \d (\d)\d(\d)\d", c):  # from 7000 on the third figure tells the design: a 7520U is one of 2019
        old = {"2": 5, "3": 2}.get(m[2], 0) if m[1] in "789" else 4 if m[0].endswith(("5500", "5700")) else 7 - int(m[1])
    elif not re.search(r"\d{3}|^m\d", c):  # "Core i5", and not which one: mostly an old one
        old = 4
    ram = s.get("ram", 0)
    return {9: 27, 7: 24, 5: 18, 3: 9}.get(tier, 2) - 2.5 * max(0, old) + (18 if ram >= 24 else 16 if ram >= 16 else 9 if ram >= 12 else 4 if ram >= 8 else -6) + (5 if "TB" in s.get("ssd", "") else 3 if s.get("ssd", "").startswith("512") else 0)


def laptop(thing: str) -> bool:
    return _LAP.search(thing) is not None


_FOR_IT = re.compile(r"\b(?:cases?|covers?|straps?|chargers?|cables?|adapters?)\s+(?:cover\s+)?(?:for|compatible)\b|\b(?:airpods?|earbuds?|buds|watch|phone|headphones?|tablet)\s+(?:pro\s+)?(?:cases?|covers?|straps?)\b", re.I)  # "Silicone case for airpods" is not earbuds. "Earbuds with charging case" are
_stem = lambda w: re.sub(r"(?:es|s)$", "", w) if len(w) > 3 else w


_KINDS = [{"earbud", "earphone", "headphone", "headset", "airpod", "neckband", "bud"}, {"phone", "mobile", "smartphone", "iphone"}, {"tv", "television"}, {"watch", "watche", "smartwatch", "smartwatche"}, {"shoe", "sneaker", "sandal", "slipper"}, {"fridge", "refrigerator"},
          {"mouse", "mice"}, {"mic", "microphone"}, {"tablet", "ipad"}, {"bag", "backpack"}, {"mixer", "grinder", "juicer", "blender"}, {"oven", "microwave"}, {"trimmer", "shaver"}, {"table", "desk"}, {"stove", "cooktop"}]
_PARTS = {"mic", "microphone", "mobile", "phone", "camera", "speaker", "fan", "cable", "charger", "tv", "laptop", "bottle", "bag", "table", "desk", "cooler", "lamp", "watch", "keyboard", "tablet", "iron"}  # also named as a part, or as what a thing is used with
_SORTS = {"gaming", "office", "study", "room", "electric", "laptop", "phone", "mobile", "tablet", "monitor", "tv", "mic", "bike", "smart"}


def other_kind(name: str, where: str, thing: str) -> bool:
    """Does this name say that it is something else? "Samsung Galaxy M17 5G" does not say that it is a phone, and "Z40 Pro, 100Hr" not that it is earbuds: a shop that was asked for them shows them all the same."""
    kind = _GOODS.search(thing)
    if not kind:
        return False
    head = _stem(kind[0].casefold().split()[-1])
    same = next((k for k in _KINDS if head in k), {head})
    if any(re.search(rf"(?<!\w){w}|{w}s?\b", where) for w in same):
        return False
    return bool({_stem(m[0].casefold().split()[-1]) for m in _GOODS.finditer(name)} - same - _PARTS)


def fits(name: str, full: str, url: str, x: dict) -> bool:
    """Is this one of the things that were asked for? The shops mix in others: under "rog strix laptop", Amazon shows Lenovo and HP."""
    if x.get("gift"):
        return is_gift(name, f"{full} {url.split('?')[0]}".replace("-", " "), x)
    slug = re.sub(r"[-_/%]+", " ", re.sub(r"^https?://[^/]+|/(?:p|dp|ref)[/=].*$|\?.*$", " ", url))
    kind, where = laptop(x["thing"]), f"{name} {full} {slug}".casefold()
    if re.search(r"\b(?:renewed|refurbished|pre-?owned|second[- ]hand)\b", where):  # nobody asked for a used one: such a question goes another way
        return False
    if not kind and x["max"] != 0 and x["max"] >= 5000 and re.search(r"\b(?:phone|mobile|smartphone)s?\b", x["thing"]) and not re.search(r"keypad|feature|flip|stand|holder|cover|case|charger", x["thing"]) and re.search(r"\bkeypad\b|\bfeature phone|\b\d{1,3} MB (?:RAM|ROM)\b", where, re.I):
        return False  # a phone with keys for 1,700, under "best phone under 20000"
    if kind:
        s = specs(where)
        if not (s.get("ram") and (s.get("cpu") or s.get("ssd"))) and not re.search(r"\b(?:laptop|macbook|notebook|chromebook)\b", where) or re.search(r"\b(?:backpack|sleeve|cooling pad|skin|adapter for|charger for|battery for|compatible)\b", name, re.I):
            return False
        if s.get("ram", 16) < 6 and "chromebook" in where and "chromebook" not in x["thing"]:
            return False
    elif _FOR_IT.search(name) and not _FOR_IT.search(x["thing"]) and not re.search(r"\b(?:cases?|covers?|straps?|chargers?|cables?|adapters?)\b", x["thing"], re.I):
        return False
    elif {w.casefold().rstrip("s") for w in _EXTRAS.findall(name)} - {w.casefold().rstrip("s") for w in _EXTRAS.findall(x["thing"])} - {"adapter", "cable", "charger", "strap", "case"}:
        return False
    words = [w for w in re.findall(r"[\w+]+", x["thing"].casefold()) if w != "for" and not (kind and re.fullmatch(_LAPTOP, w) and w[:4] != "macb")]
    if not kind:
        if other_kind(name, where, x["thing"]):
            return False
        goods = _GOODS.search(x["thing"])
        words = [w for w in words if not goods or w not in goods[0].casefold().split() or w in _SORTS and " " in goods[0]]  # "phone" counts in "phone stand". Alone it threw out each Samsung that does not call itself a phone
        if re.search(r"\b(?:earbuds?|earphones?|headphones?|headsets?|airpods?|neckbands?)\b", x["thing"]) and not re.search(r"\b(?:wired|with wire|aux|3\.5 ?mm)\b", where):  # "boAt Airdopes 219" is what 52,000 people rated, and does not say that it has no wire
            words = [w for w in words if w not in ("wireless", "bluetooth", "tws", "true")]
    has = lambda w: re.search(rf"(?<!\w){re.escape(_stem(w))}", where) is not None or (w == "gaming" and _GPU.search(where) is not None) or (w in ("mouse", "mice") and re.search(r"\bmouse|\bmice", where) is not None)
    return all(map(has, words)) and all(_has_spec(m, where) for m in x["must"])


def _has_spec(m: str, where: str) -> bool:
    flat = lambda s: re.sub(r"[\s-]+", "", s)
    if g := re.match(r"(\d+)\s?gb(?:\s?ram)?$", m):
        s = specs(where)
        return s["ram"] == int(g[1]) if "ram" in s else flat(m).removesuffix("ram") in flat(where)
    return re.search(rf"(?<!\d){re.escape(flat(m))}(?!\d{'|ti' if re.search(r'x\d{4}$', flat(m)) else ''})", flat(where)) is not None


def item(name: str, price: str, cost: float, stars: float, many: int, url: str, site: str, full: str, more: str, x: dict) -> dict:
    slug = re.sub(r"[-_/%]+", " ", re.sub(r"^https?://[^/]+", " ", url.split("/p/")[0].split("/dp/")[0]))
    name = unicodedata.normalize("NFKC", name)  # sellers write "𝗗𝗲𝗹𝗹" in letters made for formulas
    s = specs(f"{name} {more} {full} {slug}") if laptop(x["thing"]) else {}
    if not s and (m := re.match(r"(\w{0,3}\d\w{0,2})(?:, |$)", more)):  # "Nothing Phone (4b)"
        name, more = f"{name} ({m[1]})", more[m.end():]
    if not s.get("gpu") and s and (m := _GPU.search(slug)):
        s["gpu"] = f"{m[1].upper()} {m[2]}{' Ti' if m[3] else ''}"
    name = re.sub(r"\s*\S*\s*(?:\.{3}|…)$", "", name) if len(name) > 30 else name  # the shop cut it in the middle of a word
    title = " ".join(re.sub(r"\s*\((?:Latest|\d{4})\)|\bwith Office.*$|\bSmart ?choice\b,?", " ", re.split(r"\s+(?:AMD Ryzen|Intel Core|Intel|AMD|Apple M\d)\b|,", name)[0] if s else name, flags=re.I).split()).strip(" ,-") or name
    inside = " / ".join(v for v in (s.get("cpu"), s.get("gpu"), f"{s['ram']} GB" if s.get("ram") else "", s.get("ssd")) if v)
    return {"title": title[:70], "name": f"{title[:60]} ({', '.join(v for v in (s.get('gpu'), s.get('cpu')) if v)})" if s.get("gpu") or s.get("cpu") else title[:80], "price": price, "cost": cost, "stars": stars, "many": many, "url": clean(url), "site": site, "size": "", "spec": s, "inside": inside,
            "has": inside or re.sub(r"(?:[\s,&-]|\b(?:for|with|and|of|to|in|the|a|by))+$", "", more[:80] if len(more) <= 80 else more[:80].rsplit(" ", 1)[0], flags=re.I), "fig": {k: v for k, v in (("ram", s.get("ram")), ("storage", int(s["ssd"].split()[0]) * (1024 if "TB" in s["ssd"] else 1) if s.get("ssd") else 0)) if v} or buys.figures(full)}


def clean(url: str) -> str:
    """The address of the product without what the shop hangs on it to follow people around."""
    if m := re.match(r"(https?://[^/]*amazon\.[^/]+)/.*?/?dp/(\w{10})", url):
        return f"{m[1]}/dp/{m[2]}"
    if m := re.match(r"(https?://[^/]*flipkart\.com/[^?]+/p/\w+)(?:\?(?:.*&)?(pid=\w+))?", url):
        return m[1] + (f"?{m[2]}" if m[2] else "")
    return url


def merged(rows: list[dict]) -> list[dict]:
    """The same thing in both shops, or twice in one, is one line with the lower price."""
    out: dict = {}
    for r in sorted(rows, key=lambda r: r["cost"]):
        s = r["spec"]
        key = (re.sub(r"\W+", "", re.sub(r"\b(?:asus|gaming|laptop|20\d\d|the)\b", "", r["title"].casefold())), s.get("gpu"), re.sub(r"\D", "", s.get("cpu", "")), s.get("ram"), s.get("ssd")) if s.get("gpu") else re.sub(r"[\W_]+", "", f"{r['title']}{r['inside'] or r['has']}".casefold())[:60]
        old = out.get(key)
        if not old:
            out[key] = r
            continue
        if old["site"] != r["site"] and not old.get("also"):
            old["also"] = f"{r['price']} on {r['site']}" if r["cost"] != old["cost"] else f"the same on {r['site']}"
        if r["many"] > old["many"]:
            old["stars"], old["many"] = r["stars"], r["many"]
    seen, rest = set(), []
    for r in out.values():  # one phone in two colours: the same name, price and buyers
        same = (r["title"].casefold(), r["cost"], r["many"], r["site"])
        if not r["many"] or r["spec"] or same not in seen:
            rest.append(r)
        seen.add(same)
    return rest


def ranked(rows: list[dict], by: str, n: int = 5) -> list[dict]:
    """by: rating, price, specs or value. 4.6 from 60 buyers is less certain than 4.3 from 20,000."""
    known = [r for r in rows if r["many"]]
    usual = sum(r["stars"] for r in known) / len(known) if known else 4
    weight = min(500, max(30, sorted(r["many"] for r in known)[len(known) // 2])) if known else 50
    for r in rows:
        r["score"] = round((r["stars"] * r["many"] + (usual - .3) * weight) / (r["many"] + weight), 3)
        r["power"] = power(r["spec"]) if r["spec"] else 0
    if by == "rating":
        enough = [r for r in rows if r["many"] >= 50]
        rows = enough if len(enough) >= n else rows
        return sorted(rows, key=lambda r: (r["many"] < 5, -r["score"], r["cost"]))  # what nobody rated comes last, but is not kept quiet
    order = {"battery": lambda r: (-(r["fig"].get("battery", 0) // 500), -r["score"], r["cost"]), "everyday": lambda r: (-everyday(r["spec"]) - 10 * r["score"] if r["spec"] else 0, r["cost"]), "price": lambda r: (r["cost"], -r["score"]), "specs": lambda r: (-r["power"], r["cost"]), "value": lambda r: -r["power"] / r["cost"] ** .8}
    return sorted(rows, key=order.get(by, lambda r: (-r["score"], r["cost"])))


def table(rows: list[dict], first: int = 1) -> str:
    kind = any(r["inside"] for r in rows)
    out = [f"| # | Name | {'Processor / graphics / RAM / storage' if kind else 'Details'} | Price | Rating |", "|---|---|---|---|---|"]
    for i, r in enumerate(rows, first):
        cell = lambda s: re.sub(r"\s*\|\s*", ", ", s)
        out.append(f"| {i} | [{cell(r['title']).replace('[', '(').replace(']', ')')}]({r['url']}) | {cell(r['inside'] or r['has']) or '–'} | {r['price']} on {r['site']}{', ' + r['also'] if r.get('also') else ''} | {f'{r['stars']:.1f} ({r['many']:,})' if r['many'] else 'none yet'} |")
    return "\n".join(out)


def sorted_again(x: dict, rows: list[dict], sites: str) -> str:
    """"Cheapest first", after a list: the same things in another order, without looking again."""
    rows = rows if x["by"] == "everyday" else ranked(rows, x["by"] or "rating", 1) if x["by"] != "rating" else sorted(ranked(rows, "price"), key=lambda r: (not r["many"], -r["score"]))
    how = {"price": "Cheapest first", "specs": "Strongest first", "value": "Most for the price first", "battery": "Biggest battery first", "everyday": f"What I would take for {x.get('use') or 'every day'} first"}.get(x["by"], "Best rated first")
    return f"{how}, the same list as above:\n\n{table(rows[:x['n']])}"


def written(x: dict, by: str, mine: list[dict], above: list[dict], others: list[dict], seen: int, sites: str, shut: list[str] = ()) -> str:
    """The answer. mine: what was asked for. above: the nearest over the limit. others: the same kind of thing from other makers, if there are too few."""
    out, what = [], called(x)
    if mine:
        t = mine[0]
        head = {"price": f"The cheapest is the **{t['name']}** at {t['price']}.", "specs": f"The strongest inside is the **{t['name']}** at {t['price']}.", "battery": f"A big battery and good ratings: the **{t['name']}** at {t['price']}, with {t['fig'].get('battery', 0):,} mAh.", "value": f"The **{t['name']}** at {t['price']} gives the most for its price.", "everyday": f"For {x.get('use') or 'everyday use'} I would take the **{t['name']}** at {t['price']}."}.get(by, f"Buyers rate the **{t['name']}** best: {t['stars']:.1f} stars from {t['many']:,} buyers, {t['price']}." if t["many"] else "Buyers have not rated these yet.")
        out.append(head if len(mine) > 1 else f"The only one is the **{t['name']}** at {t['price']} on {t['site']}.")
    if x["by"] == "battery" and by != "battery":
        out.append("The shops' lists say how big the battery is only for a few of them, so this goes by what buyers think. Ask me which one has the best battery, and I will open their pages.")
    if x.get("hard") and mine and any(r["spec"].get("gpu") for r in mine):
        out.append(f"I looked among laptops with a graphics chip of their own, because {x['use']} uses it.")
    if len(mine) < x["n"]:
        out.append(f"You asked for {x['n']}, but the lists of {sites} show {'only ' + str(len(mine)) if mine else 'no'} {re.sub(r"s(?= (?:under|over|between|with)|$)", "", what, count=1) if len(mine) == 1 else what} right now.")
    if mine:
        out.append(table(mine))
    if above:
        out.append(f"**Just over your limit**\n\n{table(above)}")
    if others:
        out.append(f"**Other {'laptops' if laptop(x['thing']) else 'ones'} {called({**x, 'thing': 'x', 'must': []})[2:].strip() or 'like it'}, {'strongest first' if by in ('specs', 'value', 'everyday') else 'best rated first' if by != 'price' else 'cheapest first'}**\n\n{table(others, len(mine) + 1)}")
    how = {"battery": "The order goes by the size of the battery, and by stars where it is about the same. Rows without a figure in the shop's list come last.", "everyday": "The order goes by processor and its age, RAM, storage and buyers' stars, in my own rough ranking and not a test. The lists do not say how heavy a laptop is or how long its battery lasts: look at that on the product page.", "specs": "The order goes by graphics chip, processor, RAM and storage, in my own rough ranking and not a test.", "value": "The order weighs graphics chip, processor, RAM and storage against the price, in my own rough ranking and not a test.", "price": "The order goes by price."}.get(by, "The order goes by stars, and counts them more the more buyers gave them.")
    if shut and mine:
        out.append(f"{' and '.join(shut)} did not show {'its list' if len(shut) == 1 else 'their lists'} just now. Ask again later to have {'it' if len(shut) == 1 else 'them'} in as well.")
    out.append(f"{how} Prices and ratings are from the lists of {sites} just now ({seen} looked at); bank offers can lower them.")
    return "\n\n".join(out)
