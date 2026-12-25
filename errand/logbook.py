"""Things measured again and again: "I weigh 72 kg today", "I walked 5 km", "slept 7 hours", "my sugar is 110". Kept by the program and shown over time. These are about the user's health, so no model gets to see them."""
import datetime as dt
import re
import time

from . import days, spent

# key: (name, unit, other units with their factor, added up over days?, what is likely, words of the question)
THINGS = {
    "weight": ("Weight", "kg", {"lb": .45359237, "lbs": .45359237, "pounds": .45359237, "pound": .45359237}, False, (2, 400), r"weigh\w*"),
    "walk": ("Walking", "km", {"miles": 1.609344, "mile": 1.609344, "mi": 1.609344, "m": .001}, True, (.05, 100), r"walk\w*"),
    "run": ("Running", "km", {"miles": 1.609344, "mile": 1.609344, "mi": 1.609344, "m": .001}, True, (.05, 200), r"run\w*|ran|jog\w*"),
    "cycle": ("Cycling", "km", {"miles": 1.609344, "mile": 1.609344, "mi": 1.609344}, True, (.1, 600), r"cycl\w*"),
    "steps": ("Steps", "steps", {}, True, (10, 200000), r"steps?(?: did i (?:do|take|walk|make))?"),
    "sleep": ("Sleep", "hours", {"minutes": 1 / 60, "min": 1 / 60, "mins": 1 / 60}, True, (.1, 24), r"sle(?:ep|pt|eping)"),
    "study": ("Study", "hours", {"minutes": 1 / 60, "min": 1 / 60, "mins": 1 / 60}, True, (.05, 24), r"stud(?:y|ied|ying)"),
    "gym": ("Exercise", "minutes", {"hours": 60, "hour": 60, "hrs": 60, "hr": 60, "h": 60}, True, (1, 1440), r"exercis\w*|work(?:ed)? ?outs?|gym|yoga|train(?:ed|ing)"),
    "water": ("Water", "glasses", {"litres": 4, "liters": 4, "litre": 4, "liter": 4, "l": 4, "bottles": 4, "bottle": 4, "ml": .004}, True, (.2, 60), r"water(?: did i (?:drink|have))?"),
    "pages": ("Reading", "pages", {}, True, (1, 3000), r"read(?:ing)?|pages?"),
    "sugar": ("Blood sugar", "mg/dL", {"mmol/l": 18.0182, "mmol": 18.0182}, False, (20, 900), r"(?:blood )?sugar|glucose"),
    "pulse": ("Pulse", "bpm", {}, False, (25, 260), r"pulse|heart ?rate"),
    "bp": ("Blood pressure", "mmHg", {}, False, (50, 280), r"bp|blood ?pressure"),
}
_N = r"(?P<n>\d{1,3}(?:,\d{3})+|\d{1,6}(?:\.\d{1,2})?)"
_DAY = r"(?:today|yesterday|this (?:morning|afternoon|evening)|last night|now|right now|just now|on (?:mon|tues|wednes|thurs|fri|satur|sun)day|on (?:the )?\d{1,2}(?:st|nd|rd|th)?(?: (?:of )?[a-z]{3,9})?)"
_L = rf"^\W*(?:(?:please|hey|ok(?:ay)?|so|and|also|{_DAY})\b[\s,]*)*(?:(?:log|note(?: down)?|record|write down|add|save|track)\s+(?:that\s+)?)?"
_E = rf"(?:\s+(?:{_DAY}|already|in total|so far))*[.!\s]*$"
_KM, _H = r"(?P<u>kms?|kilomet(?:er|re)s?|miles?|mi|steps|m)\b", r"(?P<u>hours?|hrs?|h|minutes?|mins?)\b"
_SAY = [("weight", rf"{_L}(?:i\s+(?:now\s+)?weigh(?:ed)?|(?:my\s+)?(?:body\s*)?weight(?:\s+(?:is|was|=|:))?(?:\s+now)?)\s*:?\s*{_N}\s*(?P<u>kgs?|kilos?|lbs?|pounds?)?{_E}"),
        ("walk", rf"{_L}i(?:['’]ve| have| just)*\s+walked\s+(?:for\s+)?(?:about\s+|around\s+)?{_N}\s*{_KM}{_E}"), ("run", rf"{_L}i(?:['’]ve| have| just| went for a)*\s+(?:ran|jogged|run of)\s+(?:about\s+|around\s+)?{_N}\s*{_KM}{_E}"), ("cycle", rf"{_L}i(?:['’]ve| have| just)*\s+cycled\s+(?:about\s+|around\s+)?{_N}\s*{_KM}{_E}"),
        ("steps", rf"{_L}(?:i(?:['’]ve| have| just)*\s+(?:did|done|made|took|got|walked)\s+|my\s+steps(?:\s+are|:)?\s*)?{_N}\s*(?P<u>steps){_E}"),
        ("sleep", rf"{_L}(?:i(?:['’]ve| have| only| just)*\s+(?:slept|got)|my sleep(?:\s+was|:)?)\s+(?:for\s+)?(?:only\s+|about\s+|around\s+)?{_N}\s*{_H}(?P<of>\s+of sleep)?{_E}"),
        ("study", rf"{_L}i(?:['’]ve| have| just)*\s+studied\s+(?:(?P<x>[a-z ]{{2,24}}?)\s+)?(?:for\s+)?(?:about\s+|around\s+)?{_N}\s*{_H}{_E}"),
        ("gym", rf"{_L}(?:i(?:['’]ve| have| just)*\s+(?:exercised|worked out|trained|did (?:yoga|exercise|a workout|gym))|gym|yoga|workout|exercise)\s+(?:for\s+)?(?:about\s+|around\s+)?{_N}\s*{_H}{_E}"),
        ("water", rf"{_L}(?:i(?:['’]ve| have| just)*\s+(?:drank|drunk|had)\s+)?(?:about\s+|around\s+)?{_N}\s*(?P<u>glass(?:es)?|cups?|bottles?|lit(?:re|er)s?|l|ml)\s+(?:of\s+)?water{_E}"),
        ("pages", rf"{_L}i(?:['’]ve| have| just)*\s+read\s+(?:about\s+|around\s+)?{_N}\s*(?P<u>pages?)(?:\s+of\s+[\w '’-]{{2,40}}?)?{_E}"),
        ("bp", rf"{_L}(?:my\s+)?(?:bp|blood\s*pressure)(?:\s+(?:is|was|=|:))?\s*:?\s*(?P<n>\d{{2,3}})\s*(?:/|over|by)\s*(?P<n2>\d{{2,3}})\s*(?:mm\s?hg)?{_E}"),
        ("sugar", rf"{_L}(?:my\s+)?(?:(?:fasting\s+)?(?:blood\s+)?(?:sugar|glucose)(?:\s+level)?)(?:\s+(?:is|was|=|:))?\s*:?\s*{_N}\s*(?P<u>mg/?dl|mmol(?:/l)?)?{_E}"),
        ("pulse", rf"{_L}(?:my\s+)?(?:pulse|heart\s*rate)(?:\s+(?:is|was|=|:))?\s*:?\s*{_N}\s*(?P<u>bpm)?{_E}")]
