"""The Home page. Panels: small live tiles that the user asks for in words, such as the weather, a list, a counter or any question that is asked again by itself. Cards: what needs a decision now, each with a button that does it.

No program is written for a panel. It is made of ready blocks: a list, what is coming up, a counter for each day, a small app to write into (`mini.py`), or a question. A question has its own chat, so a panel can be talked to, and everything that asks first there asks first here."""
import datetime as dt
import json
import re
import time

from . import lists, logbook, loops, mini, once, owed, spent, watch
from .agent import dates
from .learn.builder import _ELSEWHERE

STALE = 600  # seconds after which an answer that needs no AI is worked out again when Home is opened
_LEAD = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|now|can you|could you|will you|i (?:want|need) you to|i (?:want|need|would like))\b[\s,]*)*"
_TILE = r"(?:panel|tile|widget)"
_MAKE = re.compile(rf"{_LEAD}(?:(?:make|create|build|add|show|put|set up|start|give)\s+(?:me\s+)?)?(?:a|an|the|another|one)?\s*(?:new\s+|small\s+|home\s+)*{_TILE}\b(?:\s+(?:on|to|in|for)\s+(?:my\s+)?(?:home|start)(?:\s*(?:page|screen))?)?\s*(?:[:,-]|\b(?:that|which)\s+(?:shows?|has|tells(?: me)?|gives(?: me)?|counts|tracks)\b|\b(?:showing|with|for|of|about|where i|so (?:that )?i can|to (?:show|see))\b)?\s*(?P<x>\S.{{1,300}})$", re.I | re.S)
_NAMED = re.compile(rf"{_LEAD}(?:make|create|build|add|show|put|set up)\s+(?:me\s+)?(?:a|an|my|the)\s+(?P<x>[\w ]{{3,60}}?)\s+{_TILE}\W*$", re.I)
_PIN = re.compile(rf"{_LEAD}(?:(?:pin|put|keep|add|save|show)\s+(?:this|that|it|this answer|the answer)\s+(?:on|to|in)\s+(?:my\s+|the\s+)?(?:home|start)(?:\s*(?:page|screen))?|pin\s+(?:this|that|it)(?:\s+(?:answer|please|now))?|(?:make|turn)\s+(?:a panel (?:of|from|out of) (?:this|that|it)|(?:this|that|it) into a panel))\W*$", re.I)
_PUT = re.compile(rf"{_LEAD}(?:pin|put|keep|show(?:\s+me)?)\s+(?P<x>.{{3,200}}?)\s+(?:on|to|in)\s+(?:my|the)\s+(?:home|start)(?:\s*(?:page|screen))?\W*$", re.I | re.S)
_COUNTER = re.compile(rf"{_LEAD}(?:make|create|build|add|start|give me|set up)\s+(?:me\s+)?(?:a|an|my)\s+(?P<x>[a-z ]{{0,30}}?)\s*(?:tracker|counter)(?:\s+(?:for|of)\s+(?P<y>[\w ]{{3,60}}))?\W*$", re.I)
_TRACKS = re.compile(r"^\W*(?:to\s+)?(?:(?:keep )?track(?:ing)?(?: of)?|count(?:ing)?|log(?:ging)?)\s+(?:how (?:many|much|often)\s+)?(?:times\s+)?(?:my\s+|the\s+)?(?P<x>.+)$|^(?P<y>[\w ]{2,40}?)\s+(?:tracker|counter)(?:\s+(?:for|of)\s+(?P<z>.+))?$", re.I)
_LOOKED_UP = re.compile(r"\b(?:prices?|orders?|parcel|package|delivery|flights?|trains?|scores?|match|stocks?|shares?|rates?|news|weather|gold|bitcoin|crypto|followers|subscribers|views)\b", re.I)
_LATER = re.compile(r"^\W*(?:(?:my|the|all|upcoming|next|coming)\s+)*(?:reminders?|timers?|alarms?|loops?|scheduled tasks?|what(?:['’]?s| is) (?:next|coming up|coming|due))(?:\s+(?:and|&)\s+(?:reminders?|timers?|alarms?|loops?))?\W*$", re.I)
_LIST = re.compile(r"^\W*(?:my\s+|the\s+|our\s+)?(?P<name>[a-z][a-z -]{1,28}?)[ -]?list\W*$", re.I)
_UNTIL = re.compile(r"^\W*(?:a\s+)?(?:count ?down(?:\s+(?:to|till?|until|for))?|(?:the\s+)?(?:number of\s+)?days\s+(?:left\s+)?(?:to|till?|until|before))\s+(?P<x>.+)$", re.I)
_ASKS = re.compile(r"^\W*(?:what|who|when|where|which|why|how|is|are|do|does|did|will|can|should|give|tell|show|find|search|check|list|compare|open|look|summari[sz]e|get|write|make|top|best|latest news|news|weather|convert|\d)", re.I)


