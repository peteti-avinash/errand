"""Memory that fills by itself: what the user says about themselves in passing, and what they are looking for. Only from the user's own words, never from a page or a model.
Before, something was kept only after "remember that ...", so the Memory page stayed empty for weeks. Each entry can be read, changed and deleted there, and the answer says what was kept."""
import re
import time

from .. import shoplist
from ..agent.tools import subject

MOST = 60  # what was noticed by itself; what the user told it to remember is never thrown away
_FACT = re.compile(r"^(?:(?:btw|by the way|also|and|so|well|hey|hi|hello|ok(?:ay)?|actually|see|bro)[\s,]+)*(?P<fact>"
                   r"(?:i am|i['’]?m)\s+(?:(?:a|an)\s+(?!bit\b|little\b|lot\b|big fan\b|fan\b)(?:[\w-]+\s+){0,3}(?:student|engineer|developer|teacher|doctor|nurse|designer|lawyer|trader|investor|freelancer|manager|writer|driver|farmer|beginner|vegetarian|vegan|muslim|hindu|christian|graduate|professional|consultant|accountant|analyst|creator|youtuber|programmer|tester|intern|owner|parent|mother|father|gamer|photographer|musician|artist|researcher|scientist)\b"
                   r"|from\s+[a-z]|allergic to\s|(?:vegetarian|vegan|diabetic|left[- ]handed|married|retired)\b|(?:studying|learning|working (?:as|at|in|for|with)|preparing for|training for)\s|\d{1,2} years old\b).*"
                   r"|i\s+(?:live|stay|work|study)\s+(?:in|at|as|for|near|from)\s.+|i\s+(?:always\s+|only\s+|usually\s+|mostly\s+)?(?:prefer|don['’]?t (?:eat|drink|like)|do not (?:eat|drink|like))\s+(?!it\b|this\b|that\b|the\b|your\b|how\b|when\b|you\b|what\b).+"
                   r"|i\s+(?:really\s+)?(?:love|hate|like)\s+(?!to\s+(?:know|see|have|ask|get)\b|it\b|this\b|that\b|these\b|those\b|the\b|your\b|you\b|how\b|when\b|what\b|see|how\b).+|i\s+(?:only\s+|always\s+|mostly\s+)?(?:use|drive|ride|own)\s+(?:a|an|only|my)\s.+"
                   r"|i\s+have\s+(?:a|an|two|three|2|3)\s+(?:[\w-]+\s+){0,3}(?:dog|cat|kid|kids|son|daughter|children|laptop|phone|car|bike|scooter|allergy|exam|brother|sister|channel|shop|company|business)s?\b.*"
                   r"|my\s+(?:name|nickname|city|home ?town|town|college|school|university|company|job|birthday|exam|laptop|phone|car|bike|diet|budget|language|mother tongue|favou?rite\s+[\w ]{2,25})\s+is\s+(?!not\b|wrong|slow|broken|hanging|dead|lost|the\b|it\b|this\b|that\b).+)$", re.I)
_SECRET = re.compile(r"\d{6,}|@|pass ?word|\botp\b|\bpin\b|\bcvv\b|\baadhaa?r\b|\bpan (?:card|number)\b|\baccount number\b|https?://", re.I)
_FOR_OTHERS = re.compile(r"^\W*(?:write|draft|translate|say|send|reply|email|mail|mean(?:ing)?|correct|rewrite|fix|check|spell|act|pretend|imagine|suppose|if|when|what if|summari[sz]e|make)\b|[\"“”]|\bas if\b", re.I)
_LOOKING = "I am looking for "