_SPAN = spent._PERIOD
_W = "|".join(f"(?P<{k}>{v[5]})" for k, v in THINGS.items())
_SHOW = re.compile(rf"^\W*(?:(?:please|can you|hey|ok|and|now)\b[\s,]*)*(?:(?:show|see|give|open|check|display|what(?:['’]?s| is| was| are)|(?P<draw>chart|plot|graph|draw))(?:\s+me)?(?:\s+(?:a |the )?(?P<d2>chart|graph|history|log|record|list)(?:\s+of)?)?\s+my\s+(?:{_W})(?:\s+(?:log|history|record|chart|graph|progress|readings?|levels?|over time))*|my\s+(?:{re.sub('P<(\\w+)>', r'P<\1_1>', _W)})\s+(?:log|history|record|(?P<d3>chart|graph)|progress|readings|over time)|how\s+(?:has|did|is)\s+my\s+(?:{re.sub('P<(\\w+)>', r'P<\1_2>', _W)})\s+(?:chang\w+|develop\w*|go(?:ing|ne)?|do(?:ing|ne)?|been)|how\s+(?:much|many|far|long)\s+(?:(?:steps|pages|hours)\s+)?(?:did|have|do)\s+i\s+(?:{re.sub('P<(\\w+)>', r'P<\1_3>', _W)}|(?:drink|drunk|drank)\s*(?P<water_4>water)?)|how\s+(?:much|many)\s+(?:{re.sub('P<(\\w+)>', r'P<\1_5>', _W)}))(?:\s+(?P<p>{_SPAN}))?\W*$", re.I)
_UNDO = re.compile(r"^\W*(?:(?:please|no|wait|sorry|oops)\b[\s,]*)*(?:undo(?: (?:it|that|this))?|(?:remove|delete|cancel)\s+(?:it|that|this|the last(?: one)?))\W*$", re.I)
_DRAW = spent._DRAW
_CLEAR = re.compile(rf"^\W*(?:please\s+)?(?:clear|delete|empty|erase|reset)\s+(?:all\s+(?:of\s+)?)?my\s+(?:{_W})\s+(?:log|history|record|readings?|data|entries)\W*$", re.I)