# what is mostly needed before such a day
_HELPS = [(r"\b(?:birthday|anniversary|wedding)\b", ("Write a message", "Write a short, warm message for this")), (r"\b(?:flight|train|bus|trip|travel\w*|vacation|holiday)\b", ("What should I pack?", "Make me a short packing list and what to check before leaving, for this")),
          (r"\b(?:exam|test|quiz)\b", ("Make a study plan", "Make me a simple study plan for the days until this")), (r"\binterview\b", ("Help me prepare", "Give me ten likely questions and how to prepare, for this")), (r"\b(?:doctor|dentist|hospital|appointment|check-?up)\b", ("What should I ask?", "What should I bring and ask, for this"))]


_BARE = re.compile(r"^\W*(?:the|this|that|my|it|these|those)\s*(?:list|items?|things)?\W*$", re.I)
_DAILY = re.compile(rf"{_LEAD}(?:help me\s+(?:to\s+)?)?(?:(?:keep\s+)?track(?:\s+of)?|count|log)\s+(?:my|how (?:many|much|often)(?=.*\b(?:i|we)\b))\s+(?P<x>[^.?!]{{3,80}})\W*$", re.I)
_HABIT = re.compile(r"\b(?:water|glass(?:es)?|cups?|coffees?|teas?|(?:push|pull|sit)[ -]?ups?|squats?|pages?|pills?|tablets?|cigarettes?|workouts?|meditat\w+|habits?|walks?|smok\w+)\b", re.I)
_PER_DAY = re.compile(r"\b(?:(?:a|per|each|every)\s+day|daily|today)\b", re.I)
_NO_COUNT = re.compile(r"\b(?:expens\w*|spend\w*|budget|money|sales|location|phone|period|cycle|weight|sleep|mood|calories|time|progress|investments?|portfolio|shipment|courier|bus|cab|package|bills?|words?|file|document|pdf|text)\b", re.I)


def read(text: str, last: str = "", country: str = "", box: bool = False) -> dict | None:
    """What kind of panel is asked for: {kind, title, ...}. {"pin": True} for the last answer. None if this is about something else. last: the list that was spoken about, for "put the list on my home page"."""
    t = " ".join(text.split())
    if len(t) > 360 or _ELSEWHERE.search(t):
        return None
    if _PIN.match(t):
        return {"pin": True}
    if own := mini.read(t, country, box):  # a small app to write into
        return {"kind": "app", **own} if "wish" in own else {"kind": "app", "title": own["title"], "plan": own}
    if m := _COUNTER.match(t):
        x = m["y"] or m["x"]
        if _LOOKED_UP.search(m["x"]) and m["y"]:  # "a price tracker for the iPhone 17"
            return what(f"the {m['x'].strip()} of {m['y'].strip()}")
        return _count(x) if x.strip() and not _LOOKED_UP.search(x) and x.strip().lower() not in ("word", "character", "letter", "new", "visitor", "point of sale") else None
    if (m := _DAILY.match(t)) and (_HABIT.search(m["x"]) or _PER_DAY.search(m["x"])) and not _LOOKED_UP.search(m["x"]) and not _NO_COUNT.search(m["x"]):  # "track my water, 8 glasses a day"
        return _count(m["x"])
    m = _MAKE.match(t) or _NAMED.match(t) or _PUT.match(t)
    if m and _BARE.match(m["x"]):
        return _list(last) if last and "list" in m["x"].lower() else {"pin": True}
    return what(m["x"]) if m else None


