"""Shopping, to-do and other lists. The program keeps them: a model says "added to your shopping list" and forgets it with the chat."""
import re
import time

from . import goals

_NAME = r"(?P<name>shopping|grocery|groceries|to[- ]?do|todo|task|tasks|packing|gift|reading|movie|watch|bucket|[a-z]{3,14}(?: [a-z]{3,14})?)"
_LEAD = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|also|then|now|so|can you|could you|will you|i (?:need|want) (?:you )?to)\b[\s,]*)*"
_MY = r"(?:(?:my|our|the|meri|mera|a)\s+)?"
_END = r"(?:\s+(?:please|pls|too|also|as well|now))*[.!\s]*$"
_PUT = r"(?:add|put|include|write(?: down)?|note(?: down)?|enter|save)"
_OFF = r"(?:remove|delete|take|cross|tick|strike|scratch|check|erase)"
_L = rf"{_MY}{_NAME}[ -]?list"
_WAYS = [("add", re.compile(rf"{_LEAD}{_PUT}\s+(?P<x>.+?)\s+(?:to|on|onto|in|into)\s+{_L}{_END}", re.I | re.S)), ("add", re.compile(rf"{_LEAD}{_PUT}\s+(?:to|on|in)\s+{_L}\s*[:,-]?\s+(?P<x>.+?){_END}", re.I | re.S)),
         ("add", re.compile(rf"{_LEAD}(?:save|make|keep|store|put|note|write|turn|use)\s+(?P<x>it|this|that|these|those|them)(?:\s+down)?\s+(?:as|into|in)\s+(?:a\s+|an\s+)?{_L}{_END}", re.I)),
         ("drop", re.compile(rf"{_LEAD}{_OFF}\s+(?:off\s+|out\s+)?(?P<x>.+?)\s+(?:off|from|out of|on|in)\s+(?:of\s+)?{_L}{_END}", re.I | re.S)),
         ("clear", re.compile(rf"{_LEAD}(?:clear|empty|reset|wipe|delete|erase)\s+(?:out\s+)?(?:(?:everything|all)\s+(?:from|on|in)\s+)?{_L}{_END}", re.I)),
         ("show", re.compile(rf"{_LEAD}(?:(?:show|read|see|open|give|tell|check|display)(?: me)?(?: out)?|what(?:['’]?s| is| do i have| all is)?(?: left| there)?(?: (?:on|in))?)\s+{_L}(?:\s+(?:now|please|again))*[?.!\s]*$", re.I)), ("show", re.compile(rf"^\W*(?:my|our|meri)\s+{_NAME}[ -]?list\s*(?:dikhao|batao|please)?[?.!\s]*$", re.I)),
         ("add", re.compile(rf"^\W*{_L}\s+(?:me|mein|mai|lo)\s+(?P<x>.+?)\s+(?:add|daal|dal|jod|likh)(?:\s*(?:karo|kar do|do|lo|dena|cheyyi|chey))?[.!\s]*$", re.I)), ("drop", re.compile(rf"^\W*{_L}\s+(?:se|nundi)\s+(?P<x>.+?)\s+(?:hata|hatao|nikal|nikalo|delete|remove|teesey|teeseyi)(?:\s*(?:karo|kar do|do|dena))?[.!\s]*$", re.I)),
         ("show", re.compile(rf"^\W*{_L}\s+(?:dikhao|batao|me kya(?: kya)? hai|mein kya(?: kya)? hai|chupinchu|cheppu)[?.!\s]*$", re.I))]
_ALL = re.compile(rf"{_LEAD}(?:show(?: me)?|what(?: are)?|which|see|open)\s+(?:all\s+)?(?:(?:of\s+)?my\s+)?lists(?:\s+do i have)?[?.!\s]*$", re.I)
# right after a list was shown or changed
_NEXT = [("add", re.compile(rf"{_LEAD}(?:{_PUT}|plus)\s+(?P<x>.+?)(?:\s+(?:to|on)\s+(?:it|the list|that))?{_END}", re.I | re.S)), ("add", re.compile(r"^\W*(?:and\s+)?(?P<x>[^?]{2,40}?)\s+(?:too|also|as well)[.!\s]*$", re.I)),
         ("drop", re.compile(rf"{_LEAD}(?:{_OFF}(?:\s+(?:off|out))?|(?:i(?:['’]ve| have)?\s+)?(?:already\s+)?(?:got|bought|did|done(?: with)?|finished))\s+(?P<x>.+?)(?:\s+(?:off|from|on)\s+(?:it|the list))?{_END}", re.I)),
         ("clear", re.compile(rf"{_LEAD}(?:clear|empty|delete|wipe)\s+(?:it|the list|everything|all)(?:\s+(?:of it|from it))?{_END}", re.I)), ("show", re.compile(rf"{_LEAD}(?:show(?: me)?(?: it| the list)|(?:what(?:['’]?s| is)(?: left| on it| on the list| still on it)))[?.!\s]*$", re.I))]
