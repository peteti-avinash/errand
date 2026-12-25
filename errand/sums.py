"""Units, loans and BMI, worked out here. A model knows the formula and then writes down a wrong number: 23.4 for a BMI of 24.2, a loan off by fifty rupees."""
import math
import re

from . import files
from .money import _SIGN, _TIMES, _code, written

# name shown (one, many), what people write, size in the base unit of its kind
_UNITS: list[tuple[str, str, str, str, float]] = [
    ("length", "millimetre", "mm", r"mm|milli ?met(?:er|re)s?", .001), ("length", "centimetre", "cm", r"cms?|centi ?met(?:er|re)s?", .01), ("length", "metre", "m", r"m|mtrs?|met(?:er|re)s?", 1),
    ("length", "kilometre", "km", r"kms?|kilo ?met(?:er|re)s?", 1000), ("length", "inch", "inches", r"in|inch(?:es)?|\"|”|''", .0254), ("length", "foot", "feet", r"ft|feet|foot|feets|'|’|′", .3048),
    ("length", "yard", "yards", r"yards?|yds?", .9144), ("length", "mile", "miles", r"miles?|mi", 1609.344), ("length", "nautical mile", "nautical miles", r"nautical miles?|nmi", 1852),
    ("weight", "milligram", "mg", r"mg|milli ?grams?", .001), ("weight", "gram", "g", r"g|gm|gms|grams?|grammes?", 1), ("weight", "kilogram", "kg", r"kgs?|kilos?|kilo ?grams?", 1000), ("weight", "tonne", "tonnes", r"tons?|tonnes?|metric tons?", 1e6),
    ("weight", "quintal", "quintals", r"quintals?", 1e5), ("weight", "ounce", "oz", r"oz|ounces?", 28.349523125), ("weight", "pound", "pounds", r"lbs?|pounds?", 453.59237), ("weight", "stone", "stone", r"stones?", 6350.29318), ("weight", "tola", "tola", r"tolas?", 11.6638038),
    ("volume", "millilitre", "ml", r"ml|milli ?lit(?:er|re)s?", .001), ("volume", "litre", "litres", r"l|lts?|ltrs?|lit(?:er|re)s?", 1), ("volume", "US gallon", "US gallons", r"(?:us )?gallons?|gal", 3.785411784), ("volume", "UK gallon", "UK gallons", r"(?:uk|imperial) gallons?", 4.54609),
    ("area", "square foot", "sq ft", r"sq\.? ?(?:ft|feet|foot)|square (?:feet|foot)|sft", .09290304), ("area", "square metre", "sq m", r"sq\.? ?(?:m|mtrs?|met(?:er|re)s?)|square met(?:er|re)s?|m2|m²", 1), ("area", "square yard", "sq yards", r"sq\.? ?(?:yds?|yards?)|square yards?|gaj", .83612736),
    ("area", "acre", "acres", r"acres?", 4046.8564224), ("area", "hectare", "hectares", r"hectares?|ha", 10000), ("area", "gunta", "guntas", r"gunt(?:a|as|ha|has)", 101.17141056), ("area", "cent of land", "cents of land", r"cents?", 40.468564224),
    ("area", "square kilometre", "sq km", r"sq\.? ?kms?|square kilomet(?:er|re)s?|km2|km²", 1e6), ("area", "square mile", "sq miles", r"sq\.? ?miles?|square miles?", 2589988.110336),
    ("speed", "km/h", "km/h", r"km/?h|kmph|kph|km/hr|km per hour|kilomet(?:er|re)s? per hour", 1 / 3.6), ("speed", "mph", "mph", r"mph|miles? per hour", .44704), ("speed", "m/s", "m/s", r"m/s|mps|met(?:er|re)s? per second", 1), ("speed", "knot", "knots", r"knots?", 1852 / 3600),
    ("time", "second", "seconds", r"secs?|seconds?", 1), ("time", "minute", "minutes", r"mins?|minutes?", 60), ("time", "hour", "hours", r"hrs?|hours?", 3600), ("time", "day", "days", r"days?", 86400), ("time", "week", "weeks", r"weeks?", 604800),
    ("number", "thousand", "thousand", r"thousands?", 1e3), ("number", "lakh", "lakh", r"lakhs?|lacs?", 1e5), ("number", "million", "million", r"millions?", 1e6), ("number", "crore", "crore", r"crores?", 1e7), ("number", "billion", "billion", r"billions?", 1e9),
    ("heat", "°C", "°C", r"°? ?c|celsius|centigrade|degrees? (?:c|celsius|centigrade)", 0), ("heat", "°F", "°F", r"°? ?f|fahrenheit|farenheit|degrees? (?:f|fahrenheit|farenheit)", 0)]