def _list(name: str) -> dict:
    return {"kind": "list", "title": f"{name.capitalize()} list", "list": name}


def _title(s: str) -> str:
    s = " ".join(re.sub(r"[*_`#<>\[\]]", "", s).split()).strip(" .,:;!?-")
    s = re.sub(r"^(?:what(?:['’]?s| is| are)|how much (?:is|are))\s+(?=(?:the|my|today)\b)", "", s, flags=re.I)
    s = re.sub(r"^(?:(?:please|show|give|tell|find|check|search|look up|get)\s+(?:me\s+)?)?(?:(?:the|my|a|an)\s+)?", "", s, flags=re.I) or s
    return (s[:1].upper() + s[1:])[:46].strip()


def _count(x: str) -> dict:
    goal = int(m[1]) if (m := re.search(r"\b(\d{1,3})\b", x)) and int(m[1]) else 0
    x = x.split(",")[0] if len(x.split(",")[0].strip()) > 2 else x
    x = re.sub(r"\b\d{1,3}\b|\b(?:every|each|per|a)\s+day\b|\bdaily\b|\b(?:i|we)\s+(?:drink|do|did|have|had|take|took|eat|ate|read|walk)\b|\btimes\b|\bup to\b|\bwith\b.*$", " ", x, flags=re.I)
    return {"kind": "count", "title": _title(x) or "Counter", "goal": goal}


def what(x: str) -> dict | None:
    x = x.strip(" .!")
    if len(x) < 2:
        return None
    if _LATER.match(x):
        return {"kind": "later", "title": "Coming up"}
    if (m := _LIST.match(x)) and (q := lists.read(f"show my {m['name']} list")):
        return _list(q["list"])
    if (m := _TRACKS.match(x)) and not _LOOKED_UP.search(x):
        return _count(m["x"] or m["z"] or m["y"])
    own = re.sub(r"^(?:the|a|an)\s+(?:chart|graph)\s+of\s+", "", re.sub(r"^my\s+", "", re.sub(r"\s+(?:chart|graph|log|history|record)$", "", x, flags=re.I), flags=re.I), flags=re.I)
    own = re.sub(r"^my\s+", "", own, flags=re.I)
    if re.fullmatch(r"goals?(?: progress)?", own, re.I):
        return {"kind": "ask", "title": "My goals", "ask": "show my goals", "often": None}
    if spent.read(f"show my {own}") or logbook.read(f"show my {own}"):  # what the program keeps itself
        return {"kind": "ask", "title": _title(own), "ask": f"chart my {own}", "often": None}
    often = loops.read(f"check {x}")
    ask = re.sub(r"^check ", "", often["task"], flags=re.I) if often else x
    title = _title(ask)
    if m := _UNTIL.match(ask):
        title, ask = _title(m["x"]), f"how many days until {m['x']}"
    elif re.match(r"\W*(?:the|my|today['’]?s?|current|live|a|an)\b", ask, re.I) and not re.search(r"\b(?:weather|news|headlines)\b", ask, re.I):
        ask = f"{'Give me' if re.match(r'\W*(?:a|an)\b', ask, re.I) else 'What is'} {ask}"
    elif not _ASKS.match(ask) and len(ask.split()) < 7 and _LOOKED_UP.search(ask) and not re.search(r"\b(?:weather|news)\b", ask, re.I):
        ask = f"What is the {ask} now?" if not re.search(r"\btoday\b", ask, re.I) else f"What is the {ask}?"
    return {"kind": "ask", "title": title, "ask": ask, "often": {k: often[k] for k in ("every", "at", "day")} if often else None}