_THEM = re.compile(r"\W*(?:(?:all|both)\s+(?:of\s+)?)?(?:these|them|those|this|that|it|all|everything|the (?:items|ingredients|things|list)|(?:these|those|all the|the) (?:items|ingredients|things))\W*", re.I)
_NEED = re.compile(r"^\W*(?:(?:hey|ok(?:ay)?|so|today|tomorrow)[\s,]+)*(?:(?:i|we)(?:['’]ve)?\s+(?:need|want|have|got|must|should)(?:\s+to)?(?:\s+(?:buy|get|pick up|order|pack|do|take|bring))?|(?:things |stuff )?(?:to )?(?:buy|get|pick up|pack|bring|do))\s*:?\s+(?P<x>[^?]{2,300}?)[.!\s]*$", re.I | re.S)
_ELSE = re.compile(r"\b(?:amazon|flipkart|youtube|spotify|netflix|cart|basket|playlist|calendar|reminder|alarm|excel|sheet|python|array|mailing|price|contact|black|white|wish|row|column|column|table|code|website|page)\b", re.I)
_NOT_ONE = {"the", "this", "that", "your", "his", "her", "their", "long", "short", "new", "above", "same", "first", "full", "complete", "linked", "class"}


def _key(name: str) -> str:
    n = " ".join(re.sub(r"^(?:my|our|the)\s+", "", name.lower().replace("-", " ")).split())
    return "shopping" if n in ("shopping", "grocery", "groceries") else "to-do" if n in ("to do", "todo", "task", "tasks") else n


def parts(x: str, key: str, before: str = "") -> list[str]:
    """What to add. "These" are the lines of the answer before."""
    if q := re.fullmatch(r"\s*[“\"]([^“”\"]{2,120})[”\"]\s*", x):  # in quotes it is one thing, also with an "and" in it
        return [q[1].strip()]
    if _THEM.fullmatch(x):
        got = [re.sub(r"[*_`]", "", m).strip() for m in re.findall(r"^\s*(?:[-*•]|\d+[.)])\s+(?:\[.\]\s*)?(.+)$", before, re.M)]
    else:
        got = re.split(r"\s*[,;\n]\s*(?:and\s+)?" + (r"|\s+(?:and|aur|&|\+)\s+" if key != "to-do" else ""), x)
    clean = (re.sub(r"^\W+|[\s.!,;:]+$", "", re.sub(r"^(?:(?:some|a|an|the|and|also)\s+)+", "", g.strip(), flags=re.I))[:120] for g in got)
    return list(dict.fromkeys(g[:1].upper() + g[1:] for g in clean if g))[:40]


def read(text: str, last: str = "") -> dict | None:
    """{do, list, x}, or None if this is about something else. last: the list that the message before was about."""
    t = text.strip()
    if len(t) > 600 or _ELSE.search(t):
        return None
    if _ALL.match(t):
        return {"do": "all", "list": "", "x": ""}
    for do, rx in _WAYS:
        if m := rx.match(t):
            key = _key(m["name"])
            if key.split()[0] in _NOT_ONE or key.split()[-1] in _NOT_ONE:
                if not last or key != "the":
                    continue
                key = last
            return {"do": do, "list": key, "x": m.groupdict().get("x") or ""}
    if last and len(t) <= 200 and "?" not in t.rstrip("?"):
        for do, rx in _NEXT:
            if m := rx.match(t):
                return {"do": do, "list": last, "x": m.groupdict().get("x") or ""}
    return None


_DID = re.compile(r"^\W*(?:(?:ok(?:ay)?|done|yay|finally|hey|and|also|great|good news)\b[\s,.!]*)*i(?:['’]ve|\s+have)?\s+(?:(?:already|just|finally|now)\s+)*(?P<v>[a-z]+)\s+(?P<x>[^?]{2,80}?)(?:\s+(?:already|today|yesterday|just now|now|this morning|last night|finally))*[.!\s]*$", re.I)
_PAST = {"bought": "buy", "sent": "send", "brought": "bring", "took": "take", "told": "tell", "met": "meet", "found": "find", "built": "build", "left": "leave", "fed": "feed", "hung": "hang", "chose": "choose", "sewed": "sew", "put": "put", "cut": "cut", "read": "read", "set": "set"}
_SMALL = set("a an the my our his her their to for of on in at by with and it that this some mr mrs ms".split())
_WHEN = set("today tomorrow tonight monday tuesday wednesday thursday friday saturday sunday morning evening afternoon night week month before after next am pm noon".split())


