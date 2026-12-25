"""Exchange rates, from the European Central Bank through frankfurter.dev (free, no key, no account). It takes a second; looking for it on websites took forty."""
import re
from datetime import date

import httpx

RATES = "https://api.frankfurter.dev/v1/latest"
_NAMES = {"USD": r"us dollars?|american dollars?|usd|dollars?|bucks|\$", "INR": r"indian rupees?|inr|rupees?|rupaye|rs\.?|₹", "EUR": r"eur|euros?|€", "GBP": r"gbp|british pounds?|pounds? sterling|pounds?|£", "JPY": r"jpy|japanese yen|yen|¥",
          "AED": r"aed|dirhams?|dubai dirhams?", "SAR": r"sar|saudi riyals?|riyals?", "QAR": r"qar|qatari riyals?", "SGD": r"sgd|singapore dollars?", "AUD": r"aud|australian dollars?", "CAD": r"cad|canadian dollars?", "NZD": r"nzd|new zealand dollars?",
          "HKD": r"hkd|hong kong dollars?", "CNY": r"cny|rmb|yuan|chinese yuan", "CHF": r"chf|swiss francs?", "KRW": r"krw|korean won|won", "THB": r"thb|thai baht|baht", "MYR": r"myr|ringgits?", "IDR": r"idr|rupiah", "PHP": r"philippine pesos?", "ZAR": r"zar|south african rand|rand",
          "BRL": r"brl|reais|brazilian real", "MXN": r"mxn|mexican pesos?", "SEK": r"sek|swedish kron\w+", "NOK": r"nok|norwegian kron\w+", "DKK": r"dkk|danish kron\w+", "PLN": r"pln|zloty\w*", "TRY": r"turkish liras?"}
_FIXED = {"AED": 3.6725, "SAR": 3.75, "QAR": 3.64}  # tied to the dollar, so the central bank does not list them
_SIGN = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£"}
_CUR = "|".join(sorted((x for v in _NAMES.values() for x in v.split("|")), key=len, reverse=True))
_AMOUNT = r"(?P<n>\d[\d,]*(?:\.\d+)?)\s*(?P<k>k|thousand|hazaa?r|lakhs?|lacs?|crores?|million|billion)?"
_POLITE = r"^[^\w$€£₹¥]*(?:(?:please|hey|ok|and|so|can you|could you|convert|change|exchange|calculate|check|tell me|show me|how much (?:is|are|will be)|how many|what(?:['’]?s| is| are)?|the|an?|one|current|today['’]?s?|latest|value of|rate of|price of|exchange rate(?: of| for| from)?|conversion(?: of| from)?|from|of)\b\s*)*"
_END = r"(?:\s*(?:\b(?:today|now|right now|currently|please|pls|rate|rates|exchange rate|conversion|price|value|is|equal to|how much|hai|hain|hota|hote|mein|me)\b|[?.!]))*\s*$"
_ASK = re.compile(_POLITE + rf"(?:(?P<pre>[$€£₹¥]|(?:rs|inr|usd|eur|euros?|gbp|aed)\b\.?)\s*(?=\d))?(?:{_AMOUNT}\s*)?(?P<a>{_CUR})?\s*(?:\b(?:to|in|into|vs|versus|against|equals?|ko|mein|lo|kitn[aei]|enni)\b(?:\s+(?:kitn[aei]|enni)\b)?|=|/|->)\s*(?P<b>{_CUR})(?!\w)" + _END, re.I)
_RATE = re.compile(_POLITE + rf"(?P<a>{_CUR})\s+(?:exchange\s+)?rate(?:\s+in\s+india)?" + _END, re.I)
_MORE = re.compile(rf"^\W*(?:and\s+)?(?:what about\s+|how about\s+)?(?:in|to|into)\s+(?P<b>{_CUR})\W*$", re.I)
_TIMES = {"k": 1e3, "t": 1e3, "h": 1e3, "l": 1e5, "c": 1e7, "m": 1e6, "b": 1e9}


def _code(word: str | None) -> str | None:
    return next((c for c, rx in _NAMES.items() if word and re.fullmatch(rx, word.strip(), re.I)), None)


def read(text: str, last: dict | None = None, home: str = "in") -> dict | None:
    """The amount and the two currencies, or None. last: the question before, for "and in euros?"."""
    t = " ".join(text.split())
    if len(t) > 100:
        return None
    if last and (m := _MORE.match(t)) and (b := _code(m["b"])) and b != last["from"]:
        return {**last, "to": b}
    if (m := re.match(r"^\W*([a-z]{3})\s+([a-z]{3})\W*$", t, re.I)) and {m[1].upper(), m[2].upper()} <= _NAMES.keys() and m[1].upper() != m[2].upper():
        return {"n": 1.0, "from": m[1].upper(), "to": m[2].upper()}
    if m := _ASK.match(t):
        a, b = _code(m["a"]) or _code(m["pre"]), _code(m["b"])
        n = float(m["n"].replace(",", "")) * _TIMES.get((m["k"] or " ")[0].lower(), 1) if m["n"] else 1.0
        return {"n": n, "from": a, "to": b} if a and b and a != b and n > 0 else None
    if home == "in" and (m := _RATE.match(t)) and (a := _code(m["a"])) and a != "INR":
        return {"n": 1.0, "from": a, "to": "INR"}
    return None


def written(v: float, cur: str) -> str:
    """₹12,34,567 as in India, $1,234,567 elsewhere."""
    s = f"{v:.2f}" if v >= .1 else f"{v:.4f}"
    whole, part = s.split(".")
    if cur == "INR" and len(whole) > 3:
        head = whole[:-3]
        whole = ",".join([*(head[max(0, i - 2):i] for i in range(len(head), 0, -2))][::-1]) + "," + whole[-3:]
    else:
        whole = f"{int(whole):,}"
    s = whole + ("" if part.strip("0") == "" else f".{part}")
    return f"{_SIGN[cur]}{s}" if cur in _SIGN else f"{s} {cur}"


async def answer(q: dict, transport=None) -> str:
    a, b = q["from"], q["to"]
    base, other = ("USD" if a in _FIXED else a), ("USD" if b in _FIXED else b)
    day, rate = "", 1.0
    if base != other:
        async with httpx.AsyncClient(timeout=8, transport=transport) as c:
            r = await c.get(RATES, params={"base": base, "symbols": other})
            r.raise_for_status()
            j = r.json()
        rate, day = float(j["rates"][other]), date.fromisoformat(j["date"]).strftime("%-d %B %Y")
    rate = rate / _FIXED.get(a, 1) * _FIXED.get(b, 1)
    one = f"1 {a} = {rate:,.4f}".rstrip("0").rstrip(".") + f" {b}"
    head = f"{written(q['n'], a)} is about **{written(q['n'] * rate, b)}**." if q["n"] != 1 else f"**{one}**"
    return head + (f"\n\nThe rate is {one}" if q["n"] != 1 else "\n\nThis is the rate") + (f" of {day}" if day else "") + ". Banks and cards usually give a little less.\n\nSource: [European Central Bank, through Frankfurter](https://frankfurter.dev)"