_U = "|".join(f"(?:{u[3]})" for u in _UNITS)
_N = r"(?:\d[\d,]*(?:\.\d+)?|\.\d+)"
_LEAD = r"^[^\w.\-−]*(?:(?:please|pls|hey|ok(?:ay)?|and|so|now|then|can you|could you|convert|calculate|change|tell me|check|what(?:['’]?s| is| are)|whats|how much (?:is|are)|find|the)\b[\s,:]*)*"
_AMOUNT = rf"(?P<n>-?{_N}|half an?|half|an?|one)\s*(?P<u>{_U})(?:\s*(?:and\s+|,\s*)?(?P<n2>{_N})\s*(?P<u2>{_U})?)?"
_END = r"(?:\s+(?:please|pls|hai|hain|hota hai|hote hain|exactly|approximately|roughly))*[?.!\s]*$"
_TO = re.compile(_LEAD + _AMOUNT + rf"\s*(?:\b(?:to|in|into|as|equals?|is|is how (?:many|much)|(?:mein|me|ko|lo)(?:\s+(?:kitn[aei]|enni))?)\b|=|->|→)\s*(?:how many\s+)?(?P<to>feet and inches|foot and inches|ft and in|{_U})(?!\w)" + _END, re.I)
_HOW = re.compile(_LEAD + rf"how (?:many|much)\s+(?P<to>{_U})\s+(?:(?:are|is|do|does|make|makes|there|equals?|in|you have)\s+)+{_AMOUNT}(?!\w)" + _END, re.I)
_MORE = re.compile(rf"^\W*(?:(?:and|ok|so|then|what about|how about)[\s,]+)*(?:(?:in|to|into)\s+(?P<to>feet and inches|{_U})(?!\w)|{_AMOUNT}(?!\w))" + _END, re.I)


def _unit(word: str, kind: str = "") -> tuple | None:
    w = " ".join(word.split())
    return next((u for u in _UNITS if (not kind or u[0] == kind) and re.fullmatch(u[3], w, re.I)), None)


def _aim(word: str, kind: str) -> str:
    """The unit that is asked for. "Feet and inches" is both."""
    if re.search(r" (?:and|&) ", word, re.I):
        return "both" if kind == "length" else ""
    return (_unit(word, kind) or ("", ""))[1]


def _number(t: str) -> float:
    t = t.lower().replace(",", "")
    return .5 if t.startswith("half") else 1.0 if t in ("a", "an", "one") else float(t)


def _amount(m: re.Match) -> dict | None:
    """5 feet 7 inches, 5'7, 2 hours 30 minutes, 98.6 f."""
    u = _unit(m["u"])
    if not u or u[0] == "heat" and not re.search(r"\d", m["n"]):
        return None
    n = _number(m["n"])
    q = {"kind": u[0], "v": n * u[4] if u[0] != "heat" else n if u[1] == "°C" else (n - 32) / 1.8, "said": f"{_plain(n)} {u[1] if n == 1 and u[2].endswith('s') else u[2]}".replace(" °", "°"), "unit": u[1]}
    if m["n2"]:
        less = _unit(m["u2"], u[0]) if m["u2"] else _unit("inch") if u[1] == "foot" else _unit("minutes") if u[1] == "hour" else None
        if not less or not less[4] or less[4] >= u[4]:
            return None
        n2 = _number(m["n2"])
        q["v"] += n2 * less[4]
        q["said"] += f" {_plain(n2)} {less[1] if n2 == 1 and less[2].endswith('s') else less[2]}"
    elif u[1] == "foot" and re.fullmatch(r"[4-6]\.\d\d?", m["n"]) and int(m["n"][2:]) < 12:
        q["maybe"] = [int(m["n"][0]), int(m["n"][2:])]  # "5.7 feet" is often meant as 5 feet 7 inches
    return q


