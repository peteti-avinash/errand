"""Percentages, GST, discounts and tips, worked out exactly. A model gets many of these right, and some wrong."""
import re
from decimal import ROUND_HALF_UP, Decimal

from . import money

_C = r"(?:₹|rs\.?|inr|\$|€|£)"
_N = r"\d[\d,]*(?:\.\d+)?"
_K = r"(?:\s*(?:k|thousand|lakhs?|lacs?|crores?|cr)\b)?"
_P = rf"(?P<p>{_N})\s*(?:%|per ?cent\b|percentage\b|pc\b)"
_A = rf"(?P<a>(?:{_C}\s*)?{_N}{_K}(?:\s*(?:rupees|rs\.?|dollars|/-))?)"
_B = _A.replace("P<a>", "P<b>")
_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|so|what(?:['’]?s| is| will be| would be)?|how much(?: is| are| will be| would be)?|calculate|compute|find|tell me|give me|work out|the|a|an|add|price|amount|value|of)\b[\s,:]*)*"
_E = r"(?:\s*(?:please|now|today|in total|total|each|rupees))*\W*$"
_G = r"(?P<g>gst|vat|tax|sales tax|service tax|service charge)"
_WAYS = [("off", rf"{_L}{_P}\s*(?:off|discount|less|cheaper|rebate)\s*(?:on|from|of|for)?\s*{_A}{_E}"), ("off", rf"{_L}(?:discount|rebate)\s*(?:of\s*)?{_P}\s*(?:on|from|for)\s*{_A}{_E}"), ("off", rf"{_L}{_A}\s*(?:with|at|after|minus|less|-)\s*(?:a\s+)?(?:discount of\s*)?{_P}\s*(?:off|discount|rebate)?{_E}"),
         ("off", rf"{_L}(?:reduce|decrease|lower|cut)\s*{_A}\s*by\s*{_P}{_E}"), ("off", rf"{_L}{_A}\s*(?:reduced|decreased|lowered|cut)\s*by\s*{_P}{_E}"),
         ("up", rf"{_L}(?:increase|raise|hike)\s*{_A}\s*by\s*{_P}{_E}"), ("up", rf"{_L}{_A}\s*(?:increased|raised|hiked)\s*by\s*{_P}{_E}"), ("up", rf"{_L}{_A}\s*(?:\+|plus)\s*{_P}{_E}"), ("up", rf"{_L}{_P}\s*(?:hike|raise|increment|increase)\s*(?:on|to|of|in)\s*{_A}{_E}"),
         ("tax", rf"{_L}{_G}\s*(?:on|for|of)\s*{_A}\s*(?:at|@|with|of|for)?\s*(?:the rate of\s*)?{_P}{_E}"), ("tax", rf"{_L}{_G}\s*(?:of|at|@)?\s*{_P}\s*(?:on|for|to)\s*{_A}{_E}"), ("tax", rf"{_L}{_P}\s*{_G}\s*(?:on|for|to|of)\s*{_A}{_E}"), ("tax", rf"{_L}{_A}\s*(?:\+|plus|with|and)\s*{_P}\s*{_G}{_E}"),
         ("within", rf"{_L}(?:remove|take out|exclude|deduct|subtract)\s*(?:the\s+)?(?:{_P}\s*)?{_G}\s*(?:from|in|of|out of)\s*{_A}\s*(?:at|@|of)?\s*(?:{_P.replace('P<p>', 'P<p2>')})?{_E}"), ("within", rf"{_L}{_A}\s*(?:including|incl\.?|inclusive of|includes)\s*(?:of\s*)?{_P}\s*{_G}{_E}"),
         ("tip", rf"{_L}tip\s*(?:of\s*)?{_P}\s*(?:on|for)\s*{_A}{_E}"), ("tip", rf"{_L}{_P}\s*tip\s*(?:on|for)\s*{_A}{_E}"),
         ("which", rf"{_L}(?:percent(?:age)?|per ?cent|%)\s*(?:is|of|for)\s*{_A}\s*(?:out of|of|from|in)\s*{_B}{_E}"), ("which", rf"{_L}{_A}\s*(?:out of|/)\s*{_B}\s*(?:in|as|to|=)\s*(?:a\s+|an?\s+)?(?:percent(?:age)?|per ?cent|%)(?:age)?{_E}"), ("which", rf"{_L}{_A}\s*is\s*(?:what|how many|which)\s*(?:percent(?:age)?|per ?cent|%)\s*(?:of|from)\s*{_B}{_E}"),
         ("which", rf"{_L}(?:what|which)?\s*(?:percent(?:age)?|per ?cent|%)\s*(?:of|from)\s*{_B}\s*is\s*{_A}{_E}"),
         ("change", rf"{_L}(?:percent(?:age)?|per ?cent|%)\s*(?:change|increase|decrease|growth|difference|rise|drop|fall|hike)\s*(?:from|between|of)\s*{_A}\s*(?:to|and|-)\s*{_B}{_E}"),
         ("of", rf"{_L}{_P}\s*(?:of|on|from|in)\s*{_A}{_E}")]
_NEXT = re.compile(rf"^\W*(?:(?:and|what about|how about|ok|then|now|for|of|on|with|at|if it is|if)\b[\s,]*)*(?:{_P}|{_A}){_E}", re.I)
_NO_RATE = re.compile(rf"{_L}(?:gst|vat)\s*(?:on|for|of)\s*{_A}{_E}", re.I)


def _num(s: str) -> tuple[Decimal, str]:
    m = re.search(rf"({_N})\s*(k|thousand|la|cr)?", s, re.I)
    c = re.search(r"₹|rs\b|inr|rupees|/-|\$|dollars|€|£", s, re.I)
    c = (c[0].lower() if c else "")
    return Decimal(m[1].replace(",", "")) * {"k": 1000, "t": 1000, "l": 100_000, "c": 10_000_000}.get((m[2] or " ")[0].lower(), 1), {"$": "USD", "dollars": "USD", "€": "EUR", "£": "GBP", "": ""}.get(c, "INR")


def read(text: str, last: dict | None = None) -> dict | None:
    """What to work out, or None. last: the one before, for "and on 2000" and "at 12%"."""
    t = " ".join(text.split())
    if len(t) > 120 or not re.search(r"\d", t):
        return None
    for do, rx in _WAYS:
        if m := re.match(rx, t, re.I):
            g = m.groupdict()
            a, cur = _num(g["a"])
            q = {"do": do, "a": str(a), "cur": cur, "name": (g.get("g") or "").upper() if (g.get("g") or "").lower() in ("gst", "vat") else (g.get("g") or "").lower()}
            if g.get("b"):
                b, cur2 = _num(g["b"])
                if do == "which" and not b or do == "change" and not a:
                    return None
                return {**q, "b": str(b), "cur": cur or cur2}
            p = g.get("p") or g.get("p2")
            if not p:
                return {"do": "rate", "a": q["a"], "cur": cur, "next": do}
            return {**q, "p": p.replace(",", "")} if Decimal(p.replace(",", "")) <= 1000 else None
    if m := _NO_RATE.match(t):
        a, cur = _num(m["a"])
        return {"do": "rate", "a": str(a), "cur": cur, "next": "tax"}
    if last and (m := _NEXT.match(t)) and "b" not in last:
        if last["do"] == "rate":
            return {"do": last["next"], "a": last["a"], "cur": last["cur"], "name": "GST", "p": (m["p"] or m["a"]).replace(",", "")} if m["p"] or re.fullmatch(_N, m["a"] or "") else None
        if m["p"]:
            return {**last, "p": m["p"].replace(",", "")}
        a, cur = _num(m["a"])
        return {**last, "a": str(a), "cur": cur or last["cur"]}
    return None


def answer(q: dict) -> str:
    a = Decimal(q["a"])

    def show(v: Decimal, cur: str | None = None) -> str:
        v = v.quantize(Decimal("0.01"), ROUND_HALF_UP)
        c = q["cur"] if cur is None else cur
        if c:
            return money.written(float(v), c)
        s = f"{v:,.2f}"
        return s.rstrip("0").rstrip(".")
    if q["do"] == "rate":
        return f"At which rate? In India most things are at 5% or 18%. Write, for example, “18%”, and I work it out for {show(a)}."
    if q["do"] == "which":
        return f"{show(a)} of {show(Decimal(q['b']))} is **{show(a / Decimal(q['b']) * 100, '')}%**."
    if q["do"] == "change":
        b = Decimal(q["b"])
        v = (b - a) / abs(a) * 100
        return f"From {show(a)} to {show(b)} is **{show(abs(v), '')}% {'more' if v > 0 else 'less'}**." if v else "That is no change."
    p = Decimal(q["p"])
    part, rate = a * p / 100, f"{show(p, '')}%"
    if q["do"] == "of":
        return f"{rate} of {show(a)} is **{show(part)}**."
    if q["do"] == "off":
        return f"{show(a)} with {rate} off is **{show(a - part)}**. That is {show(part)} less."
    if q["do"] == "up":
        return f"{show(a)} plus {rate} is **{show(a + part)}**. That is {show(part)} more."
    if q["do"] == "tip":
        return f"A {rate} tip on {show(a)} is **{show(part)}**. Together: {show(a + part)}."
    name = q["name"] or "tax"
    if q["do"] == "within":
        base = a / (1 + p / 100)
        return f"Without {rate} {name}, {show(a)} is **{show(base)}**. The {name} in it is {show(a - base)}."
    return f"{rate} {name} on {show(a)} is **{show(part)}**. Together: **{show(a + part)}**."
