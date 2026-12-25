"""Goals with a number: "set a goal to read 12 books this year", then "I finished one book". Counted here, with the pace that is still needed. A model asked for this only says that it keeps track."""
import calendar
import datetime as dt
import re
import time

from . import money
from .agent.dates import MONTHS, mentioned

_WORDS = {"a": 1, "an": 1, "one": 1, "another": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_BIG = {"k": 1000, "thousand": 1000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000, "l": 100_000, "crore": 10_000_000, "crores": 10_000_000, "cr": 10_000_000}
_CUR = {"₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "rupees": "INR", "$": "USD", "dollars": "USD", "€": "EUR", "euros": "EUR", "£": "GBP", "pounds": "GBP"}
_PAST = {"ran": "run", "wrote": "write", "written": "write", "lost": "lose", "swam": "swim", "did": "do", "done": "do", "made": "make", "drank": "drink", "learnt": "learn", "paid": "pay", "sold": "sell", "went": "go", "got": "get", "taught": "teach", "slept": "sleep", "won": "win", "gave": "give", "spoke": "speak", "read": "read"}
_ANY = {"finish", "complete", "do", "manage", "reach", "get", "make", "add"}  # "I finished one book" counts for a goal to read books
_NUM = rf"(?P<cur>₹|rs\.?|inr|\$|€|£)?\s*(?P<n>\d[\d,]*(?:\.\d+)?|(?:{'|'.join(_WORDS)})\b)\s*(?P<k>k|thousand|lakhs?|lacs?|l|crores?|cr)?\b"
_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|now|and|so|can you|could you|help me(?: to)?|i (?:want|need|would like)(?: you)? to|let['’]?s)\b[\s,]*)*"
_SET = re.compile(rf"{_L}(?:(?:set|make|add|create|start|keep|have)\s+(?:up\s+)?(?:me\s+|myself\s+)?(?:a\s+|an\s+|my\s+|this\s+)?(?:new\s+|personal\s+|yearly\s+|monthly\s+|weekly\s+)*goals?\s*(?:to|of|for|:|-|that i)?|(?:my\s+)?(?:new\s+)?goal\s*(?:is|:|this (?:year|month|week) is)\s*(?:to\s+)?)\s*(?P<x>.{{3,120}}?)\W*$", re.I)
_WHEN = re.compile(r"\s*,?\s*\b(?:(?P<per>(?:every|each|a|per)\s+(?:day|week|month)|daily|weekly|monthly)|(?P<this>this|next|by the end of (?:the|this)|by end of(?: the| this)?|before the end of (?:the|this)|within (?:the|this))\s+(?P<unit>week|month|year)|(?:in|for|during)\s+(?P<y>20\d\d)|(?:in|within|over)(?: the next)?\s+(?P<c>\d{1,3}|a|one|two|three|six)\s+(?P<u>days?|weeks?|months?|years?)|(?:by|before|until|till|upto|up to)\s+(?P<by>.{3,40}))\s*$", re.I)
_SHOW = re.compile(r"^\W*(?:(?:please|hey|ok(?:ay)?|now|and|so)\b[\s,]*)*(?:(?:(?:show|list|see|check|open|what(?:['’]?s| is| are)|how (?:is|are)|how(?:['’]?s))\s+(?:me\s+)?(?:(?:my|all|the|our|progress (?:on|of|with)|status of)\s+)*(?P<x>[\w ]{2,30}?\s+)?goals?(?:\s+(?:progress|status|going|doing|coming along|looking|so far|now))*)|my\s+(?:(?P<x2>[\w]{2,20})\s+)?goals?(?:\s+(?:progress|status))?|goals?(?:\s+(?:progress|status))?|how am i doing(?:\s+(?:with|on)\s+(?:my\s+)?(?:(?P<x3>[\w ]{2,30}?)\s+)?goals?)|(?:am i )(?:on track|behind|ahead)(?:\s+(?:with|on)\s+(?:my\s+)?(?:(?P<x4>[\w ]{2,30}?)\s+)?goals?)?)\W*$", re.I)
_DROP = re.compile(rf"{_L}(?:delete|remove|drop|cancel|end|stop|clear|give up(?: on)?)\s+(?:(?:my|the|this|that)\s+)*(?P<x>[\w ]{{2,40}}?\s+)?goal(?:\s+(?:to|of|about|for)\s+(?P<x2>.{{2,60}}?))?\W*$", re.I)
_TO = re.compile(rf"{_L}(?P<w>add|count|log|remove|subtract|take away)\s+{_NUM}\s*(?:more\s+)?(?P<unit>[a-z]+(?: [a-z]+)?)?\s*(?:to|for|towards|from|off)\s+(?:my\s+|the\s+)?(?P<x>[\w ]{{2,40}}?\s+)?goal\W*$", re.I)
_DID = re.compile(rf"^\W*(?:(?:yes|yay|ok(?:ay)?|hey|and|also|so|today|just|log(?: that)?|note(?: that)?)\b[\s,!]*)*(?:i\s+)?(?:(?:have|['’]ve|just|already|today|also|now)\s+)*(?P<v>[a-z]+)\s+(?:(?!(?:one|two|three|four|five|six|seven|eight|nine|ten|another|about|around|for)\b)[a-z]+\s+(?:[a-z]+\s+)?)?(?:for\s+)?(?:about\s+|around\s+|my\s+)?{_NUM}\s*(?:more\s+|of my\s+|other\s+)?(?P<unit>[a-z]+(?: [a-z]+)?)?(?P<so>\s+(?:so far|in total|in all|altogether|until now|by now))?(?:\s+(?:today|yesterday|this (?:week|month|morning|evening)|now|already|just now|more))*\W*$", re.I)


def base(verb: str) -> str:
    v = verb.lower()
    if v in _PAST:
        return _PAST[v]
    for end, back in (("ied", "y"), ("ed", ""), ("ing", "")):
        if v.endswith(end) and len(v) > len(end) + 2:
            v = v[:-len(end)] + back
            return v[:-1] if len(v) > 3 and v[-1] == v[-2] and v[-1] not in "lsz" else v
    return v


def one(unit: str) -> str:
    """books and book, kilometres and km are the same thing."""
    w = unit.lower().strip().split(" ")[0]
    w = {"kilometres": "km", "kilometers": "km", "kilometre": "km", "kms": "km", "kilos": "kg", "kgs": "kg", "kilograms": "kg", "hrs": "hour", "hr": "hour", "mins": "minute", "min": "minute"}.get(w, w)
    return w[:-3] + "y" if w.endswith("ies") else w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w) > 3 else w


def alike(a: str, b: str) -> bool:
    """save and saved, practise and practice."""
    a, b = a.rstrip("e"), b.rstrip("e")
    return a == b or len(a) > 4 and a[:-1] == b[:-1]


def _amount(m) -> tuple[float, str]:
    n = m["n"].lower()
    return (_WORDS[n] if n in _WORDS else float(n.replace(",", ""))) * _BIG.get((m["k"] or "").lower(), 1), _CUR.get((m["cur"] or "").lower().strip(), "")


def _span(m, today: dt.date) -> dict | None:
    """{start, until, per} out of "this year", "by 15 March", "a week". None if it can't be made out."""
    last = lambda y, mo: dt.date(y, mo, calendar.monthrange(y, mo)[1])
    ok = lambda until, start=today: {"start": start.isoformat(), "until": until.isoformat(), "per": ""}
    if m["per"]:
        return {"start": today.isoformat(), "until": "", "per": next(p for p in ("day", "week", "month") if p in m["per"].lower().replace("daily", "day"))}
    if m["y"]:
        y = int(m["y"])
        return ok(dt.date(y, 12, 31), max(today, dt.date(y, 1, 1))) if y >= today.year else None
    if m["unit"]:
        ahead, u = m["this"].lower() == "next", m["unit"].lower()
        if u == "year":
            return ok(dt.date(today.year + ahead, 12, 31), dt.date(today.year + 1, 1, 1) if ahead else today)
        if u == "month":
            first = (today.replace(day=1) + dt.timedelta(32)).replace(day=1) if ahead else today
            return ok(last(first.year, first.month), first)
        monday = today + dt.timedelta(7 - today.weekday()) if ahead else today
        return ok(monday + dt.timedelta(6 - monday.weekday()), monday)
    if m["c"]:
        c, u = {"a": 1, "one": 1, "two": 2, "three": 3, "six": 6}.get(m["c"].lower()) or int(m["c"]), m["u"].lower()[0]
        if u in "my":
            k = today.year * 12 + today.month - 1 + c * (12 if u == "y" else 1)
            return ok(dt.date(k // 12, k % 12 + 1, min(today.day, calendar.monthrange(k // 12, k % 12 + 1)[1])))
        return ok(today + dt.timedelta(c * (7 if u == "w" else 1)))
    by = m["by"].lower()
    if days := sorted(mentioned(by, today)):
        return ok(dt.date.fromisoformat(days[0]))
    if "christmas" in by:
        return ok(dt.date(today.year + (today > dt.date(today.year, 12, 25)), 12, 25))
    if mo := re.search(rf"\b({'|'.join(x[:3] for x in MONTHS)})[a-z]*\b(?:\s+(20\d\d))?", by):
        i = next(k for k, x in enumerate(MONTHS, 1) if x.startswith(mo[1]))
        y = int(mo[2]) if mo[2] else today.year + (i < today.month or i == today.month and "end" not in by)
        return ok(last(y, i) if "end" in by else dt.date(y, i, 1)) if y >= today.year else None
    return None


def read(text: str, today: dt.date | None = None) -> dict | None:
    """What stands in the message by itself: a new goal, a look at the goals, or one to drop. Progress needs the goals: see Goals.meant."""
    t, today = " ".join(text.split()), today or dt.date.today()
    if len(t) > 200 or re.search(r"\b(?:football|soccer|hockey|score[ds]?|match|ronaldo|messi|smart goals?|career|sdg|development goals?|your goals?|you)\b", t, re.I):
        return None
    if m := _SHOW.match(t):
        return {"do": "show", "x": next((v.strip() for k, v in m.groupdict().items() if v), "")}
    if (m := _DROP.match(t)) and not _TO.match(t):
        return {"do": "drop", "x": (m["x"] or m["x2"] or "").strip()}
    if not (m := _SET.match(t)):
        return None
    x, span = m["x"].strip(), None
    if w := _WHEN.search(x):
        if not (span := _span(w, today)):
            return {"do": "vague", "x": x}
        x = x[:w.start()].strip()
    if not (g := re.fullmatch(rf"(?P<v>[a-z]+)\s+(?P<o>(?!(?:up|for|at|about|around|down|a|an|one|two|three|four|five|six|seven|eight|nine|ten)\b)[a-z]+(?: [a-z]+)?\s+)?(?:(?:up|for|at least|about|around|down)\s+)*{_NUM}\s*(?P<unit>[a-z%][\w%' -]{{0,40}})?", x, re.I)):
        return {"do": "vague", "x": x}
    n, cur = _amount(g)
    unit = (g["unit"] or "").strip()
    unit = f"{unit} of {g['o'].strip()}" if unit and g["o"] else unit
    if unit.lower() in _CUR:
        unit, cur = "", _CUR[unit.lower()]
    if not 0 < n < 1e12:
        return None
    return {"do": "set", "verb": g["v"].lower(), "n": n, "unit": unit, "cur": cur, **(span or {"start": today.isoformat(), "until": "", "per": ""})}


_NEED = re.compile(r"^\W*(?:(?:and|so|ok(?:ay)?|then|but)\b[\s,]*)*(?:(?:how (?:much|many)|what)(?:\s+(?:more|money))?(?:\s+(?:is|are|do|should|must|does|have|need|needed|required|i|that|it|to|save|put aside|be|left))*\s*(?:(?:per|a|each|every)\s+(?P<s>day|week|month)|(?P<l>left|remaining|to go))|(?P<s2>daily|weekly|monthly)|(?:and\s+)?(?:per|each|every|a)\s+(?P<s3>day|week|month)|(?P<t>am i on track|will i make it|how far am i))(?:\s+(?:then|now|from now(?: on)?))?\W*$", re.I)


def needs(text: str) -> str:
    """Right after a goal: "how much is that per week?" gives week; "how much is left?" and "am i on track?" give all."""
    m = _NEED.match(" ".join(text.split()))
    if not m:
        return ""
    return "all" if m["l"] or m["t"] else {"daily": "day", "weekly": "week", "monthly": "month"}.get((s := (m["s"] or m["s2"] or m["s3"]).lower()), s)


def _n(v: float) -> str:
    return f"{v:,.2f}".rstrip("0").rstrip(".") if v % 1 else f"{int(v):,}"


def _day(d: str, today: dt.date) -> str:
    x = dt.date.fromisoformat(d)
    return f"{x.day} {calendar.month_name[x.month]}" + (f" {x.year}" if x.year != today.year or x.month < today.month else "")


class Goals:
    def __init__(self, db, home: str = "INR", today: dt.date | None = None):
        self.db, self.home, self.today = db, home, today or dt.date.today()

    def all(self) -> list[dict]:
        return self.db.all("SELECT * FROM goals ORDER BY id")

    def named(self, x: str) -> list[dict]:
        words = [w for w in re.findall(r"\w+", x.lower()) if w not in ("my", "the", "goal", "to", "of", "a", "this", "that", "year", "month")]
        return [g for g in self.all() if words and all(any(alike(base(w), base(k)) or one(w) == one(k) for k in re.findall(r"\w+", f"{g['verb']} {g['unit']} {'money' if g['cur'] or g['verb'] == 'save' else ''}")) for w in words)]

    def meant(self, text: str) -> dict | None:
        """"I finished one book", if there is a goal it can count for."""
        t = " ".join(text.split())
        if len(t) > 120 or not (goals := self.all()):
            return None
        if m := _TO.match(t):
            rows = self.named(m["x"] or m["unit"] or "") or (goals if len(goals) == 1 and not m["x"] else [])
            return {"do": "add", "goal": rows[0], "n": _amount(m)[0] * (-1 if m["w"].lower() in ("remove", "subtract", "take away") else 1)} if len(rows) == 1 else None
        if not (m := _DID.match(t)):
            return None
        (n, cur), v, unit = _amount(m), base(m["v"]), one(m["unit"] or "")
        if unit in _CUR or (m["unit"] or "").lower() in _CUR:
            unit, cur = "", _CUR.get(unit) or _CUR[m["unit"].lower()]
        for g in goals:
            same, own = alike(v, base(g["verb"])), one(g["unit"]) if g["unit"] else ""
            if (own and unit == own and (same or v in _ANY)) or (not own and same and not unit):
                return {"do": "total" if m["so"] else "add", "goal": g, "n": n}
        return None

    def done(self, g: dict) -> float:
        start = g["start"]
        if g["per"]:
            t = self.today
            start = (t if g["per"] == "day" else t - dt.timedelta(t.weekday()) if g["per"] == "week" else t.replace(day=1)).isoformat()
        return self.db.one("SELECT coalesce(sum(n),0) n FROM goal_log WHERE goal=? AND day>=?", g["id"], start)["n"]

    def _show(self, g: dict, v: float) -> str:
        return money.written(v, g["cur"]) if g["cur"] else f"{_n(v)} {g['unit']}".strip()

    def title(self, g: dict) -> str:
        when = f" {'a ' if g['per'] else ''}{g['per']}" if g["per"] else f" by {_day(g['until'], self.today)}" if g["until"] else ""
        return f"{g['verb'].capitalize()} {self._show(g, g['n'])}{when}"

    def last(self) -> dict | None:
        """The goal that was set or counted last."""
        r = self.db.one("SELECT goal, created FROM goal_log ORDER BY id DESC LIMIT 1")
        g = max(self.all(), key=lambda g: max(g["created"], r["created"] if r and r["goal"] == g["id"] else 0), default=None)
        return g

    def state(self, g: dict, by: str = "") -> str:
        """How far it is, and what is needed each month, week or day from here. by: the span that was asked for."""
        have = self.done(g)
        left, share = g["n"] - have, f"{min(999, round(100 * have / g['n']))}%"
        out = f"{self._show(g, have) if g['cur'] else _n(have)} of {self._show(g, g['n'])} ({share})"
        if left <= 0:
            return out + ". **Done!**" if not g["per"] else out + f". Done for this {g['per']}." if g["per"] != "day" else out + ". Done for today."
        if not g["until"]:
            return out + f", {self._show(g, left)} to go."
        end, start = dt.date.fromisoformat(g["until"]), dt.date.fromisoformat(g["start"])
        days = (end - self.today).days + 1
        if days <= 0:
            return out + f". The time was up on {_day(g['until'], self.today)}."
        if start > self.today:
            return out + f". It starts on {_day(g['start'], self.today)}."
        span, name = (30.4, "month") if days > 75 else (7, "week") if days > 14 else (1, "day")
        if by:
            span, name = {"month": 30.4, "week": 7, "day": 1}[by], by
        need = left / max(1, days / span)
        need = round(need, 1) if not g["cur"] and need < 20 else float(round(need))
        ought = g["n"] * ((self.today - start).days + 1) / ((end - start).days + 1)
        pace = " You are ahead." if have >= ought * 1.1 and have else " You are behind." if have < ought * .8 and (self.today - start).days >= 7 else ""
        return out + f". {days} day{'s' * (days != 1)} left: that takes about {self._show(g, need) if need else 'a little'} a {name}.{pace}"

    def do(self, q: dict) -> str:
        if q["do"] == "need":
            g = self.last()
            return f"**{self.title(g)}:** {self.state(g, '' if q['by'] == 'all' else q['by'])}"
        if q["do"] == "vague":
            return "Give the goal a number, so that I can count: for example “set a goal to practise guitar 5 hours a week” or “set a goal to save 50,000 by June”."
        if q["do"] == "set":
            cur = q["cur"] or (self.home if q["verb"] in ("save", "earn", "invest", "pay") and not q["unit"] else "")
            same = [g for g in self.all() if g["verb"] == q["verb"] and one(g["unit"] or "x") == one(q["unit"] or "x") and g["per"] == q["per"] and (not g["until"] or g["until"] >= self.today.isoformat())]
            if same:
                self.db.run("UPDATE goals SET n=?, cur=?, start=min(start,?), until=? WHERE id=?", q["n"], cur, q["start"], q["until"], same[0]["id"])
                g = self.db.one("SELECT * FROM goals WHERE id=?", same[0]["id"])
                return f"Changed: **{self.title(g)}**. {self.state(g)}"
            i = self.db.run("INSERT INTO goals(verb,unit,n,cur,start,until,per,created) VALUES(?,?,?,?,?,?,?,?)", q["verb"], q["unit"], q["n"], cur, q["start"], q["until"], q["per"], time.time())
            g = self.db.one("SELECT * FROM goals WHERE id=?", i)
            say = f"{_past(g['verb'])} {self._show(g, 500 if g['cur'] else 2)}" if g["cur"] or g["unit"] else f"{_past(g['verb'])} 2"
            return f"Goal set: **{self.title(g)}**. {self.state(g)}\n\nTell me when you get on, for example “I {say}”. I count it."
        if q["do"] == "undo":
            if r := self.db.one("SELECT id, goal FROM goal_log ORDER BY id DESC LIMIT 1"):
                self.db.run("DELETE FROM goal_log WHERE id=?", r["id"])
                g = self.db.one("SELECT * FROM goals WHERE id=?", r["goal"])
                return f"Taken back. **{self.title(g)}:** {self.state(g)}"
            return "There is nothing to take back."
        if q["do"] in ("add", "total"):
            g = q["goal"]
            n = q["n"] - self.done(g) if q["do"] == "total" else q["n"]
            self.db.run("INSERT INTO goal_log(goal,n,day,created) VALUES(?,?,?,?)", g["id"], n, max(self.today.isoformat(), g["start"]), time.time())
            return f"**{self.title(g)}:** {self.state(g)}"
        rows = self.all()
        if not rows:
            return "You have no goals yet. Say, for example, “set a goal to read 12 books this year”."
        some = self.named(q["x"]) if q["x"] else rows
        if q["do"] == "drop":
            if not q["x"] and len(rows) == 1:
                some = rows
            elif len(some) != 1 or not q["x"]:
                return "Which goal should I delete?\n\n" + "\n".join(f"- {self.title(g)}" for g in rows)
            self.db.run("DELETE FROM goal_log WHERE goal=?", some[0]["id"])
            self.db.run("DELETE FROM goals WHERE id=?", some[0]["id"])
            return f"Deleted: {self.title(some[0])}."
        return "\n".join(f"- **{self.title(g)}:** {self.state(g)}" for g in some or rows)


def _past(v: str) -> str:
    known = {b: a for a, b in _PAST.items() if a not in ("written", "done", "learnt", "got")}
    return known.get(v) or (v + "d" if v.endswith("e") else v[:-1] + "ied" if v.endswith("y") and v[-2:-1] not in "aeiou" else v + "ed")