# ---- loans and BMI: every number and every word has to be understood, or it is a question for the model
_TERM = re.compile(rf"(?P<y>{_N})\s*-?\s*(?:years?|yrs?|yr)\b(?:\s*(?:and\s+)?(?P<m>\d+)\s*(?:months?|mths?))?|(?P<m2>{_N})\s*-?\s*(?:months?|mths?)\b(?!\s*(?:interest|rate))", re.I)
_RATE = re.compile(rf"(?P<r>{_N})\s*(?:%|percent\b|per ?cent\b|pc\b)\s*(?P<how>(?:(?:interest|rate|roi)\s+)*(?:per month|a month|monthly|per annum|p\.? ?a\.?|per year|a year|yearly|annually)(?!\w))?", re.I)
_SUM = re.compile(rf"(?P<c>₹|\$|€|£|\b(?:rs|inr|usd|eur|gbp)\b\.?)?\s*(?P<n>{_N})\s*(?P<k>k|l|thousand|lakhs?|lacs?|crores?|cr|million)?\b\s*(?P<c2>rupees|rs|inr|dollars|usd|euros?|pounds)?", re.I)
_LOAN = re.compile(r"\b(?:emi|loan|instal?lments?|mortgage)\b", re.I)
_NOT_LENT = re.compile(rf"{_N}\s*(?:k\b\s*)?(?:rupees|rs|dollars)?\s*(?:per month|a month|monthly|every month|/ ?month)|\b(?:loan amount|how (?:much|big)(?: a)? loan|which loan)\b.*\bemi\b", re.I)  # what is paid back, not what was borrowed
_OF_LOANS = set("""emi emis loan mortgage installment installments instalment instalments calculate calculator monthly payment payments per month pay repay my i a an the of on for at with in over what is will be would whats how much if and or it to tell me please
 home house car bike personal education gold business two wheeler interest rate roi tenure term period years year amount principal take took want need have get borrow borrowed do does about then ok so make instead same only now change find out annual annum yearly by""".split())
_WEIGHT = re.compile(rf"(?P<n>{_N})\s*(?P<u>kgs?|kilos?|kilograms?|lbs?|pounds?)\b", re.I)
_HEIGHT = re.compile(rf"(?P<f>\d)\s*(?:feet|foot|ft|'|’|′)\s*(?:(?P<i>{_N})\s*(?:inches|inch|in\b|\"|”|'')?)?|(?P<cm>\d{{3}}(?:\.\d+)?)\s*(?:cms?|centimet(?:er|re)s?)\b|(?P<m>[12]\.\d+)\s*(?:m|met(?:er|re)s?)\b", re.I)
_OF_BMI = set("bmi body mass index my is what whats the of for a an with and i am weigh weight height tall person man woman adult calculate check find tell me please if at about how then ok so in kg".split())


def _rest(text: str, *found) -> str:
    for m in sorted((m for m in found if m), key=lambda m: -m.start()):
        text = text[:m.start()] + " " + text[m.end():]
    return text


def _only(text: str, words: set[str]) -> bool:
    return not re.search(r"\d", text) and {w.lower() for w in re.findall(r"[^\W\d_]+", text)} <= words


def _loan(t: str, last: dict | None, home: str) -> dict | None:
    if not last and not _LOAN.search(t):
        return None
    rate = _RATE.search(t)
    left = _rest(t, rate)
    term = _TERM.search(left)
    left = _rest(left, term)
    got = [m for m in _SUM.finditer(left) if m["n"]]
    if len(got) > 1 or _NOT_LENT.search(left) or not (rate or term or got) or not _only(_rest(left, *got), _OF_LOANS):
        return None
    q = dict(last or {"do": "loan"})
    if got:
        n, k = _number(got[0]["n"]), (got[0]["k"] or " ")[0].lower()
        q["p"] = n * _TIMES.get(k, 1)
        if last and n < 1000 and k == " ":
            return None  # "what about 5?": five what
        q["cur"] = _code(got[0]["c"] or got[0]["c2"]) or q.get("cur") or ("INR" if home == "in" or k in "lc" else "")
    if rate:
        q["rate"] = _number(rate["r"]) * (12 if re.search(r"\b(?:per month|a month|monthly)\b", rate["how"] or "", re.I) else 1)
    if term:
        q["n"] = round(_number(term["y"]) * 12 + int(term["m"] or 0)) if term["y"] else round(_number(term["m2"]))
    return q if q.get("p") and "rate" in q and 0 < q.get("n", 0) <= 600 and 0 <= q["rate"] <= 100 and q["p"] <= 1e12 else None


def _bmi(t: str, last: dict | None) -> dict | None:
    if not last and not re.search(r"\b(?:bmi|body mass index)\b", t, re.I):
        return None
    w = _WEIGHT.search(t)
    left = _rest(t, w)
    h = _HEIGHT.search(left)
    if not (w or h) or not _only(_rest(left, h), _OF_BMI):
        return None
    q = dict(last or {"do": "bmi"})
    if w:
        q["kg"] = _number(w["n"]) * (.45359237 if w["u"][0] in "lLpP" else 1)
    if h:
        q["m"] = int(h["f"]) * .3048 + float(h["i"] or 0) * .0254 if h["f"] else float(h["cm"]) / 100 if h["cm"] else float(h["m"])
    return q if 20 <= q.get("kg", 0) <= 400 and 1 <= q.get("m", 0) <= 2.5 else None


