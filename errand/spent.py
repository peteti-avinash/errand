"""What the user spends: "I spent 250 on lunch and 1200 on petrol", "how much did I spend this month?". The program keeps it and does the sums: a model said "added to your spending record", kept nothing, and added up wrongly.

The record stays on this computer. No model gets to see it."""
import datetime as dt
import re
import time

from . import days, money

KINDS = [("Food", r"lunch|dinner|breakfast|brunch|snacks?|tea|chai|coffee|juice|food|meals?|tiffin|biryani|pizza|burger|dosa|idli|chicken|mutton|fish|eggs?|milk|curd|bread|rice|dal|oil|sugar|flour|atta|fruits?|vegetables?|veggies|sabzi|kooragayalu|grocer\w*|kirana|swiggy|zomato|blinkit|zepto|instamart|bigbasket|restaurant|hotel food|ice ?cream|sweets?|cake|water (?:can|bottles?)|beer|drinks?"),
         ("Travel", r"petrol|diesel|fuel|cng|gas station|auto|rickshaw|uber|ola|rapido|cab|taxi|bus|train|metro|flights?|tickets? to|parking|tolls?|fastag|travel\w*|trip|bike service|car (?:service|wash|repair)|hotel"),
         ("Home and bills", r"rent|electricity|current bill|power bill|water bill|gas|cylinder|lpg|recharge|mobile bill|phone bill|wi-?fi|internet|broadband|dth|maid|cook|maintenance|repairs?|plumber|electrician|emi|loan|insurance|tax(?:es)?|bills?|furniture|deposit"),
         ("Health", r"medicines?|tablets|doctor|hospital|clinic|pharmacy|apollo|dentist|gym|protein|tests?|scan|glasses|haircut|salon|parlou?r"),
         ("Study", r"books?|notebooks?|pens?|fees?|tuition|course|coaching|school|college|exam|stationery|classes"),
         ("Fun", r"netflix|prime|hotstar|jiohotstar|spotify|youtube|movies?|cinema|games?|gaming|party|concert|outing|subscription|cricket|toys?"),
         ("Shopping", r"clothes|shirts?|t-?shirts?|pants?|jeans|dress|saree|shoes|sandals|slippers|bag|watch|phone|mobile|laptop|headphones|earphones|charger|amazon|flipkart|myntra|ajio|meesho|shopping|gifts?|jewell?ery|cosmetics|soap|shampoo"),
         ("People", r"(?:to )?(?:mom|mum|mother|dad|father|brother|sister|wife|husband|friends?|family|amma|nanna)|donation|charity|temple")]