_OKAY = re.compile(r"^\W*(?:(?:and|so|but|ok)\b[\s,]*)*(?:(?:is|was)\s+(?:it|that|this|my \w+(?: \w+)?)\s+(?:too\s+|very\s+|a\s+)?(?:high|low|normal|ok(?:ay)?|good|bad|fine|dangerous|healthy|safe|a problem|serious|much|in range)(?:\s+(?:or\s+\w+|for me|level|value))*|should i (?:be )?(?:worry|worried)(?: about (?:it|that|this))?|what does (?:it|that|this) mean)\W*$", re.I)


_TRACK = re.compile(r"^\W*(?:(?:please|can you|could you|i want(?: you)? to|help me(?: to)?)\b[\s,]*)*(?:track|keep track of|keep a (?:log|record) of|log|record|monitor)\s+my\s+(?P<x>[a-z ]{2,20}?)(?:\s+(?:every ?day|daily|for me|over time))?\W*$", re.I)


def takes_back(text: str) -> bool:
    """"Undo that", "no, remove it"."""
    return bool(_UNDO.match(" ".join(text.split())))


def means(what: str, n: float, n2: float | None = None, fasting: bool = False) -> tuple[bool, str]:
    """(worth saying at once, what the value means). The limits are the usual ones for adults (WHO)."""
    doctor = " This is general information, not a diagnosis."
    if what == "bp":
        low = n2 or 0
        if n >= 180 or low >= 120:
            return True, "**That is very high.** Rest for five minutes and measure again. If it stays this high, get medical help today. With chest pain, trouble breathing, weakness, or trouble seeing or speaking, call emergency services now (112 in India)."
        if n >= 140 or low >= 90:
            return True, "That is high: 140/90 or more counts as high blood pressure when it is measured on different days. Measure again at rest, and show a doctor the values." + doctor
        if n < 90 or n2 and low < 60:
            return True, "That is on the low side (below 90/60). Without complaints it is often harmless. With dizziness or fainting, see a doctor." + doctor
        return False, ("That is a little above the best range, which is below 120/80." if n >= 120 or low >= 80 else "That is in the normal range (below 120/80).") + doctor
    if what == "sugar":
        if n < 70:
            return True, "**That is low** (below 70 mg/dL). Take something with quick sugar now, such as half a glass of juice or three spoons of sugar in water, and measure again after 15 minutes. If it stays low, or with confusion or drowsiness, get medical help at once."
        if n >= 300:
            return True, "**That is very high.** Drink water and call a doctor today. With vomiting, stomach pain, fast breathing or drowsiness, go to a hospital now."
        if n >= 200 or fasting and n >= 126:
            return True, "That is high. A value of 200 mg/dL or more at any time, or 126 or more before eating, should be checked by a doctor soon. If you already have diabetes, follow the plan your doctor gave you." + doctor
        return False, "Usual values are 70 to 99 mg/dL before eating and below 140 two hours after eating." + (" Before eating, 100 to 125 is above the usual range." if 100 <= n < 126 else "") + doctor
    if what == "pulse":
        if n > 120 or n < 40:
            return True, "At rest, 60 to 100 is usual for adults. If you were resting, measure again. If it stays like this, or with dizziness, chest pain or trouble breathing, get medical help." + doctor
        return False, "At rest, 60 to 100 is usual for adults. People who train a lot can be lower." + doctor
    if what == "weight":
        return False, f"That depends on your height. Write, for example, “BMI for {_num(n)} kg and 170 cm”."
    return False, ""