_SIGNS = [(r"(?:multiplied by|times|into|[x×·])", "*"), (r"(?:divided by|divide by|over|÷)", "/"), (r"(?:plus|add)", "+"), (r"(?:minus|less|[−–])", "-"), (r"(?:to the power(?: of)?|\^)", "**")]
_ARITH = re.compile(rf"^[^\w(.-]{{0,3}}(?:(?:please|pls|hey|ok(?:ay)?|and|so|now|calculate|compute|solve|work out|tell me|what(?:['’]?s| is)|whats|how much is|evaluate)\b[\s,:]*)*(?P<x>[-(]*\s*{_N}[\d\s,.()+*/-]*)\s*(?:=\s*)?[?.!\s]*$", re.I)
_ONWARD = re.compile(rf"^\W{{0,3}}(?:(?:and|then|now|ok(?:ay)?|so)\b[\s,]*)*(?:(?:that|it|this)\s+)?(?P<o>\*\*|[*/+-])\s*(?P<n>{_N})\s*[?.!]*$", re.I)


def _by_hand(t: str, last: dict | None) -> dict | None:
    """"12 x 12", "(1200 + 350) / 2", and then "times 3". Dates, scores, phone numbers and names such as 24/7 are no sums."""
    s = t
    for words, sign in _SIGNS:
        s = re.sub(rf"(?:(?<=[\d)\s])|^)\s*(?:(?<![a-z]){words}(?![a-z]))\s*(?=[\d(.-])", f" {sign} ", s, flags=re.I)
    if last and (m := _ONWARD.match(re.sub(r"^((?:\W|\b(?:and|then|now|ok|okay|so|that|it|this)\b)*)(?:divide(?: (?:it|that))? by)\b", r"\1 /", re.sub(r"^((?:\W|\b(?:and|then|now|ok|okay|so)\b)*)multiply(?: (?:it|that))? by\b", r"\1 *", s, flags=re.I), flags=re.I))):
        return {"do": "plain", "x": f"({last['x']}) {m['o']} {m['n']}"} if len(last["x"]) < 200 else None
    if not (m := _ARITH.match(s)) or not re.search(r"\d\s*\)*\s*[-+*/]", m["x"]):
        return None
    x = " ".join(m["x"].split()).rstrip(" .,")
    if re.fullmatch(r"\d+(?:[-/.]\d+)+", x) and not re.fullmatch(r"\d{3,}/\d{1,3}", x) or re.fullmatch(r"\+?\d[\d -]{8,}", x) and "- " not in x or re.fullmatch(r"\W*(?:what(?:['’]?s| is)?\s+)?4x4\W*", t, re.I):
        return None
    return {"do": "plain", "x": x} if files.calculate(x)[0] in "-0123456789" else None


def read(text: str, last: dict | None = None, home: str = "in") -> dict | None:
    """What is to be worked out, or None if this is anything else. last: the question before, for "in metres" and "what if 5 years"."""
    t = " ".join(text.split())
    if len(t) > 140:
        return None
    if m := _TO.match(t) or _HOW.match(t):
        q = _amount(m)
        to = q and _aim(m["to"], q["kind"])
        return {"do": "unit", **q, "to": to} if to and (to != q["unit"] or m["n2"]) else None
    if last and last["do"] == "unit" and (m := _MORE.match(t)):
        if m["to"]:
            to = _aim(m["to"], last["kind"])
            return {**last, "to": to} if to else None
        return {"do": "unit", **q, "to": last["to"]} if (q := _amount(m)) and q["kind"] == last["kind"] and (q["unit"] != last["to"] or m["n2"]) else None
    if q := _by_hand(t, last if last and last["do"] == "plain" else None):
        return q
    return _bmi(t, last if last and last["do"] == "bmi" else None) or _loan(t, last if last and last["do"] == "loan" else None, home)


def _plain(v: float) -> str:
    """1,142.5 and 0.0254: two decimals, more only for small numbers."""
    if not v:
        return "0"
    s = f"{v:,.{max(2, 3 - math.floor(math.log10(abs(v))))}f}" if abs(v) < 1 else f"{v:,.2f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _feet(m: float) -> str:
    f, i = divmod(round(m / .0254, 1), 12)
    return f"{int(f)} feet {_plain(i)} inches" if i else f"{int(f)} feet"