_CUR = r"(?:₹|rs\.?|inr|rupees?|rupaye|rupayalu|rupaylu|bucks|\$|usd|dollars?|€|euros?|eur|£|pounds?|gbp)"
_AMT = rf"(?:(?P<c>{_CUR})\s*)?(?P<n>\d[\d,]*(?:\.\d{{1,2}})?)\s*(?P<k>k|thousand|lakhs?|lacs?|crores?|cr)?(?![\w.%])\s*(?:/-|(?P<c2>{_CUR})(?!\w))?"
_BARE_AMT = re.sub(r"\?P<\w+>", "?:", _AMT)
_WHEN = r"(?:today|yesterday|this (?:morning|afternoon|evening|week|month)|last night|tonight|now|just now|so far|(?:on|last) (?:mon|tues|wednes|thurs|fri|satur|sun)day|day before yesterday|on (?:the )?\d{1,2}(?:st|nd|rd|th)?(?: (?:of )?[a-z]{3,9})?|on [a-z]{3,9} \d{1,2}(?:st|nd|rd|th)?|aaj|kal|nenu|ivala|ninna)"
_DID = r"(?:spent|paid|bought|purchased|spend|kharch(?:a|u)?)"
_START = re.compile(rf"^\W*(?:(?:hey|ok(?:ay)?|so|and|also|please|pls|{_WHEN}|i|we|have|had|['’]ve|just)\b[\s,]*)*{_DID}\b\s*(?:about |around |almost |nearly |a total of )?", re.I)
_NOTE = re.compile(r"^\W*(?:(?:please|pls|can you|hey|ok(?:ay)?|and|also)\b[\s,]*)*(?:(?:add|note|log|record|write down|save|put|track|enter)\s+(?:down\s+)?(?:an?\s+|my\s+|the\s+|these?\s+|this\s+)?(?:new\s+)?(?:expenses?|spendings?|spends?|kharchu?)\s*(?:of\s+|:|,|-|for\s+)?\s*|(?:expenses?|spent|kharchu?)\s*[:,-]?\s*(?=\S*\d))", re.I)
_INTO = re.compile(rf"^\W*(?:(?:please|pls|can you|and|also)\b[\s,]*)*(?:add|note|log|record|save|put|enter)\s+(?P<x>.+?)\s+(?:to|in|into|on|under)\s+(?:my\s+|the\s+)?(?:expenses?|spendings?|spending (?:record|list)|expense (?:list|record|tracker))\W*$", re.I | re.S)
_NOT_THING = re.compile(rf"^(?:hours?|hrs?|minutes?|mins?|seconds?|days?|weeks?|months?|years?|kgs?|kms?|miles?|lit(?:er|re)s?|people|times|marks|points|calories|steps|pages|%|percent|more|less|of)\b|\b(?:because|but|if|when|while|should|would|could|that|which|who|will|was it|is it|he|she|they|you|need|want|earn\w*|sav(?:e|ed|ing)|salary|invest\w*|crypto|stocks?|shares?|budget|help|plan|profit|loss|lost|won|sold|got back|refund\w*)\b|[?@#<>|{{}}]", re.I)
_MONTHS = "january february march april may june july august september october november december".split()
_PERIOD = r"(?:today|yesterday|(?:this|last|previous|past) (?:week|month|year)|(?:in|for|during) (?:the )?(?:month of )?(?:" + "|".join(f"{m[:3]}(?:{m[3:]})?" for m in _MONTHS) + r")(?: \d{4})?|so far|in total|altogether|overall|till now|until now|all|ever)"
_REC = r"(?:spendings?|expenses?|expenditures?|spends?|spending (?:record|list|history)|expense (?:list|record|report|history))"
_LEAD = r"^\W*(?:(?:please|pls|plz|hey|ok(?:ay)?|and|so|now|can you|could you)\b[\s,]*)*"
_TOTAL = re.compile(rf"{_LEAD}(?:how much(?: money)?|what)\s+(?:(?:did|have|had|do)\s+(?:i|we)\s+(?:already\s+)?(?:spen[dt]|paid|pay)|(?:i|we)\s+(?:have\s+)?spent)(?:\s+(?:money|it))?(?:\s+(?P<p1>{_PERIOD}))?(?:\s+(?:on|for)(?:\s+(?!the month)(?P<x>[a-z][\w &-]{{1,30}}?))?)?(?:\s+(?P<p2>{_PERIOD}))?\W*$", re.I)
_SHOW = re.compile(rf"{_LEAD}(?:(?:show|see|give|tell|list|open|check|display|summari[sz]e|(?P<draw>chart|plot|draw|graph))(?: me)?(?: (?:a |the )?(?P<d2>chart|graph|total|summary|list|report)(?: of)?)?\s+(?:all\s+)?|what(?:['’]?s| is| are| were| was)\s+)?(?:my|our|the total|total|meri|naa?)\s+(?:total\s+|monthly\s+|weekly\s+|daily\s+)?{_REC}(?:\s+(?:for\s+)?(?P<p1>{_PERIOD}))?(?:\s+(?:as|in) an? (?P<d3>chart|graph|table|list))?\W*$", re.I)
_WHERE = re.compile(rf"{_LEAD}where (?:did|does|do|is|has) (?:all )?my money (?:go|going|gone|went)(?: to)?(?:\s+(?P<p1>{_PERIOD}))?\W*$", re.I)
_MIXED = re.compile(r"^\W*(?:(?P<p>aaj|is (?:hafte|mahine|week|month)|ivala|ee (?:roju|nela|varam|week|month))\s+)?(?:maine\s+|nenu\s+|mera\s+|naa?\s+)?(?:(?:kitna|kitne|entha)\s+(?:paisa\s+|dabbu(?:lu)?\s+)?(?:kharcha?|kharchu)|(?:kharcha?|kharchu)\s+(?:kitna|entha))(?:\s+(?:kiya|hua|ho gaya|hui|hai|ayyindi|ayindi|chesanu|chesa|pettanu))?\W*$", re.I)
_THIS = re.compile(r"(?P<p>today|yesterday|this week|last week|this month|last month|this year)\W*$", re.I)
_UNDO = re.compile(rf"{_LEAD}(?:undo(?: (?:it|that|this|the last(?: one)?))?|(?:remove|delete|cancel|erase|take off|drop)\s+(?:(?:the\s+|my\s+)?(?:last|latest)(?:\s+(?:one|expense|entry|spending))?|it|that|this|them|those))\W*$", re.I)
_DROP = re.compile(rf"{_LEAD}(?:remove|delete|cancel|erase|drop)\s+(?:the\s+|my\s+)?(?P<x>[a-z][\w &'-]{{1,30}}?)(?:\s+(?:one|expense|entry|spending))?(?P<e>\s+(?:from|in|off)\s+(?:my\s+|the\s+)?{_REC})?\W*$", re.I)
_CLEAR = re.compile(rf"{_LEAD}(?:clear|empty|reset|wipe|delete|erase|remove)\s+(?:all\s+(?:of\s+)?)?(?:my|the)\s+(?:whole\s+|entire\s+)?{_REC}\W*$", re.I)
_FIX = re.compile(rf"^\W*(?:(?:no|sorry|oops|wait|actually|correction|i mean)\b[\s,]*)+(?:it(?:['’]s| was| is)|that(?:['’]s| was)|make it|i mean)?\s*(?:actually\s+)?{_AMT}(?:\s*,?\s*not\s+{_BARE_AMT})?\W*$|^\W*(?:change|make|correct)\s+(?:it|that)\s+(?:to\s+)?{re.sub(r'P<(\w+)>', r'P<\1_>', _AMT)}\W*$", re.I)
_FIX_ONE = re.compile(rf"^\W*(?:(?:no|sorry|oops|wait|actually|correction|i mean|please|pls|ok(?:ay)?|but|and)\b[\s,]*)*(?:(?:change|make|correct|update|fix|set)\s+)?(?:the\s+|my\s+)?(?P<x>[a-z][a-z &'-]{{1,30}}?)\s+(?:was|were|is|cost(?: me)?|should be|should have been|to|=)\s+(?:only\s+|actually\s+|just\s+|for\s+)?{_AMT}(?:\s*,?\s*not\s+{_BARE_AMT})?\W*$", re.I)  # "actually lunch was 200"
_BUDGET = re.compile(rf"{_LEAD}(?:(?:set|fix|keep|change|update)\s+(?:me\s+)?(?:a\s+|my\s+|the\s+)?(?:monthly\s+|spending\s+|month(?:['’]s)?\s+)*(?:budget|spending limit|limit)\s+(?:of|to|at|as|is|:|for)?\s*|my\s+(?:monthly\s+|spending\s+)*budget\s+(?:is|=|:)\s*){_AMT}\s*(?:(?:a|per|every|each|for (?:this|the|a|every)|this)\s*month|monthly)?\W*$", re.I)
_NO_BUDGET = re.compile(rf"{_LEAD}(?:remove|delete|clear|cancel|stop)\s+(?:my\s+|the\s+)?(?:monthly\s+|spending\s+)*(?:budget|limit)\W*$", re.I)
_LEFT = re.compile(rf"{_LEAD}(?:how much(?: money)?|what)(?:['’]?s| is| do i have)?\s+(?:(?:is\s+)?left|remaining)\s*(?:(?:in|of|from)\s+(?:my\s+|the\s+)?(?:monthly\s+|spending\s+)*budget)(?:\s+(?:this|for this) month)?\W*$", re.I)
_MOST = re.compile(rf"{_LEAD}(?:(?:and\s+)?(?:which|what)(?:\s+(?:one|was|is|expense|did i))*|where did i|on what did i)\s+(?:the\s+|my\s+)?(?:biggest|largest|highest|most expensive|costliest|top|maximum|spend (?:the )?most(?: on)?|cost (?:the )?most)(?:\s+(?:one|expense|spending|cost))?(?:\s+(?P<p1>{_PERIOD}))?\W*$", re.I)
_DRAW = re.compile(rf"{_LEAD}(?:(?:show|draw|make|put|give)\s+(?:me\s+)?(?:it|this|that|them)?\s*(?:as|in|on|into)?\s*(?:an?\s+)?(?:chart|graph)|(?:chart|plot|graph)(?:\s+(?:it|this|that|them))?)\W*$", re.I)
_LIST = re.compile(rf"{_LEAD}show(?: me)?(?: (?:it|them|all|the list|everything))?\W*$", re.I)