def read(text: str, last: str = "") -> dict | None:
    """last: the thing that the message before was about."""
    t = " ".join(text.split())
    if len(t) > 160:
        return None
    if last and _UNDO.match(t):
        return {"do": "undo", "what": last}
    if (m := _TRACK.match(t)) and (k := next((k for k, v in THINGS.items() if re.fullmatch(v[5], m["x"], re.I)), "")):
        return {"do": "how", "what": k}
    if last in ("bp", "sugar", "pulse", "weight") and _OKAY.match(t):
        return {"do": "means", "what": last}
    if last and _DRAW.match(t):
        return {"do": "show", "what": last, "when": "", "draw": True}
    if re.match(r"^\W*how (?:much|many)\b", t, re.I) and not re.search(r"\bi\b", t, re.I):
        return None  # "how many steps are in a mile"
    named = lambda m: next((re.sub(r"_\d$", "", k) for k, v in m.groupdict().items() if v and re.sub(r"_\d$", "", k) in THINGS), "")
    if (m := _CLEAR.match(t)) and named(m):
        return {"do": "clear", "what": named(m)}
    if (m := _SHOW.match(t)) and named(m):
        return {"do": "show", "what": named(m), "when": (m["p"] or "").lower(), "draw": bool(m["draw"] or m["d3"] or (m["d2"] or "").lower() in ("chart", "graph"))}
    if "?" in t:
        return None
    for key, rx in _SAY:
        if m := re.match(rx, t, re.I):
            g, (_, unit, others, _, (low, high), _) = m.groupdict(), THINGS[key]
            u = (g.get("u") or "").lower()
            if key == "sleep" and re.search(r"\bgot\b", t, re.I) and not g.get("of"):
                return None
            if u == "steps" and key != "steps":
                key, (_, unit, others, _, (low, high), _) = "steps", THINGS["steps"]
            n = float(m["n"].replace(",", "")) * others.get(u, 1)
            if not low <= n <= high:
                return None
            return {"do": "add", "what": key, "n": round(n, 2), "n2": float(g["n2"]) if g.get("n2") else None, "said": t}
    return None


def _num(v: float) -> str:
    return f"{v:,.2f}".rstrip("0").rstrip(".")


