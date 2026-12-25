"""Learning from mistakes. A lesson is one line that the user wrote about a task that went badly. It is used again on the same website and for tasks like it.
Lessons come only from the user's own words, never from a page or a model. They advise the model; they never widen what it may do: gate.py does not know them."""
import re
import time

from ..agent.tools import _SITE, asks, subject, wants_news
from ..browser.sites import host_of, is_search

MOST = 6  # lessons shown for one task
_NO = re.compile(r"\b(?:no|not|never|avoid|skip|don['’]?t|do not|stop|without|instead of|rather than|no more)\b(?!\s+(?:always|only|just))\s*(?P<what>[^,.;!?\n]*?(?:,\s*(?!use\b|open\b|but\b|only\b|it\b)(?:(?:or|and|nor)\s+)?[\w.-]*\w(?:\s+(?:or|and|nor)\s+[\w.-]*\w)?(?=\s*(?:[,.;!?\n]|$)))*)(?=\s+(?:but|use|instead|because|as|since|and (?:use|open|go))\b|[,;!?\n]|\.(?:\s|$)|$)", re.I)
_YES = re.compile(rf"\b(?:use|open|try|check|prefer|from|on|go to|look (?:on|at|in))\s+(?:the\s+)?(?:website\s+)?{_SITE}(?![\w.-]*\w)", re.I)
_NEXT = re.compile(r"^\W*(?:(?:ok(?:ay)?|no|please|hey|and|but|so|wrong)[\s,.!]+)*next time\b[\s,:]*+(?!i\b|we\b|you (?:see|are)\b|when i\b|if i\b)(?P<what>.{6,300})$", re.I | re.S)
flat = lambda t: re.sub(r"[^\w]", "", t.casefold())


def next_time(text: str) -> str:
    """"Next time don't use BBC", said after a task: the lesson in it. "Next time I am in Goa, what should I see?" is a question."""
    m = _NEXT.match(text.strip())
    return " ".join(m["what"].split()) if m and "?" not in text and not asks(text) else ""


def unwanted(lessons: list[str], words: str) -> set[str]:
    """The websites that the lessons rule out, as "bbc" or "timesofindia". One that this very request names is welcome."""
    out = set()
    for t in lessons:
        for m in _NO.finditer(t):
            what = re.sub(r"^(?:(?:use|open|go to|visit|show|take|read|pick|trust|search|give|me|on|from|in|the|to|anything|results?|news|links?|website|using|opening)\s+)+", "", m["what"], flags=re.I)
            for part in re.split(r"\s*,?\s+(?:and|or|nor)\s+|\s*[,/&]\s*", what):
                part = re.sub(r"(?:\s+(?:news|web ?sites?|sites?|app|pages?|results?|links?|ones?|any ?more|again))+$", "", part.strip(), flags=re.I)
                out.add(flat(part.removeprefix("www.").split(".")[0]))
    return {x for x in out if len(x) > 2 and x not in flat(words)}


def is_unwanted(names: set[str], url: str, row: str = "", source: str = "") -> bool:
    """url: where a link leads. row: the text of a search result, which names its website even when the address is a detour. source: the newspaper it is from."""
    if names and source and names & {flat(source), flat(source.split(".")[0]), *map(flat, re.findall(r"\w+", source))}:
        return True
    base = [flat(p) for p in host_of(url).removeprefix("www.").split(".")[:-1]]
    return bool(names) and (any(p in names for p in base) or bool(names & _written(row)) or any(len(n) > 7 and n in flat(row) for n in names if not re.search(rf"\b{n}\b", row, re.I)))


def _written(row: str) -> set[str]:
    """Only what is written like a name counts: "BBC" or "bbc.com", not "refurbished" in a product's title."""
    return {flat(w.split(".")[0]) for w in re.findall(r"\b(?:[A-Z][A-Z0-9]{2,}|[\w-]+\.(?:com|org|net|in|co|uk|test)\b[\w.]*)", row)}


def wanted(lessons: list[str]) -> str:
    """The website that a lesson says to use, if it names one."""
    for t in lessons:
        for m in _YES.finditer(_NO.sub(" ", t)):
            if not is_search(f"https://www.{m['site'].casefold()}.com/search") and not is_search(f"https://{m['site'].casefold()}/search"):  # the search engine is chosen in Settings
                return {"yt": "youtube"}.get(m["site"].casefold(), m["site"].casefold())
    return ""


_COMMON = set("the and for with from about best good top nice cheap cheapest latest newest new under below above over between within near this that what which where when who how are can could you please again now "
              "today tomorrow open read find search look show tell give get buy order book compare page website site online price list some any one two three five ten first".split())


def alike(task: str, about: str) -> bool:
    """Both are about the same kind of thing: "best laptops under 60000" and "a good laptop for students"."""
    if wants_news(task) and wants_news(about):
        return True
    a, b = sorted((subject(task) - _COMMON, subject(about) - _COMMON), key=len)
    same = sum(any(x == y or min(len(x), len(y)) > 3 and (x.startswith(y) or y.startswith(x)) for y in b) for x in a)  # "tech" and "technology"
    return bool(a) and same >= max(1, len(a) * .5)


class Lessons:
    def __init__(self, db):
        self.db = db

    def all(self) -> list[dict]:
        return self.db.all("SELECT * FROM lessons ORDER BY id DESC")

    def learn(self, run_id: int, text: str, every: bool = False) -> dict:
        """text: what the user wrote about this task."""
        run = self.db.one("SELECT id, task FROM runs WHERE id=?", run_id)
        text = " ".join(str(text).split())[:300]
        if not run:
            raise ValueError("That task is no longer stored.")
        if len(re.findall(r"\w+", text)) < 2:
            raise ValueError("Say in a few words what I should do differently.")
        sites = [] if every else self.sites(run_id)
        site, about = sites[0] if len(sites) == 1 else "", "" if every else run["task"][:300]
        self.db.run("UPDATE runs SET rating=-1 WHERE id=?", run_id)
        old = self.db.one("SELECT id FROM lessons WHERE lower(text)=lower(?) AND site=? AND about=?", text, site, about)
        i = old["id"] if old else self.db.run("INSERT INTO lessons(text,site,about,run_id,created) VALUES(?,?,?,?,?)", text, site, about, run_id, time.time())
        return self.db.one("SELECT * FROM lessons WHERE id=?", i)

    def sites(self, run_id: int) -> list[str]:
        """The websites where a task worked, without search engines."""
        rows = self.db.all("SELECT DISTINCT json_extract(data,'$.site') s FROM steps WHERE run_id=? AND kind='act' AND ok=1", run_id)
        return [r["s"] for r in rows if r["s"] and not any(is_search(f"https://{w}{r['s']}/search") for w in ("", "www."))]

    def fitting(self, task: str, site: str = "") -> list[dict]:
        base = flat(site.split(".")[0]) if site else ""
        words = flat(task)
        return [r for r in self.all() if not (r["site"] or r["about"]) or r["site"] and (r["site"] == site or flat(r["site"].split(".")[0]) in ({base} - {""}) or flat(r["site"].split(".")[0]) in words) or r["about"] and alike(task, r["about"])][:MOST]

    def used(self, ids: set[int]) -> None:
        for i in ids:
            self.db.run("UPDATE lessons SET used=used+1 WHERE id=?", i)