def _amount(m: re.Match, tail: str = "") -> tuple[float, str]:
    g = {k: v for k, v in m.groupdict().items()}
    k = (g.get("k" + tail) or "").lower()
    n = float(g["n" + tail].replace(",", "")) * (1e3 if k in ("k", "thousand") else 1e5 if k.startswith("la") else 1e7 if k.startswith("cr") else 1)
    c = (g.get("c" + tail) or g.get("c2" + tail) or "").lower()
    return round(n, 2), "USD" if c in ("$", "usd") or c.startswith("dollar") else "EUR" if c.startswith(("€", "eur")) else "GBP" if c.startswith(("£", "pound", "gbp")) else "INR" if c else ""


def _thing(x: str) -> str:
    x = re.sub(rf"^(?:{_WHEN}\b\s*)+|(?:\s+{_WHEN})+$", "", " ".join(x.split()).strip(" .,;:-!"), flags=re.I)
    x = re.sub(r"^(?:(?:on|for|in|at|to|as|a|an|the|my|some|our|buy(?:ing)?|pay(?:ing)?|get(?:ting)?)\s+)+", "", x, flags=re.I).strip(" .,;:-!")
    return re.sub(r"\s+(?:for|at|on|in|pe|par|ki|ke liye|kosam|was|cost|is|and)$", "", x, flags=re.I)


