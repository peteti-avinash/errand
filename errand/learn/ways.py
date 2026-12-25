"""Ways that Errand found by itself. When a question took a long search, it keeps which page held the answer, and opens that page first when the same is asked again.
Only an address is kept, never a word of the page. A way that stops working is forgotten. The user sees all of them on the Memory page and can delete each one."""
import datetime as dt
import re
import time
from urllib.parse import urlsplit

from ..agent.dates import mentioned
from ..browser.sites import is_search, site_of

HARD = 14  # seconds from which a question was hard enough to remember its way
_DROP = set("a an the is are in of for at on to and me my i you it its what whats which how much many does do did can could would will please pls tell show give check find out get see look up know want need today todays now current currently latest live right per about exact there".split())
_SAME = {"rate": "price", "cost": "price", "fare": "price", "charge": "price", "rupee": "inr", "rs": "inr", "petrol": "petrol", "gasoline": "petrol"}
_PRIVATE = re.compile(r"\d{5}|@|password|\botp\b|\bpin\b|\bmy\b|\bmine\b", re.I)
_DATED = re.compile(r"(?:19|20)\d\d|\d{6,}|(?:^|[^a-z])(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[-_/]?\d|\d[-_/]?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:[^a-z]|$)", re.I)


def key(text: str) -> str:
    """What is asked, whatever the wording: "whats the gold rate in Hyderabad today?" and "gold price hyderabad" are the same."""
    ws = (w for w in re.findall(r"\w+", re.sub(r"['’]s\b", "", text.casefold())) if w not in _DROP)
    ws = {w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w for w in ws}
    return " ".join(sorted({_SAME.get(w, w) for w in ws}))


class Ways:
    def __init__(self, db):
        self.db = db

    def all(self) -> list[dict]:
        return self.db.all("SELECT id, task, url, site, used, created FROM ways ORDER BY id DESC")

    def keep(self, task: str, url: str, title: str, seconds: float) -> bool:
        k, u = key(task), urlsplit(url)
        if seconds < HARD or len(k.split()) < 2 or len(task) > 120 or _PRIVATE.search(task) or u.scheme not in ("http", "https") or is_search(url) or u.username or len(url) > 300:
            return False
        if _DATED.search(u.path + "?" + u.query) or re.search(r"(?:token|session|sid|auth|key|user|email)=", u.query, re.I):
            return False  # tomorrow that page is old, or it was only for this visit
        now = time.time()
        self.db.run("DELETE FROM ways WHERE key=?", k)
        self.db.run("INSERT INTO ways(key,task,url,site,created) VALUES(?,?,?,?,?)", k, " ".join(task.split()), url, site_of(url), now)
        self.db.run("DELETE FROM ways WHERE id NOT IN (SELECT id FROM ways ORDER BY used DESC, id DESC LIMIT 200)")
        return True

    def find(self, task: str) -> dict | None:
        return self.db.one("SELECT * FROM ways WHERE key=?", key(task)) if len(task) <= 120 else None

    def went(self, way: dict, well: bool) -> None:
        if well:
            self.db.run("UPDATE ways SET used=used+1, failed=0 WHERE id=?", way["id"])
        elif way["failed"]:
            self.db.run("DELETE FROM ways WHERE id=?", way["id"])  # twice in a row
        else:
            self.db.run("UPDATE ways SET failed=failed+1 WHERE id=?", way["id"])

    def forget(self, task: str) -> None:
        """The user was not content with the answer."""
        self.db.run("DELETE FROM ways WHERE key=?", key(task))

    @staticmethod
    def old(title: str, today: dt.date | None = None) -> bool:
        """The page says that it is about another day."""
        days, today = mentioned(title, today), (today or dt.date.today()).isoformat()
        return bool(days) and today not in days