def _words(s: str) -> set[str]:
    return {re.sub(r"(?<=\w{3})s$", "", w) for w in re.findall(r"[^\W\d_]+", re.sub(r"['’]s\b", "", s.lower()))} - _SMALL


def _names(xs: list[str]) -> str:
    b = [f"**{x}**" for x in xs]
    return b[0] if len(b) == 1 else f"{', '.join(b[:-1])} and {b[-1]}"


class Lists:
    def __init__(self, db):
        self.db = db

    def items(self, key: str) -> list[dict]:
        return self.db.all("SELECT id, text FROM items WHERE list=? ORDER BY id", key)

    def _shown(self, key: str, head: str = "") -> str:
        rows = self.items(key)
        if not rows:
            return f"{head} Your {key} list is empty.".strip()
        return (head + " " if head else "") + f"Your {key} list:\n\n" + "\n".join(f"- {r['text']}" for r in rows)

    def put(self, key: str, xs: list[str]) -> str:
        have = {r["text"].casefold() for r in self.items(key)}
        new = [x for x in xs if x.casefold() not in have]
        for x in new:
            self.db.run("INSERT INTO items(list,text,created) VALUES(?,?,?)", key, x, time.time())
        old = [x for x in xs if x not in new]
        return self._shown(key, " ".join(s for s in (f"Added {_names(new)}." if new else "", f"{_names(old)} {'was' if len(old) == 1 else 'were'} on it already." if old else "") if s))

    def done(self, text: str) -> dict | None:
        """"I paid the electricity bill": the one line of the to-do list that says the same."""
        if len(text) > 120 or not (m := _DID.match(" ".join(text.split()))):
            return None
        v = m["v"].lower()
        verb, x = (_PAST.get(v) or goals.base(v)).rstrip("e"), _words(m["x"])
        hits = []
        for r in self.items("to-do"):
            first, _, rest = r["text"].partition(" ")
            need = _words(rest) - _WHEN
            if x and need and first.lower().rstrip("e") == verb and (x - _WHEN <= need or need <= x) and x & need:
                hits.append(r)
        return hits[0] if len(hits) == 1 else None

    def did(self, text: str) -> str | None:
        if not (hit := self.done(text)):
            return None
        self.db.run("DELETE FROM items WHERE id=?", hit["id"])
        left = len(self.items("to-do"))
        return f"Done, so I took {_names([hit['text']])} off your to-do list. {f'{left} thing' + 's' * (left != 1) + (' is' if left == 1 else ' are') + ' left on it.' if left else 'It is empty now.'}"

    def do(self, q: dict, before: str = "", asked: str = "") -> str:
        """before: the answer that "these" points to. asked: the message before it, such as "I need to buy rice, dal and oil"."""
        key, do = q["list"], q["do"]
        if do == "all":
            rows = self.db.all("SELECT list, count(*) AS n FROM items GROUP BY list ORDER BY list")
            return "Your lists:\n\n" + "\n".join(f"- **{r['list'].capitalize()}**: {r['n']} item{'s' * (r['n'] != 1)}" for r in rows) if rows else "You have no lists yet. Write, for example, “add milk to my shopping list”."
        have = {r["text"].casefold(): r for r in self.items(key)}
        if do == "add":
            xs = parts(q["x"], key, before)
            if not xs and _THEM.fullmatch(q["x"]) and (m := _NEED.match(asked)):
                xs = parts(m["x"], key)
            if not xs:
                return f"What should I add to your {key} list?"
            return self.put(key, xs)
        if do == "clear":
            self.db.run("DELETE FROM items WHERE list=?", key)
            return f"I emptied your {key} list. It had: {', '.join(r['text'] for r in have.values())}." if have else f"Your {key} list is empty already."
        if do == "drop":
            gone, missing = [], []
            for x in [q["x"].strip()] if q["x"].strip().casefold() in have else parts(q["x"], key):
                hit = have.get(x.casefold())
                near = [r for t, r in have.items() if re.search(rf"\b{re.escape(x.casefold())}\b", t)] if not hit else [hit]
                (gone if len(near) == 1 else missing).append(near[0] if len(near) == 1 else x)
            for r in gone:
                self.db.run("DELETE FROM items WHERE id=?", r["id"])
            return self._shown(key, " ".join(s for s in (f"Removed {_names([r['text'] for r in gone])}." if gone else "", f"I can't tell which one {_names(missing)} is." if missing else "") if s))
        return self._shown(key)