def _entry(part: str) -> dict | None:
    part = re.sub(rf"^\W*(?:(?:and|also|then|i|we|{_DID})\b\s*)+", "", part.strip(), flags=re.I)
    ms = list(re.finditer(_AMT, part, re.I))
    if len(ms) != 1 or ms[0].start() and re.match(r"[\w.]", part[ms[0].start() - 1]):
        return None
    before, after = part[:ms[0].start()], part[ms[0].end():]
    if _NOT_THING.search(after.strip()) or _NOT_THING.search(before.strip()):
        return None
    a, b = _thing(before), _thing(after)
    x = b if not a else a if not b else f"{a} {b}"
    n, cur = _amount(ms[0])
    if n <= 0 or len(x) > 48 or len(x.split()) > 7 or re.search(r"\d{3}", x):
        return None
    return {"n": n, "cur": cur, "x": x[:1].upper() + x[1:] or "Other"}


def _entries(t: str) -> list[dict] | None:
    """Every part of the message has to be an amount with a thing, or this is more than a note."""
    t = re.sub(r"(?<=\d),(?=\d{2,3}(?!\d))", "", t)
    parts, whole = [p for p in re.split(r"\s*(?:[,;\n]|\band\b|&|\bplus\b|\baur\b)\s*", t, flags=re.I) if p.strip(" .!")], []
    for p in parts:  # "milk and eggs for 60" and "60 on milk and eggs" are one thing each
        has = re.search(r"\d", p)
        if whole and (not re.search(r"\d", whole[-1]) or not has):
            whole[-1] += f" and {p}"
        else:
            whole.append(p)
    got = [_entry(p) for p in whole]
    return got if got and all(got) and len(got) <= 20 else None


