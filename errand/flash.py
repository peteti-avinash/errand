"""Flashcards: "make flashcards on French words", from a file, from the answer above, or the user's own pairs. This program decides when each card comes back: tomorrow, then after longer and longer breaks as long as it is known."""
import datetime as dt
import re
import time

MOST, ROUND = 30, 20
STEPS = [1, 3, 7, 14, 30, 60, 120]  # days until a card comes back, by how often it was known in a row
_L = r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|now|and|can you|could you|will you|i (?:want|need)(?: you)?(?: to)?|let['’]?s|let me|help me)\b[\s,]*)*"
_C = r"(?:flash ?-?cards?|study cards?|memory cards?|revision cards?)"
_MAKE = re.compile(rf"{_L}(?:(?:make|create|give|prepare|generate|write|turn|get)\s+(?:me\s+|us\s+)?)?(?:(?P<it>this|that|it|these|the (?:above|answer|text|file|pdf|notes?))\s+(?:in)?to\s+)?(?:an?\s+|some\s+|the\s+|a set of\s+|a deck of\s+)?(?P<n>\d{{1,2}}\s+)?(?P<w>(?:[\w-]+\s+){{0,3}}?){_C}(?:\s+(?:on|about|from|of|for|out of|to learn|with|covering)\s+(?P<x>.{{2,300}}?))?\s*(?::\s*(?P<own>.+))?\W*$", re.I | re.S)
_GO = re.compile(rf"{_L}(?:(?:revise|review|practi[sc]e|study|repeat|go (?:over|through)|start|do|open|test me (?:on|with)|quiz me (?:on|with)|continue(?: with)?)\s+(?:(?:my|the|all|due|today['’]?s|some)\s+)*(?:(?P<x>.{{2,60}}?)\s+)?{_C}(?:\s+(?:on|about|for|of)\s+(?P<x2>.{{2,60}}?))?(?:\s+(?:today|now|again|due|due today|for today))*|(?:which|what|how many)\s+{_C}\s+(?:are|is|do i have)\s*(?:due|left|to (?:do|revise|review))?(?:\s+(?:today|now))?)\W*$", re.I)
_ALL = re.compile(rf"{_L}(?:show|list|see|what are|which are|do i have)\s*(?:me\s+)?(?:(?:my|all|the|any|saved)\s+)*{_C}(?:\s+(?:decks?|sets?))?\W*$|^\W*(?:my\s+)?{_C}\W*$", re.I)
_DROP = re.compile(rf"{_L}(?:delete|remove|throw away|clear)\s+(?:(?:my|the|all)\s+)*(?P<x>.{{2,60}}?)?\s*{_C}(?:\s+(?:on|about|for|of)\s+(?P<x2>.{{2,60}}?))?\W*$", re.I)
_IT = re.compile(r"^(?:it|this|that|these|those|the (?:above|answer|text|file|pdf|document|page|notes?|chapter|same)|(?:this|that) \w+|above|my notes)$", re.I)
_NOT = re.compile(r"\b(?:app|apps|website|online|software|printer|template|how (?:do|to)|what (?:is|are) (?:an? |the )?flash\w*|best|buy|code|python|javascript|html|sd card|camera)\b", re.I)


def pairs(text: str) -> list[dict]:
    """"apple - seb, dog - kutta": the user's own cards, if every part is a pair."""
    parts = [p.strip() for p in re.split(r"\n+" if "\n" in text.strip() else r"\s*;\s*" if ";" in text else r"\s*,\s*", text.strip()) if p.strip()]
    got = [re.split(r"\s+[-–—=:]\s+|\s*[=]\s*|:\s+", re.sub(r"^(?:\d+[.)]|[-*•])\s+", "", p), maxsplit=1) for p in parts]
    return [{"front": a.strip(), "back": b.strip()} for a, b in got if a.strip() and b.strip()][:100] if len(got) >= 2 and all(len(g) == 2 for g in got) else []


def read(text: str) -> dict | None:
    """{do: make|go|all|drop, …}, or None if this is about something else."""
    t = text.strip()
    line = " ".join(t.split())
    if len(t) > 6000 or not re.search(_C, line, re.I) or _NOT.search(line[:200]):
        return None
    if len(line) <= 160:
        if _ALL.match(line):
            return {"do": "all"}
        for do, rx in (("go", _GO), ("drop", _DROP)):
            if m := rx.match(line):
                x = re.sub(r"^(?:my|the|all)\b\s*", "", (m["x"] or m["x2"] or "").strip(), flags=re.I)
                return {"do": do, "x": "" if x.lower() in ("due", "today's", "all", "my") else x}
    if m := _MAKE.match(t):
        w = re.sub(r"\b(?:good|simple|easy|hard|short|quick|small|few|new|more|nice|of|study|a|an|the|some)\b\s*", "", m["w"] or "", flags=re.I).strip()
        x = " ".join((m["x"] or "").split()).strip(" .!?")
        own = pairs(m["own"] or "") if m["own"] else []
        if m["own"] and not own:
            x = " ".join(f"{x} {m['own']}".split())
        if re.match(r"make|create|give|prepare|generate|write|turn|get", re.sub(_L, "", line, flags=re.I), re.I) or x or w or own:
            return {"do": "make", "n": max(2, min(MOST, int(m["n"] or 10))), "about": "" if m["it"] or _IT.match(x) else " ".join(p for p in (w, x) if p), "own": own}
    return None


SHAPE = {"type": "object", "additionalProperties": False, "required": ["title", "cards"], "properties": {"title": {"type": "string", "description": "2 to 5 words"}, "cards": {"type": "array", "minItems": 2, "maxItems": 40, "items": {
    "type": "object", "additionalProperties": False, "required": ["front", "back"], "properties": {"front": {"type": "string", "description": "one question, word or name"}, "back": {"type": "string", "description": "the answer, as short as possible"}}}}}}
WRITE = ("Write flashcards for learning. Each card asks for exactly one thing, and its back holds only the answer, in under 20 words. The front must be clear on its own, without the other cards or the text: never \"the river listed\" or \"in the text\". Spread the cards over the whole subject. No two cards about the same fact, and nothing that changes from year to year. "
         "For words of a language: the foreign word on the front, its meaning on the back with a very short example. Write in simple English, unless another language is asked for.")
CHECK = "Check these flashcards. Give the numbers of all cards whose answer is wrong, or whose answer you are not completely sure of. An empty list if all are right."
DOUBTS = {"type": "object", "additionalProperties": False, "required": ["wrong"], "properties": {"wrong": {"type": "array", "items": {"type": "integer"}}}}


def sound(got: dict) -> list[dict]:
    """Cards with two sides that differ, each front once."""
    out, seen = [], set()
    for c in got.get("cards") or []:
        try:
            a, b = (" ".join(str(c[k]).split()) for k in ("front", "back"))
        except (KeyError, TypeError):
            continue
        k = re.sub(r"\W+", "", a.lower())
        if a and b and k not in seen and a.lower() != b.lower() and len(a) <= 300 and len(b) <= 400:
            seen.add(k or a)
            out.append({"front": a, "back": b})
    return out


def sheet(cards: list[dict]) -> str:
    return "\n".join(f"{i}. {c['front']} → {c['back']}" for i, c in enumerate(cards, 1))


def table(cards: list[dict]) -> str:
    """The cards as text: what is copied or put into a file."""
    cell = lambda s: s.replace("|", "\\|")
    return "| Front | Back |\n|---|---|\n" + "\n".join(f"| {cell(c['front'])} | {cell(c['back'])} |" for c in cards)


def in_days(day: str, today: dt.date | None = None) -> str:
    n = (dt.date.fromisoformat(day) - (today or dt.date.today())).days
    return "today" if n <= 0 else "tomorrow" if n == 1 else f"in {n} days" if n < 60 else f"in {round(n / 30)} months"


class Flash:
    def __init__(self, db):
        self.db = db

    def add(self, title: str, cards: list[dict]) -> tuple[str, list[dict]]:
        """Puts cards into the deck of that name. A front that is there already is not added twice."""
        title = " ".join(title.split())[:60].strip(" .") or "My cards"
        title = title[0].upper() + title[1:]
        old = self.db.one("SELECT id, title FROM decks WHERE lower(title)=lower(?)", title)
        deck = old["id"] if old else self.db.run("INSERT INTO decks(title,created) VALUES(?,?)", title, time.time())
        have = {r["front"].lower() for r in self.db.all("SELECT front FROM flash WHERE deck=?", deck)}
        today, out = dt.date.today().isoformat(), []
        for c in cards:
            if c["front"].lower() not in have:
                have.add(c["front"].lower())
                out.append({"id": self.db.run("INSERT INTO flash(deck,front,back,due) VALUES(?,?,?,?)", deck, c["front"], c["back"], today), **c})
        return old["title"] if old else title, out

    def decks(self) -> list[dict]:
        return self.db.all("SELECT d.id, d.title, count(f.id) n, sum(f.due<=?) due, sum(f.box>=4) known FROM decks d JOIN flash f ON f.deck=d.id GROUP BY d.id ORDER BY due DESC, d.id DESC", dt.date.today().isoformat())

    def named(self, x: str) -> list[dict]:
        """The decks that a few words mean: all of the words have to be in the title."""
        words = [w for w in re.findall(r"\w+", x.lower()) if w not in ("my", "the", "deck", "set", "of", "on", "all")]
        return [d for d in self.decks() if words and all(w in d["title"].lower() for w in words)]

    def due(self, decks: list[int] | None = None, most: int = ROUND) -> list[dict]:
        rows = self.db.all("SELECT id, front, back, deck FROM flash WHERE due<=? ORDER BY due, box, id", dt.date.today().isoformat())
        return [{k: r[k] for k in ("id", "front", "back")} for r in rows if decks is None or r["deck"] in decks][:most]

    def answered(self, card: int, knew: bool) -> str:
        """Moves a card on, or back to the start. Known twice on one day counts once."""
        c = self.db.one("SELECT box, due, last FROM flash WHERE id=?", card)
        if not c:
            raise ValueError("That card is gone.")
        today = dt.date.today()
        if knew and c["last"] == today.isoformat():  # it came again in the same round after a miss, or somebody practises early
            due = c["due"] if c["due"] > today.isoformat() else (today + dt.timedelta(1)).isoformat()
            box = c["box"]
        else:
            box = min(c["box"] + 1, len(STEPS)) if knew else 0
            due = (today + dt.timedelta(STEPS[box - 1] if knew else 1)).isoformat()
        self.db.run("UPDATE flash SET box=?, due=?, last=?, seen=seen+1, missed=missed+? WHERE id=?", box, due, today.isoformat(), int(not knew), card)
        return in_days(due)

    def drop(self, decks: list[int]) -> int:
        n = 0
        for d in decks:
            n += self.db.one("SELECT count(*) n FROM flash WHERE deck=?", d)["n"]
            self.db.run("DELETE FROM flash WHERE deck=?", d)
            self.db.run("DELETE FROM decks WHERE id=?", d)
        return n