class Panels:
    def __init__(self, core):
        self.core, self.db, self.minis = core, core.db, mini.Minis(core.db)

    # ---- making and changing them
    def add(self, p: dict, pinned: list[dict] | None = None) -> dict:
        if self.db.one("SELECT count(*) n FROM panels")["n"] >= 24:
            raise ValueError("Home is full: 24 panels. Delete one first.")
        if p["kind"] in ("list", "later") and (r := self.db.one("SELECT id FROM panels WHERE kind=? AND list=?", p["kind"], p.get("list", ""))):
            return self.one(r["id"])
        now = time.time()
        if p["kind"] == "app":
            p = {**p, "ask": json.dumps(p["plan"], ensure_ascii=False)}
        i = self.db.run("INSERT INTO panels(kind,title,ask,mode,list,goal,place,created) VALUES(?,?,?,?,?,?,?,?)", p["kind"], p["title"], p.get("ask", ""), p.get("mode", "auto"), p.get("list", ""), p.get("goal", 0), now, now)
        if p["kind"] == "ask":
            chat = self._chat(i, p["title"])
            if pinned:  # the answer is there already
                q = self.db.run("INSERT INTO messages(chat_id,role,content,meta,created) VALUES(?,?,?,?,?)", chat, "user", p["ask"], json.dumps({"loop": -i}), pinned[0]["created"])
                self.db.run("INSERT INTO messages(chat_id,role,content,meta,created) VALUES(?,?,?,?,?)", chat, "assistant", pinned[1]["content"], json.dumps({**pinned[1]["meta"], "re": q}), pinned[1]["created"])
            if p.get("often"):
                self.every(i, p["often"], at_once=not pinned)
            elif not pinned:
                self.refresh(i)
        self.core.emit("home")
        return self.one(i)

    def _chat(self, i: int, title: str) -> int:
        now = time.time()
        chat = self.db.run("INSERT INTO chats(title,created,updated) VALUES(?,?,?)", title, now, now)
        self.db.run("UPDATE panels SET chat=? WHERE id=?", chat, i)
        return chat

    def row(self, i: int) -> dict:
        if not (r := self.db.one("SELECT * FROM panels WHERE id=?", i)):
            raise ValueError("This panel is gone.")
        return r

    def of(self, chat: int) -> dict | None:
        return self.db.one("SELECT * FROM panels WHERE chat=?", chat)

    def refresh(self, i: int) -> None:
        p = self.row(i)
        if p["kind"] != "ask" or p["chat"] in self.core.turns:
            return
        chat = p["chat"] if p["chat"] and self.db.one("SELECT 1 FROM chats WHERE id=?", p["chat"]) else self._chat(i, p["title"])
        self._tidy(chat)
        self.core.send(chat, p["ask"], p["mode"], loop=-i)

    def renew(self, reads) -> None:
        """Something in a record of the program changed: the tiles that show it follow at once."""
        for p in self.db.all("SELECT id, ask FROM panels WHERE kind='ask'"):
            if (q := reads(p["ask"])) and q["do"] in ("show", "all", "one", "total", "left", "most"):
                self.refresh(p["id"])

    def _tidy(self, chat: int) -> None:
        """Only the last three times it was asked stay in its chat. What the user wrote there stays."""
        for m in [m for m in self.core.messages(chat) if m["role"] == "user" and m["meta"].get("loop")][:-3]:
            for a in self.core.messages(chat):
                if a["id"] == m["id"] or a["meta"].get("re") == m["id"]:
                    self.db.run("DELETE FROM messages WHERE id=?", a["id"])

    def every(self, i: int, often: dict | None, at_once: bool = False) -> None:
        """A panel that is brought up to date by itself is an ordinary loop in its own chat."""
        p = self.row(i)
        if p["kind"] != "ask":
            raise ValueError("This panel is always up to date.")
        self.db.run("DELETE FROM loops WHERE chat_id=?", p["chat"])
        if often:
            now, x = time.time(), {**often, "every": max(900, often["every"])}  # not more often than every 15 minutes: each time costs a search or a model
            self.db.run("INSERT INTO loops(chat_id,task,mode,every,at,day,next,created) VALUES(?,?,?,?,?,?,?,?)", p["chat"], p["ask"], p["mode"], x["every"], x["at"], x["day"], loops.following(x, now), now)
        self.core.emit("loops")
        self.core.emit("home")
        if at_once:
            self.refresh(i)

    def delete(self, i: int) -> None:
        p = self.row(i)
        self.db.run("DELETE FROM panels WHERE id=?", i)
        self.db.run("DELETE FROM ticks WHERE panel=?", i)
        self.db.run("DELETE FROM entries WHERE panel=?", i)
        if p["chat"]:
            self.db.run("DELETE FROM chats WHERE id=?", p["chat"])
        self.core.emit("home")

    def first(self, i: int) -> None:
        self.db.run("UPDATE panels SET place=(SELECT min(place) FROM panels)-1 WHERE id=?", self.row(i)["id"])
        self.core.emit("home")

    def tick(self, i: int, n: int) -> None:
        if self.row(i)["kind"] != "count":
            raise ValueError("This panel does not count.")
        day = time.strftime("%Y-%m-%d")
        self.db.run("INSERT INTO ticks(panel,day,n) VALUES(?,?,?) ON CONFLICT(panel,day) DO UPDATE SET n=max(0, min(9999, n+excluded.n))", i, day, max(-99, min(99, n)) if self.db.one("SELECT 1 FROM ticks WHERE panel=? AND day=?", i, day) else max(0, min(99, n)))
        self.core.emit("home")

    # ---- small apps to write into
    def app(self, i: int) -> dict:
        if (p := self.row(i))["kind"] != "app":
            raise ValueError("Nothing can be written into this panel.")
        return p

    async def design(self, wish: str, old: dict | None = None, country: str = "") -> dict:
        """A plan for a small app, drawn up by a model and then checked. It holds fields and figures only, never a program."""
        ask = wish if not old else f"The plan now:\n{json.dumps(old, ensure_ascii=False)}\n\nChange it as follows, and keep the ids of all fields that stay: {wish}"
        got, _ = await self.core.router.structured("chat", [{"role": "system", "content": mini.PLAN + f"\nMoney is in {mini.money(country)}."}, {"role": "user", "content": ask}], mini.SHAPE, max_tokens=900)
        return mini.clean(got)

    async def make(self, p: dict, country: str = "") -> dict:
        """The panel, after a model has drawn up the plan if there is none yet."""
        if p["kind"] == "app" and "plan" not in p:
            plan = await self.design(p["wish"], country=country)
            p = {"kind": "app", "title": plan["title"], "plan": plan}
        return self.add(p)

    async def change(self, i: int, text: str, country: str = "") -> None:
        old = self.minis.plan(self.app(i))
        text = " ".join(str(text).split())[:300]
        if len(text) < 3:
            raise ValueError("Write what to change, for example: add a notes field.")
        new = mini.change(old, text, country) or await self.design(text, old, country)
        self.db.run("UPDATE panels SET ask=?, title=? WHERE id=?", json.dumps(new, ensure_ascii=False), new["title"], i)
        self.core.emit("home")

    def back(self, i: int, plan: str) -> None:
        """The plan as it was before a change."""
        self.db.run("UPDATE panels SET ask=?, title=? WHERE id=?", plan, json.loads(plan)["title"], self.app(i)["id"])
        self.core.emit("home")

    def ask(self, i: int, text: str) -> int:
        """A question about what is written in it, in a chat of its own."""
        p, text = self.app(i), " ".join(str(text).split())[:500]
        if not text:
            raise ValueError("Write a question first.")
        chat = p["chat"] if p["chat"] and self.db.one("SELECT 1 FROM chats WHERE id=?", p["chat"]) else self._chat(i, p["title"])
        return self.core.send(chat, text, "chat")

    def about(self, chat: int) -> str:
        """For the model: what is in the small app that this chat belongs to."""
        p = self.db.one("SELECT * FROM panels WHERE chat=? AND kind='app'", chat)
        return mini.note(self.minis.plan(p), self.minis.rows(p["id"]), dt.date.today()) if p else ""

    # ---- what they show
    def one(self, i: int, whole: bool = False) -> dict:
        return self._shown(self.row(i), whole)

    def all(self, wake: bool = False) -> list[dict]:
        out = [self._shown(p) for p in self.db.all("SELECT * FROM panels ORDER BY place, id")]
        for p in out:
            if wake and p.get("quick") and not p["busy"] and (time.time() - p["at"] > STALE or time.localtime(p["at"])[:3] != time.localtime()[:3]):
                self.refresh(p["id"])
        return out

    def _shown(self, p: dict, whole: bool = False) -> dict:
        out = {k: p[k] for k in ("id", "kind", "title", "chat", "goal")}
        if p["kind"] == "app":
            return {**out, **self.minis.shown(p, whole)}
        if p["kind"] == "list":
            return {**out, "list": p["list"], "items": lists.Lists(self.db).items(p["list"])}
        if p["kind"] == "later":
            mine = "SELECT chat FROM panels WHERE chat IS NOT NULL"
            rows = self.db.all(f"SELECT * FROM loops WHERE active=1 AND chat_id NOT IN ({mine}) ORDER BY next LIMIT 7")
            from .core import REMIND
            return {**out, "later": [{"id": r["id"], "chat": r["chat_id"], "next": r["next"], "text": (m[1].strip() if (m := REMIND.match(r["task"])) else watch.in_short(r) if r["until"] else r["task"])[:120], "often": loops.in_words(r) if r["every"] else ""} for r in rows]}
        if p["kind"] == "count":
            have, now = {r["day"]: r["n"] for r in self.db.all("SELECT day, n FROM ticks WHERE panel=? ORDER BY day DESC LIMIT 400", p["id"])}, time.localtime()
            days = [time.strftime("%Y-%m-%d", time.localtime(time.mktime((now[0], now[1], now[2] - d, 12, 0, 0, 0, 0, -1)))) for d in range(400)]
            good = [have.get(d, 0) >= max(1, p["goal"]) for d in days]
            run = next((k for k, ok in enumerate(good[1:]) if not ok), 399) + good[0]  # today still counts if it is not done yet
            return {**out, "week": [{"day": d, "n": have.get(d, 0)} for d in days[6::-1]], "streak": run}
        ms = self.core.messages(p["chat"]) if p["chat"] else []
        asked = {m["id"] for m in ms if m["role"] == "user" and m["meta"].get("loop")}
        got = [m for m in ms if m["role"] == "assistant" and m["meta"].get("re") in asked]
        good = next((m for m in reversed(got) if not m["meta"].get("error") and not m["meta"].get("stopped") and m["meta"].get("status", "done") in ("done", "")), None) or next((m for m in reversed(got) if not m["meta"].get("error")), None)
        x = self.db.one("SELECT * FROM loops WHERE chat_id=? AND active=1", p["chat"])
        return {**out, "ask": p["ask"], "chart": good["meta"].get("chart") if good else None, "text": good["content"] if good else "", "at": good["created"] if good else 0, "busy": p["chat"] in self.core.turns, "often": loops.in_words(x) if x else "", "next": x["next"] if x else None,
                "trouble": got[-1]["content"][:200] if got and got[-1]["meta"].get("error") else "", "quick": bool(good) and not any(good["meta"].get(k) for k in ("run", "model", "read"))}

    # ---- one step ahead: dates in what the user told, and rain in a forecast that is here already. Nothing is looked up for it
    def ahead(self) -> list[dict]:
        now, out = time.time(), []
        today = dt.date.fromtimestamp(now)
        for r in self.db.all("SELECT id, text FROM memories ORDER BY id DESC LIMIT 200"):
            text = " ".join(r["text"].split())
            days = dates.mentioned(re.sub(r"\b(?:to-?day|tonight|tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)days?)\b", " ", text, flags=re.I), today)  # "tomorrow" in a note is long past
            day = dt.date.fromisoformat(min(days)) if days else None
            if day is None or re.search(r"\bborn\b", text, re.I) or not 0 <= (left := (day - today).days) <= 7:
                continue
            say = "Today" if not left else "Tomorrow" if left == 1 else f"In {left} days"
            eve = dt.datetime.combine(day - dt.timedelta(1), dt.time(19)).timestamp()
            at = eve if eve > now + 1800 else dt.datetime.combine(day, dt.time(8)).timestamp()
            do = [next((b for rx, b in _HELPS if re.search(rx, text, re.I)), None), {"label": f"Remind me {'the evening before' if at == eve else 'in the morning'}", "remind": {"at": at, "text": text[:140]}} if at > now + 60 else None]
            if do[0]:
                do[0] = {"label": do[0][0], "chat": None, "say": f"{do[0][1]} ({text[:140]})"}
            out.append((left, {"key": f"ahead:{r['id']}:{day}", "kind": "ahead", "title": f"{say}: {text[:110]}", "text": f"{day:%A}, {day.day} {day:%B}" if left > 1 else "", "do": [d for d in do if d]}))
        for m in self.db.all("SELECT content, created FROM messages WHERE role='assistant' AND created>? AND meta LIKE '%\"weather\"%' AND content LIKE '%chance of rain%' ORDER BY id DESC LIMIT 1", now - 20 * 3600):
            for word, y, rain in re.findall(r"\b(Today|Tomorrow), ([^:\n]+): [^\n]*?(\d+)% chance of rain", m["content"]):
                day = dt.date.fromtimestamp(m["created"]) + dt.timedelta(word == "Tomorrow")
                at = dt.datetime.combine(day, dt.time(8)).timestamp()
                if int(rain) >= 60 and day >= today and (day > today or dt.datetime.fromtimestamp(now).hour < 17):
                    out.append((0, {"key": f"ahead:rain:{day}", "kind": "ahead", "title": f"Rain is likely {'today' if day == today else 'tomorrow'}: {rain}%", "text": m["content"].split("\n")[0].strip("* "), "do": [{"label": "Remind me of the umbrella at 8", "remind": {"at": at, "text": "to take an umbrella"}}] if at > now + 60 else []}))
                    break
        return [c for _, c in sorted(out, key=lambda x: x[0])][:3]

    def remind(self, at: float, text: str) -> int:
        """A reminder from a card, in a chat of its own."""
        now, text = time.time(), " ".join(text.split())[:200]
        if not text or not now < at < now + 370 * 86400:
            raise ValueError("That time is over already.")
        chat = self.db.run("INSERT INTO chats(title,created,updated) VALUES(?,?,?)", f"Reminder: {re.sub(r'^to ', '', text)}"[:48], now, now)
        lid = self.db.run("INSERT INTO loops(chat_id,task,mode,every,next,created) VALUES(?,?,'auto',0,?,?)", chat, f"remind me {text}", at, now)
        self.core.add_message(chat, "assistant", f"I will remind you **{once.spoken(at)}**: “{re.sub(r'^to ', '', text)}”. Errand has to be open then.", loop=lid)
        self.core.emit("chats")
        self.core.emit("loops")
        return chat

    # ---- cards: what needs a decision now
    def cards(self) -> list[dict]:
        now, out = time.time(), []
        off = self.db.get("cards_off", {})
        mine = "SELECT chat FROM panels WHERE chat IS NOT NULL"
        for f in self.db.all("SELECT id, title, what FROM features WHERE status='draft' ORDER BY id DESC LIMIT 2"):
            out.append({"key": f"feature:{f['id']}", "kind": "feature", "title": f"I wrote a new feature: {f['title']}", "text": f["what"], "do": [{"label": "Add it", "feature": f["id"]}, {"label": "Look at it", "view": "improve"}]})
        if n := self.db.one("SELECT count(*) n FROM flash WHERE due<=?", dt.date.fromtimestamp(now).isoformat())["n"]:
            names = [r["title"] for r in self.db.all("SELECT DISTINCT d.title FROM flash f JOIN decks d ON d.id=f.deck WHERE f.due<=? ORDER BY f.due LIMIT 3", dt.date.fromtimestamp(now).isoformat())]
            out.append({"key": f"flash:{dt.date.fromtimestamp(now)}", "kind": "flash", "title": f"{n} flashcard{'s' * (n != 1)} to go over today", "text": ", ".join(names), "do": [{"label": "Start", "chat": None, "say": "Revise my flashcards"}]})
        for x in self.db.all("SELECT * FROM loops WHERE until IS NOT NULL AND active=0 ORDER BY id DESC LIMIT 5"):
            m = self.db.one("SELECT id, content, created FROM messages WHERE chat_id=? AND content LIKE '**It has happened:%' AND created>? ORDER BY id DESC LIMIT 1", x["chat_id"], now - 3 * 86400)
            if m and json.loads(self.db.one("SELECT meta FROM messages WHERE id=?", m["id"])["meta"]).get("loop") == x["id"]:
                out.append({"key": f"watch:{x['id']}:{m['id']}", "kind": "watch", "title": watch.in_short(x)[:110], "text": (re.search(r"What I found: “(.+?)”", m["content"]) or ["", ""])[1], "do": [*([{"label": "Open the page", "url": url}] if (url := self._page(x["chat_id"])) else []), {"label": "Read more", "chat": x["chat_id"]}]})
        for r in self.db.all(f"SELECT m.id, m.chat_id, m.meta, m.created, c.title FROM messages m JOIN chats c ON c.id=m.chat_id WHERE m.id IN (SELECT max(id) FROM messages GROUP BY chat_id) AND m.role='assistant' AND m.created>? AND m.meta LIKE '%\"signin\"%' AND m.chat_id NOT IN ({mine}) ORDER BY m.id DESC LIMIT 3", now - 3 * 86400):
            to = json.loads(r["meta"]).get("signin")
            if to and not self.db.one("SELECT 1 FROM signed WHERE account=? AND host=? AND at>?", to["account"], to["address"], r["created"]):
                out.append({"key": f"signin:{r['id']}", "kind": "signin", "title": f"Waiting for your sign-in at {to['address'].removeprefix('www.').removeprefix('accounts.')}", "text": r["title"], "do": [{"label": "Sign in", "signin": to}, {"label": "Open the errand", "chat": r["chat_id"]}]})
        for u in self.core.for_you()["undone"]:
            if not self.db.one("SELECT 1 FROM panels WHERE chat=?", u["chat"]):
                last = self.db.one("SELECT max(id) i FROM messages WHERE chat_id=?", u["chat"])["i"]
                out.append({"key": f"undone:{u['chat']}:{last}", "kind": "undone", "title": "Not finished", "text": u["task"], "do": [{"label": "Try again", "chat": u["chat"], "say": self.db.one("SELECT task FROM runs WHERE chat_id=? ORDER BY id DESC LIMIT 1", u["chat"])["task"]}, {"label": "Open the errand", "chat": u["chat"]}]})
        return [c for c in self.ahead() + out if c["key"] not in off][:6]

    def _page(self, chat: int) -> str:
        links = next((m["meta"]["links"] for m in reversed(self.core.messages(chat)) if m["meta"].get("links")), [])
        url = str(links[0].get("url") or "") if links else ""
        return url if re.match(r"https?://", url) else ""

    def put_away(self, key: str) -> None:
        now = time.time()
        self.db.set("cards_off", {**{k: t for k, t in self.db.get("cards_off", {}).items() if now - t < 30 * 86400}, str(key)[:80]: now})
        self.core.emit("home")