def read(text: str, last: bool = False) -> dict | None:
    """What to do with the record, or None if this is about something else. last: the message before was about the record."""
    t = " ".join(text.split()) if "\n" not in text.strip() else text.strip()
    if len(t) > 500 or re.search(r"https?://", t):
        return None
    if m := _BUDGET.match(t):
        n, cur = _amount(m)
        return {"do": "budget", "n": n, "cur": cur}
    for do, rx in (("no budget", _NO_BUDGET), ("left", _LEFT), ("clear", _CLEAR)):
        if rx.match(t):
            return {"do": do}
    if re.match(rf"^\W*(?:(?:please|can you|could you|i want(?: you)? to|help me(?: to)?)\b[\s,]*)*(?:track|keep track of|keep a record of|record|note|manage|monitor)\s+(?:my|our)\s+(?:daily\s+|monthly\s+)?(?:{_REC}|money)(?:\s+(?:every ?day|daily|for me))?\W*$", t, re.I):
        return {"do": "how"}
    if m := _TOTAL.match(t):
        return {"do": "total", "x": (m["x"] or "").strip(), "when": (m["p1"] or m["p2"] or "").lower()}
    if m := _SHOW.match(t) or _WHERE.match(t):
        g = m.groupdict()
        return {"do": "show", "when": (g["p1"] or "").lower(), "draw": bool(g.get("draw") or {g.get("d2"), g.get("d3")} & {"chart", "graph"})}
    if m := _MIXED.match(t):
        p = (m["p"] or "").lower()
        return {"do": "show", "when": "today" if p in ("aaj", "ivala", "ee roju") else "this week" if re.search("haft|varam|week", p) else "", "draw": False}
    if (m := _DROP.match(t)) and m["e"]:
        return {"do": "drop", "x": m["x"]}
    if last:
        if _UNDO.match(t):
            return {"do": "undo"}
        if m := _FIX.match(t):
            n, cur = _amount(m) if m["n"] else _amount(m, "_")
            return {"do": "fix", "n": n, "cur": cur}
        if m := _FIX_ONE.match(t):
            n, cur = _amount(m)
            return {"do": "fix one", "x": m["x"].strip(), "n": n, "cur": cur, "sure": False}
        if _DRAW.match(t) or _LIST.match(t):
            return {"do": "show", "when": "", "draw": bool(_DRAW.match(t))}
        if m := _MOST.match(t):
            return {"do": "most", "when": (m["p1"] or "").lower()}
        if m := _DROP.match(re.sub(r"^\W*(?:(?:no|wait|sorry|oops|actually)\b[\s,]*)+", "", t, flags=re.I)):
            return {"do": "drop", "x": m["x"], "sure": bool(re.search(r"\b(?:one|expense|entry|spending)\W*$", t, re.I))}
        if m := re.match(rf"^\W*(?:and|what about|how about)\s+(?P<p>{_PERIOD})\W*$", t, re.I):
            return {"do": "show", "when": m["p"].lower(), "draw": False}
    if re.search(r"\?", t):
        return None
    if m := _INTO.match(t):
        body = m["x"]
    elif m := _START.match(t) or _NOTE.match(t):
        body = t[m.end():]
    elif m := re.match(r"^\W*(?:(?P<w>aaj|kal|ivala|ninna)\s+)?(?P<x>[a-z][a-z ]{1,24}?)\s+(?:pe|par|me|mein|ki|ku|kosam|ke liye)\s+(?P<a>[^a-z]*\d[\d,.]*\s*(?:rs\.?|rupees|rupaye|rupayalu)?)\s*(?:kharcha?|kharchu)(?:\s+(?:kiya|kiye|hue|hua|ho gaye|ho gaya|ayyindi|ayindi|chesanu|chesa|pettanu))?\W*$", t, re.I):
        body = f"{m['a']} on {m['x']}"
    elif last and re.match(rf"^\W*(?:(?:and|also|plus)\b[\s,]*)*{_BARE_AMT}\s*(?:on|for)\s+\w", t, re.I):
        body = t
    else:
        return None
    if re.match(r"\W*(?:\w+\s+){0,3}?(?:bought|purchased)\b", t, re.I) and not re.search(rf"\b(?:for|at)\s+(?:only\s+|just\s+)?{_BARE_AMT}|{_CUR}\s*\d|\d\s*{_CUR}(?!\w)", t, re.I):
        return None  # "I bought 3 apples"
    got = _entries(body)
    return {"do": "add", "items": got, "said": t} if got else None