def facts(text: str) -> list[str]:
    """"By the way, I am a student in Hyderabad. Which laptop..." gives "I am a student in Hyderabad"."""
    if len(text) > 600 or _FOR_OTHERS.search(text):
        return []
    out = []
    for part in re.split(r"(?<=[.!?])\s+|\n+|;\s+|,\s+(?=(?:so|and|but|which|what|how|can|could|please|suggest|find|give|show|tell)\b)", text.strip()):
        if part.rstrip().endswith("?") or _SECRET.search(part):
            continue
        part = re.split(r"\s+(?:so|and|but)\s+(?=(?:i (?:want|need)|please|can|could|which|what|how|suggest|find|give|show|tell|help)\b)", part, flags=re.I)[0]
        if (m := _FACT.match(part.strip())) and 2 <= len(m["fact"].split()) <= 22:
            f = re.sub(r"^i['’]?m\b", "I am", re.sub(r"^i\b(?!['’])", "I", m["fact"].strip(" .,!"), flags=re.I), flags=re.I)
            out.append(f[:1].upper() + f[1:200])
    return out[:3]


class Habits:
    def __init__(self, db):
        self.db = db

    def keep(self, text: str, start: str = "") -> bool:
        """start: an older entry that begins like this is replaced. True if there is something new."""
        if self.db.one("SELECT 1 FROM memories WHERE lower(text)=lower(?)", text):
            return False
        gone = set(self.db.get("not_kept", []))  # deleted by the user once: not noticed again
        if text.casefold() in gone:
            return False
        mine = [i for i in self.db.get("noticed", []) if self.db.one("SELECT 1 FROM memories WHERE id=?", i)]
        for i in list(mine):
            if start and self.db.one("SELECT text FROM memories WHERE id=?", i)["text"].casefold().startswith(start.casefold()):
                self.db.run("DELETE FROM memories WHERE id=?", i)
                mine.remove(i)
        mine.append(self.db.run("INSERT INTO memories(text,created) VALUES(?,?)", text, time.time()))
        for i in mine[:-MOST]:
            self.db.run("DELETE FROM memories WHERE id=?", i)
        self.db.set("noticed", mine[-MOST:])
        return True

    def heard(self, text: str) -> list[str]:
        """What is new in this message. "My budget is 60000", then "my budget is 80000": the newer one counts."""
        if not self.db.get("notice", True):
            return []
        return [f for f in facts(text) if self.keep(f, m[0] if (m := re.match(r"(?:My .+? is |I (?:live|stay) |I am from )", f)) else "")]

    def wanted(self, x: dict) -> str:
        """A list of things to buy was made."""
        if not self.db.get("notice", True):
            return ""
        kind = shoplist._GOODS.search(x["thing"])
        kind = kind[0].casefold().rstrip("s") if kind else x["thing"]
        for i in list(self.db.get("noticed", [])):  # one entry for each kind of thing
            r = self.db.one("SELECT text FROM memories WHERE id=?", i)
            if r and r["text"].startswith(_LOOKING) and kind in r["text"].casefold():
                self.db.run("DELETE FROM memories WHERE id=?", i)
        text = _LOOKING + shoplist.called(x)
        return text if self.keep(text) else ""

    def exam(self, name: str) -> str:
        name = re.sub(r"\s+(?:exam|certification|test)$", "", name, flags=re.I)
        return text if name and self.db.get("notice", True) and self.keep(text := f"I am preparing for the exam {name}") else ""

    def better_said(self, text: str) -> None:
        """The same is kept on request now, in other words: the entry that was noticed goes."""
        words = lambda t: subject(t) - {"allergic"}
        for i in self.db.get("noticed", []):
            r = self.db.one("SELECT text FROM memories WHERE id=?", i)
            if r and words(text) and words(r["text"]) == words(text) and r["text"].casefold() != text.casefold():
                self.db.run("DELETE FROM memories WHERE id=?", i)

    def dropped(self, text: str) -> None:
        """The user deleted it."""
        self.db.set("not_kept", [*self.db.get("not_kept", []), text.casefold()][-200:])

    def catch_up(self) -> int:
        """Once: what stands in the chats from before."""
        if self.db.get("habits_began"):
            return 0
        self.db.set("habits_began", time.time())
        n, x = 0, None
        for r in self.db.all("SELECT content, meta FROM messages WHERE role='user' ORDER BY id DESC LIMIT 400")[::-1]:
            if '"loop"' in r["meta"]:
                continue
            n += len(self.heard(r["content"]))
            if new := shoplist.read(r["content"], x):
                x = new
                n += bool(self.wanted(x))
        return n