def answer(q: dict, home: str = "in") -> str:
    if q["do"] == "plain":
        shown = re.sub(r"\s*\*\*\s*", " ^ ", re.sub(r"(?<=[\d)])(\*\*|[-+*/])(?=[\d(])", r" \1 ", q["x"])).replace("*", "×").replace("/", "÷")
        return f"{shown} = **{files.calculate(q['x'])}**"
    if q["do"] == "loan":
        i, n, p = q["rate"] / 1200, q["n"], q["p"]
        each = p * i / (1 - (1 + i) ** -n) if i else p / n
        show = lambda v: written(float(round(v)), q["cur"]) if q["cur"] else f"{round(v):,}"
        y, m = divmod(n, 12)
        term = " and ".join(x for x in (f"{y} year{'s' * (y != 1)}" if y else "", f"{m} month{'s' * (m != 1)}" if m else "") if x)
        return (f"The EMI is **{show(each)}** a month for {term}.\n\n- Loan: {show(p)} at {_plain(q['rate'])}% a year\n- Interest in all: {show(each * n - p)}\n- You pay in all: {show(each * n)}\n\n"
                "This counts interest each month on what is still owed, as banks do. Fees are not in it.")
    if q["do"] == "bmi":
        v = round(q["kg"] / q["m"] ** 2, 1)
        band = "underweight" if v < 18.5 else "the healthy range (18.5 to 24.9)" if v < 25 else "overweight" if v < 30 else "obesity"
        return f"The BMI is **{v}**. " + (f"That is in {band}" if v >= 18.5 and v < 25 else f"That counts as {band}") + " for adults." + (" Doctors in India often use a lower limit: from 23 on they count it as overweight." if home == "in" and 23 <= v < 25 else "")
    if q["kind"] == "heat":
        return f"{q['said']} is **{_plain(round(q['v'], 1))}°C**." if q["to"] == "°C" else f"{q['said']} is **{_plain(round(q['v'] * 1.8 + 32, 1))}°F**."
    if q["to"] == "both":
        return f"{q['said']} is **{_feet(q['v'])}**."
    to = _unit_named(q["to"])
    v = q["v"] / to[4]
    out = f"{q['said']} is **{_plain(v)} {to[1] if _plain(v) == '1' and to[2].endswith('s') else to[2]}**."
    if q["to"] == "foot" and q["unit"] not in ("inch", "foot") and 1 <= v < 10:
        out = f"{q['said']} is **{_feet(q['v'])}** ({_plain(v)} feet)."
    elif q["to"] == "hour" and v > 1 and v % 1 and v < 200:
        left = round(q["v"] / 60)
        out = f"{q['said']} is **{left // 60} hours and {left % 60} minutes** ({_plain(v)} hours)." if left % 60 and abs(q["v"] / 60 - left) < 1e-9 else out
    if q.get("maybe") and q["to"] not in ("foot", "both"):
        f, i = q["maybe"]
        out += f" If you mean {f} feet {i} inches, it is **{_plain((f * .3048 + i * .0254) / to[4])} {to[2]}**."
    return out


def _unit_named(name: str) -> tuple:
    return next(u for u in _UNITS if u[1] == name)


# ---- other sums, which the model does with its calculator
MATHS = re.compile(r"%|\b(?:per ?cent(?:age)?|interest|split|divided?|share[ds]? between|average|mean of|total|sum of|add up|plus|minus|times|multipl\w+|discount|gst|vat|tax|tip|profit|loss|margin|mileage|square root|cube root|to the power|compound|each pays?|per (?:person|head|month|day|km)|"
                   r"area of|volume of|perimeter|how (?:much|many)\b.*\b(?:left|altogether|in all|in total))\b|\d\s*[-+*/x×÷]\s*\d", re.I)


def by_head(reply: str, asked: str, said: str = "") -> bool:
    """A figure in the answer that nobody worked out: three digits or a decimal, and not in the question."""
    if not MATHS.search(asked) or len(re.findall(_N, asked)) < 2 or len(asked) > 600:
        return False
    nums = lambda t: {re.sub(r"(\.\d*?)0+$", r"\1", x.replace(",", "")).rstrip(".") for x in re.findall(_N, t)}
    return any(len(x.replace(".", "")) > 2 for x in nums(reply) - nums(f"{asked} {said}"))