def when(said: str, today: dt.date) -> dt.date:
    """The day a note is about. Never one that is still to come."""
    s = said.lower()
    if re.search(r"\bday before yesterday\b", s):
        return today - dt.timedelta(2)
    if re.search(r"\b(?:yesterday|last night|ninna)\b", s):
        return today - dt.timedelta(1)
    if m := re.search(r"\b(?:on|last) ((?:mon|tues|wednes|thurs|fri|satur|sun)day)\b", s):
        back = (today.weekday() - ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"].index(m[1])) % 7
        return today - dt.timedelta(back or 7)
    if (m := re.search(r"\bon (?:the )?(\d{1,2})(?:st|nd|rd|th)?(?: (?:of )?([a-z]{3,9}))?|\bon ([a-z]{3,9}) (\d{1,2})(?:st|nd|rd|th)?\b", s)) and (hit := days.date_of(m[0][3:], today, way=-1)) and hit[0] <= today:
        return hit[0]
    return today


def span(p: str, today: dt.date) -> tuple[dt.date, dt.date, str]:
    """From, to (both included) and how to call it."""
    first = today.replace(day=1)
    if p in ("today", "yesterday"):
        d = today - dt.timedelta(p == "yesterday")
        return d, d, p
    if "week" in p:
        a = today - dt.timedelta(today.weekday())
        return (a, today, "this week") if p.startswith("this") else (a - dt.timedelta(7), a - dt.timedelta(1), "last week")
    if "year" in p:
        return (today.replace(month=1, day=1), today, "this year") if p.startswith("this") else (dt.date(today.year - 1, 1, 1), dt.date(today.year - 1, 12, 31), "last year")
    if re.match(r"(?:last|previous|past) month", p):
        b = first - dt.timedelta(1)
        return b.replace(day=1), b, f"in {b:%B %Y}"
    if m := re.match(r"(?:in|for|during) (?:the )?(?:month of )?([a-z]{3})[a-z]*(?: (\d{4}))?", p):
        i = [x[:3] for x in _MONTHS].index(m[1]) + 1
        a = dt.date(int(m[2]) if m[2] else today.year - (i > today.month), i, 1)
        return a, (a + dt.timedelta(32)).replace(day=1) - dt.timedelta(1), f"in {a:%B %Y}"
    if re.match(r"so far|in total|alto|over|till|until|all|ever", p):
        return dt.date(2000, 1, 1), today, "in total"
    return first, today, "this month"


def kind(x: str) -> str:
    return next((k for k, rx in KINDS if re.search(rf"\b(?:{rx})\b", x, re.I)), "Other")


def _all(rows: list[dict]) -> str:
    """The sum, each currency by itself."""
    by: dict[str, float] = {}
    for r in rows:
        by[r["cur"]] = round(by.get(r["cur"], 0) + r["n"], 2)
    return " and ".join(f"**{money.written(v, c)}**" for c, v in sorted(by.items(), key=lambda p: -p[1])) or "**0**"


class Spent:
    def __init__(self, db, home: str = "in", today: dt.date | None = None):
        self.db, self.cur, self.today = db, {"in": "INR", "us": "USD", "gb": "GBP", "uk": "GBP", "de": "EUR", "fr": "EUR", "es": "EUR", "it": "EUR", "ie": "EUR", "nl": "EUR"}.get(home, "INR"), today or dt.date.today()

    def rows(self, a: dt.date, b: dt.date) -> list[dict]:
        return self.db.all("SELECT * FROM spent WHERE day BETWEEN ? AND ? ORDER BY day, id", a.isoformat(), b.isoformat())

    def any(self) -> bool:
        return bool(self.db.one("SELECT 1 FROM spent LIMIT 1"))

    def _budget(self) -> str:
        if not (b := self.db.get("budget")):
            return ""
        a, z, _ = span("", self.today)
        left = round(b["n"] - sum(r["n"] for r in self.rows(a, z) if r["cur"] == b["cur"]), 2)
        w = lambda v: money.written(v, b["cur"])
        return f"**{w(left)}** of your {w(b['n'])} budget is left for {self.today:%B}." if left >= 0 else f"You are **{w(-left)}** over your {w(b['n'])} budget for {self.today:%B}."

    def _month(self) -> str:
        a, z, _ = span("", self.today)
        return " ".join(x for x in (f"This month so far: {_all(self.rows(a, z))}.", self._budget()) if x)

    def do(self, q: dict) -> str:
        do = q["do"]
        if do == "add":
            day, at = when(q["said"], self.today), time.time()
            for x in q["items"]:
                self.db.run("INSERT INTO spent(day,what,kind,n,cur,created) VALUES(?,?,?,?,?,?)", day.isoformat(), x["x"], kind(x["x"]), x["n"], x["cur"] or self.cur, at)
            said = ", ".join(f"**{x['x']}** {money.written(x['n'], x['cur'] or self.cur)}" for x in q["items"])
            total = f" Together {_all([{**x, 'cur': x['cur'] or self.cur} for x in q['items']])}." if len(q["items"]) > 1 else ""
            return f"Written down{'' if day == self.today else f' for {days.short(day)}'}: {said}.{total}\n\n{self._month()}"
        if do in ("undo", "fix"):
            m = self.db.one("SELECT max(created) AS at FROM spent")
            rows = self.db.all("SELECT * FROM spent WHERE created=?", m["at"]) if m and m["at"] else []
            if not rows:
                return "There is nothing in your spending record to change."
            if do == "fix":
                if len(rows) > 1:
                    return f"Which one? Write, for example, “{rows[0]['what'].lower()} was {q['n']:g}”."
                self.db.run("UPDATE spent SET n=?, cur=? WHERE id=?", q["n"], q["cur"] or rows[0]["cur"], rows[0]["id"])
                return f"Changed: **{rows[0]['what']}** {money.written(q['n'], q['cur'] or rows[0]['cur'])}.\n\n{self._month()}"
            return self._drop(rows)
        if do == "fix one":
            r = next(r for r in self.db.all("SELECT * FROM spent ORDER BY id DESC") if re.search(rf"\b{re.escape(q['x'])}", r["what"], re.I))
            self.db.run("UPDATE spent SET n=?, cur=? WHERE id=?", q["n"], q["cur"] or r["cur"], r["id"])
            return f"Changed: **{r['what']}** {money.written(q['n'], q['cur'] or r['cur'])}, not {money.written(r['n'], r['cur'])}.\n\n{self._month()}"
        if do == "drop":
            rows = [r for r in self.db.all("SELECT * FROM spent ORDER BY id DESC") if re.search(rf"\b{re.escape(q['x'].strip())}", r["what"], re.I)]
            return self._drop(rows[:1]) if rows else f"There is no “{q['x']}” in your spending record."
        if do == "clear":
            n = self.db.one("SELECT count(*) AS n FROM spent")["n"]
            self.db.run("DELETE FROM spent")
            return f"I emptied your spending record. It had {n} {'entry' if n == 1 else 'entries'}." if n else "Your spending record is empty already."
        if do == "how":
            return "Yes. Tell me what you spend, for example “I spent 250 on lunch and 1200 on petrol”, and I write it down, sort it and add it up. “Set my budget to 10000 a month” and “chart my spending” work too. It stays on this computer."
        if do == "budget":
            self.db.set("budget", {"n": q["n"], "cur": q["cur"] or self.cur})
            return f"Your budget is **{money.written(q['n'], q['cur'] or self.cur)}** a month. {self._budget()}"
        if do == "no budget":
            self.db.set("budget", None)
            return "You have no budget any more. Your spending record is still there."
        if do == "left":
            return self._budget() or "You have not set a budget yet. Write, for example, “set my budget to 10000 a month”."
        a, z, name = span(q.get("when") or "", self.today)
        rows = self.rows(a, z)
        if do == "total" and (x := q["x"]):
            only = [r for r in rows if re.search(rf"\b{re.escape(x.rstrip('s'))}", r["what"], re.I) or r["kind"].lower() == x.lower()]
            return f"You spent {_all(only)} on {x} {name}" + (": " + ", ".join(f"{r['what']} {money.written(r['n'], r['cur'])} ({days.short(dt.date.fromisoformat(r['day']))})" for r in only[-12:]) if len(only) > 1 else "") + "." if only else f"There is nothing about {x} in your spending record {name}."
        if not rows:
            return f"There is nothing in your spending record {name}." if self.any() else "You have not told me any spending yet. Write, for example, “I spent 250 on lunch and 1200 on petrol”."
        if do == "most":
            top = max(rows, key=lambda r: (r["cur"] == self.cur, r["n"]))
            return f"**{top['what']}**, {money.written(top['n'], top['cur'])} on {days.short(dt.date.fromisoformat(top['day']))}, is the biggest {name}."
        return self._table(rows, name, self._budget() if name == "this month" else "")

    def has(self, x: str) -> bool:
        return any(re.search(rf"\b{re.escape(x.strip())}", r["what"], re.I) for r in self.db.all("SELECT what FROM spent"))

    def sheet(self, p: str = "") -> str:
        """Every entry in one table, for a file."""
        a, z, name = span(p, self.today)
        rows = self.rows(a, z)
        return f"# Spending {name if name != 'this month' else f'in {self.today:%B %Y}'}\n\n| Date | What | Kind | Amount |\n|---|---|---|---|\n" + "\n".join(f"| {r['day']} | {r['what']} | {r['kind']} | {money.written(r['n'], r['cur'])} |" for r in rows) if rows else ""

    def _drop(self, rows: list[dict]) -> str:
        for r in rows:
            self.db.run("DELETE FROM spent WHERE id=?", r["id"])
        return f"Removed: {', '.join(f'''**{r['what']}** {money.written(r['n'], r['cur'])}''' for r in rows)}.\n\n{self._month()}"

    def _table(self, rows: list[dict], name: str, budget: str = "") -> str:
        out = [f"You spent {_all(rows)} {name}. {budget}".strip()]
        for cur in sorted({r["cur"] for r in rows}, key=lambda c: c != self.cur):
            mine, by = [r for r in rows if r["cur"] == cur], {}
            for r in mine:
                by[r["kind"]] = by.get(r["kind"], 0) + r["n"]
            total = sum(by.values())
            out.append("| Kind | Amount | Share |\n|---|---|---|\n" + "\n".join(f"| {k} | {money.written(round(v, 2), cur)} | {v / total:.0%} |" for k, v in sorted(by.items(), key=lambda p: -p[1])))
        new = rows[-15:][::-1]
        out.append(("**Each one**" if len(rows) <= 15 else f"**The last 15 of {len(rows)}**") + "\n\n" + "\n".join(f"- {days.short(dt.date.fromisoformat(r['day']))}: {r['what']}, {money.written(r['n'], r['cur'])}" for r in new))
        return "\n\n".join(out)