class Log:
    def __init__(self, db, today: dt.date | None = None):
        self.db, self.today = db, today or dt.date.today()

    def _with(self, what: str, n: float, n2: float | None = None) -> str:
        return f"{_num(n)}/{_num(n2)}" if n2 else f"{_num(n)} {THINGS[what][1].removesuffix('s') if n == 1 and THINGS[what][1].endswith('s') else THINGS[what][1]}"

    def _called(self, what: str, n: float, n2: float | None = None) -> str:
        return self._with(what, n, n2) if what == "steps" else f"{THINGS[what][0]} {self._with(what, n, n2)}"

    def about(self, what: str, text: str) -> str:
        """"What should I eat?", right after a high value: the question with what it is about in it, so that nobody recommends sweets. The value itself is not in it."""
        r = self.db.one("SELECT * FROM log WHERE what=? ORDER BY id DESC", what) if what in ("bp", "sugar") else None
        if not r or len(text.split()) > 9 or not re.match(r"^\W*(?:(?:and|so|ok|then)\b[\s,]*)*(?:what|which|how|can|should|is|are|any|give|suggest|tell)\b", text, re.I) or not re.search(r"\b(?:eat|food|diet|drink|avoid|do|reduce|lower|control|fruits?|rice|exercise|tips?|bring|meals?|breakfast|lunch|dinner)\b", text, re.I):
            return ""
        state = ("high" if r["n"] >= 126 else "low" if r["n"] < 70 else "") if what == "sugar" else "high" if r["n"] >= 140 or (r["n2"] or 0) >= 90 else "low" if r["n"] < 90 else ""
        return f"{text.strip().rstrip('?.! ')} with {state} blood {'sugar' if what == 'sugar' else 'pressure'}?" if state else ""

    def _example(self, what: str) -> str:
        return {"weight": "I weigh 72 kg", "bp": "my BP is 120/80", "sugar": "my sugar is 110", "pulse": "my pulse is 72", "steps": "I did 8000 steps", "water": "I drank 3 glasses of water", "sleep": "I slept 7 hours", "study": "I studied for 2 hours", "gym": "I exercised for 30 minutes", "pages": "I read 20 pages"}.get(what, f"I {'ran' if what == 'run' else what + 'ed' if what == 'walk' else 'cycled'} 5 km")

    def rows(self, what: str, a: str = "0", b: str = "9") -> list[dict]:
        return self.db.all("SELECT * FROM log WHERE what=? AND day BETWEEN ? AND ? ORDER BY day, id", what, a, b)

    def do(self, q: dict) -> str:
        what = q["what"]
        name, unit, _, adds, _, _ = THINGS[what]
        if q["do"] == "add":
            day = spent.when(q["said"], self.today) if not (what == "sleep" and "last night" in q["said"].lower()) else self.today
            old = [r for r in self.rows(what) if r["day"] < day.isoformat()][-1:]
            self.db.run("INSERT INTO log(what,n,n2,day,created) VALUES(?,?,?,?,?)", what, q["n"], q["n2"], day.isoformat(), time.time())
            out = f"Written down{'' if day == self.today else f' for {days.short(day)}'}: **{self._called(what, q['n'], q['n2'])}**."
            if adds:
                mon = self.today - dt.timedelta(self.today.weekday())
                now, week = sum(r["n"] for r in self.rows(what, day.isoformat(), day.isoformat())), sum(r["n"] for r in self.rows(what, mon.isoformat(), self.today.isoformat()))
                return out + (f" That makes {self._with(what, round(now, 2))} that day." if now != q["n"] else "") + (f" This week: {self._with(what, round(week, 2))}." if week != now else "")
            now, note = means(what, q["n"], q["n2"], "fasting" in q["said"].lower())
            if now:
                return f"{out}\n\n{note}"
            if old and not q["n2"] and (gap := round(q["n"] - old[0]["n"], 2)):
                return f"{out} That is {self._with(what, abs(gap))} {'more' if gap > 0 else 'less'} than on {days.short(dt.date.fromisoformat(old[0]['day']))}."
            return out + (f" On {days.short(dt.date.fromisoformat(old[0]['day']))} it was {self._with(what, old[0]['n'], old[0]['n2'])}." if old else "")
        if q["do"] == "how":
            return f"Yes. Tell me each time, for example “{self._example(what)}”, and I write it down with the day. “Show my {name.lower()}” shows it over time. It stays on this computer."
        if q["do"] == "means":
            r = self.db.one("SELECT * FROM log WHERE what=? ORDER BY id DESC", what)
            return f"{name} {self._with(what, r['n'], r['n2'])}: {means(what, r['n'], r['n2'])[1]}" if r else f"There is nothing in your {name.lower()} log."
        if q["do"] == "undo":
            r = self.db.one("SELECT * FROM log WHERE what=? ORDER BY id DESC", what)
            self.db.run("DELETE FROM log WHERE id=?", r["id"] if r else 0)
            return f"Taken back: {self._called(what, r['n'], r['n2'])}." if r else f"There is nothing about {name.lower()} to take back."
        if q["do"] == "clear":
            n = len(self.rows(what))
            self.db.run("DELETE FROM log WHERE what=?", what)
            return f"I deleted your {name.lower()} log. It had {n} {'entry' if n == 1 else 'entries'}." if n else f"There is nothing in your {name.lower()} log."
        a, b, said = spent.span(q["when"], self.today) if q["when"] else (dt.date(2000, 1, 1), self.today, "")
        rows = self.rows(what, a.isoformat(), b.isoformat())
        if not rows:
            example = self._example(what)
            return f"There is nothing about {name.lower()} written down{' ' + said if said else ' yet'}. Write, for example, “{example}”."
        by: dict[str, list] = {}
        for r in rows:
            v = by.setdefault(r["day"], [0, None])
            v[0], v[1] = (round(v[0] + r["n"], 2), None) if adds else (r["n"], r["n2"])
        days_, total = list(by.items()), round(sum(v[0] for v in by.values()), 2)
        head = f"**{name}{' ' + said if said else ''}**: " + (f"{self._with(what, total)} in {len(by)} day{'s' * (len(by) != 1)}, {self._with(what, round(total / len(by), 1))} a day on average." if adds else f"{self._with(what, *days_[-1][1])} on {days.short(dt.date.fromisoformat(days_[-1][0]))}" + (f", {self._with(what, abs(gap))} {'more' if gap > 0 else 'less'} than on {days.short(dt.date.fromisoformat(days_[0][0]))}." if len(by) > 1 and (gap := round(days_[-1][1][0] - days_[0][1][0], 2)) and what != "bp" else "."))
        cut = days_[-31:]
        d = lambda x: f"{dt.date.fromisoformat(x):%-d %b}" + (f" {x[:4]}" if cut[0][0][:4] != self.today.isoformat()[:4] else "")
        table = "| Day | Upper | Lower |\n|---|---|---|\n" + "\n".join(f"| {d(k)} | {_num(v[0])} | {_num(v[1] or 0)} |" for k, v in cut) if what == "bp" else f"| Day | {name} ({unit}) |\n|---|---|\n" + "\n".join(f"| {d(k)} | {_num(v[0])} |" for k, v in cut)
        return f"{head}\n\n{table}"
