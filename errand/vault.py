"""Browser accounts and saved logins. A password is encrypted, and is only read at the moment it is filled in on its own site."""
import os
import re
import shutil
import sys
import time
from pathlib import Path

from cryptography.fernet import InvalidToken

from .browser.sites import site_of

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5}
_PRE = r"(?:\b(?:now|then)\s+)?(?:\b(?:using|with|from|on|in|via|through|as|to|use|switch(?:\s+(?:over\s+)?to)?|change\s+to)\s+)*(?:\b(?:my|the)\s+)?"
_ACC = r"(?<!bank )(?<!savings )(?<!current )(?<!demat )acc(?:ount|nt|t)?s?"
_NOT = r"(?!\s*(?:years?|months?|weeks?|days?|hours?|minutes?|times?|percent|rupees|lakhs?|crores?|dollars?|%|[.:,]?\d))"  # "I opened an account 10 years ago"


class AccountError(ValueError):
    """Something about accounts that the user should read as it is."""


class Accounts:
    """Each account is a separate Chrome profile, so it is signed in on its own everywhere: YouTube as one person here, as another there."""

    def __init__(self, db, home: Path):
        self.db, self.home = db, home
        if not db.one("SELECT 1 FROM accounts"):
            db.run("INSERT INTO accounts(id,name,created) VALUES(1,'Account 1',?)", time.time())

    def all(self) -> list[dict]:
        return self.db.all("SELECT * FROM accounts ORDER BY id")

    def get(self, aid: int | None) -> dict | None:
        return self.db.one("SELECT * FROM accounts WHERE id=?", aid)

    def main(self) -> int:
        return a["id"] if (a := self.get(self.db.get("account", 1))) else 1

    def add(self, name: str = "") -> int:
        have = [a["name"].casefold() for a in self.all()]
        if len(have) >= 12:
            raise ValueError("Twelve accounts is the most.")
        n = len(have) + 1
        while not name and f"account {n}" in have:
            n += 1
        return self.db.run("INSERT INTO accounts(name,created) VALUES(?,?)", self._name(name or f"Account {n}"), time.time())

    def rename(self, aid: int, name: str) -> None:
        self.db.run("UPDATE accounts SET name=? WHERE id=?", self._name(name, aid), aid)

    def _name(self, name: str, aid: int = 0) -> str:
        name = re.sub(r"\s+", " ", name).strip()[:30]
        if not name:
            raise ValueError("Give the account a name.")
        if self.db.one("SELECT 1 FROM accounts WHERE lower(name)=lower(?) AND id<>?", name, aid):
            raise ValueError("There is already an account with this name.")
        return name

    def remove(self, aid: int) -> None:
        """Forgets an account: its saved logins and everything it was signed in to."""
        if aid == 1 or not self.get(aid):
            raise ValueError("The first account can't be removed.")
        self.db.run("DELETE FROM accounts WHERE id=?", aid)  # its logins go with it
        self.sign_out(aid)

    def sign_out(self, aid: int) -> None:
        """Signed out of every website: the Chrome folder of this account goes. Saved logins stay."""
        self.db.run("DELETE FROM signed WHERE account=?", aid)
        for k in (*BROWSERS, "chromium"):
            shutil.rmtree(self.home / (k if aid == 1 else f"{k}-{aid}"), ignore_errors=True)

    def named(self, text: str) -> tuple[int | None, str]:
        """"Open yt with acc 2" gives account 2 and "Open yt". A number one above the last makes a new account."""
        rows = self.all()
        for a in sorted(rows, key=lambda a: -len(a["name"])):
            n = re.escape(a["name"])
            own = "" if re.fullmatch(r"account \d+", a["name"], re.I) else rf"|{n}\s+{_ACC}|{_ACC}\s+{n}"
            if m := re.search(rf"{_PRE}\b(?:{n}(?=\W*$){own})\b" if own else rf"{_PRE}\b{n}\b{_NOT}", text, re.I):
                if own and not re.search(rf"\b{_ACC}\b|\b(?:using|with|as|use|switch|from)\b", m[0], re.I):
                    continue
                return a["id"], self._rest(text, m)
        m = re.search(rf"{_PRE}\b(?:{_ACC}\s*(?:no\.?|number|#)?\s*(\d+|{'|'.join(_NUM)}){_NOT}|(\d+|{'|'.join(_NUM)}|other)\s+{_ACC})\b", text, re.I)
        if not m or ((m[1] or m[2]).isdigit() and int(m[1] or m[2]) > 12):
            return None, text
        w = (m[1] or m[2]).lower()
        if w == "other":
            if len(rows) != 2:
                return None, text
            return -1, self._rest(text, m)  # the caller knows which one is open
        n = _NUM.get(w) or int(w)
        i = self._nth(rows, n)
        if i is None and n != len(rows) + 1:
            raise AccountError(f"There is no account {n}. You have {len(rows)}: {', '.join(a['name'] for a in rows)}. Add one under Settings → Accounts.")
        return i or 0, self._rest(text, m)

    @staticmethod
    def _nth(rows: list[dict], n: int) -> int | None:
        """Account 3 is the one with that name, also after account 2 was removed. The place in the list only counts for one with a name of its own."""
        i = next((a["id"] for a in rows if a["name"].casefold() == f"account {n}"), None)
        return i or (rows[n - 1]["id"] if 1 <= n <= len(rows) and not re.fullmatch(r"account \d+", rows[n - 1]["name"], re.I) else None)

    def several(self, text: str) -> tuple[list[int], str]:
        """"In account 1 and account 2", "in both accounts", "with my work and home accounts": all of them, and the text without it."""
        rows, n = self.all(), rf"(?:\d+|{'|'.join(_NUM)})"
        if m := re.search(rf"{_PRE}\b(?:both|all|every|each)(?:\s+of)?(?:\s+(?:my|the))?(?:\s+(?:{n}))?\s+{_ACC}\b", text, re.I):
            return ([a["id"] for a in rows] if len(rows) > 1 else []), self._rest(text, m)
        names = "|".join(sorted((re.escape(a["name"]) for a in rows), key=len, reverse=True))
        one = rf"(?:(?:{names})(?:\s+{_ACC})?|(?:{_ACC}\s*)?{n})"
        m = re.search(rf"{_PRE}\b(?=[^.?!]*\b{_ACC}\b)({one}(?:\s*(?:,|and|&|\+|then)+\s*(?:(?:with|in|from|my|the)\s+)*{one})+)(?:\s+{_ACC})?\b", text, re.I)
        if not m or not re.search(rf"\b{_ACC}\b", m[0], re.I):
            return [], text
        got = []
        for x in re.finditer(rf"\b(?:({names})|({n}))\b", m[1], re.I):
            i = next((a["id"] for a in rows if x[1] and a["name"].casefold() == x[1].casefold()), None)
            if i is None and x[2]:
                k = _NUM.get(x[2].lower()) or int(x[2])
                if self._nth(rows, k) is None and k == len(rows) + 1 and k <= 12:  # the next one is made on the way
                    self.add()
                    rows = self.all()
                i = self._nth(rows, k)
            if i is None:
                raise AccountError(f"You have {len(rows)} account{'s' * (len(rows) > 1)}: {', '.join(a['name'] for a in rows)}. Add more under Settings → Accounts.")
            got += [i] if i not in got else []
        return (got if len(got) > 1 else []), self._rest(text, m)

    @staticmethod
    def _rest(text: str, m: re.Match) -> str:
        return re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s{2,}", " ", text[:m.start()] + " " + text[m.end():])).strip(" ,")


class Vault:
    def __init__(self, db, box):
        self.db, self.box = db, box

    def all(self) -> list[dict]:
        return self.db.all("SELECT id,account,host,username,ok,used FROM logins ORDER BY host,username")

    def save(self, account: int, host: str, username: str, password: str, ok: bool = False) -> int:
        """ok: the user allowed signing in with it, so it is not asked again."""
        host, username = clean_host(host), username.strip()
        if not 1 <= len(password) <= 500 or len(username) > 200:
            raise ValueError("Type the password first.")
        return self.db.one("INSERT INTO logins(account,host,username,blob,ok,created) VALUES(?,?,?,?,?,?) ON CONFLICT(account,host,username) DO UPDATE SET blob=excluded.blob, ok=max(ok,excluded.ok) RETURNING id",
                           account, host, username, self.box.encrypt(password.encode()), int(ok), time.time())["id"]

    def find(self, account: int, host: str) -> list[dict]:
        """Only for exactly this address: a look-alike or a sister site gets nothing."""
        return self.db.all("SELECT id,account,host,username,ok,used FROM logins WHERE account=? AND host=? ORDER BY used DESC", account, host) if host else []

    def free(self, account: int, host: str, username: str, accounts: list[int]) -> int:
        """Where a login goes: the second one for a website belongs in another account, or signing in to both would not be possible. 0: every account has one already."""
        taken = lambda a: any(r["username"].casefold() != username.strip().casefold() for r in self.find(a, clean_host(host)))
        return next((a for a in [account, *accounts] if not taken(a)), 0)

    def by_hand(self, account: int, host: str) -> None:
        """The user signed in there without a saved login."""
        self.db.run("INSERT INTO signed VALUES(?,?,?) ON CONFLICT(account,host) DO UPDATE SET at=excluded.at", account, host, time.time())

    def forgot(self, account: int, host: str) -> None:
        """The website asks to sign in again."""
        self.db.run("DELETE FROM signed WHERE account=? AND host=?", account, host)

    def places(self) -> list[dict]:
        """Every website an account can sign in to or is signed in to, for the list in Settings."""
        logins = [{"id": r["id"], "account": r["account"], "host": r["host"], "username": r["username"], "at": r["used"]} for r in self.all()]
        have = {(r["account"], r["host"]) for r in logins}
        return logins + [{"id": None, "account": r["account"], "host": r["host"], "username": "", "at": r["at"]} for r in self.db.all("SELECT * FROM signed ORDER BY host") if (r["account"], r["host"]) not in have]

    @staticmethod
    def names(place: str) -> set[str]:
        return names_of(place) if place else set()

    def whose(self, text: str) -> tuple[list[int], str]:
        """"Open Instagram as ravi_travels" gives the account with that login and "Open Instagram". Without a user name: the accounts that can sign in to the website it names."""
        rows = self.places()
        for r in sorted(rows, key=lambda r: -len(r["username"])):
            u = re.escape(r["username"])
            if len(r["username"]) < 3:
                continue
            loose = "|with|from|in|on|to" if re.search(r"[@._\d]", r["username"]) else ""  # "chat with ravi" is about a person
            if m := re.search(rf"\s*\b(?:as|using|log(?:ged)? in as{loose})\s+(?:my\s+)?(?:user\s*(?:name)?\s+|{_ACC}\s+|login\s+)?@?{u}(?:['’]?s?\s+(?:{_ACC}|login|id)\b)?(?![\w@-]|\.\w)|\s*\b(?:with|from)\s+{u}(?:['’]?s)?\s+(?:{_ACC}|login|id)\b", text, re.I):
                return [r["account"]], Accounts._rest(text, m)
        words = set(re.findall(r"[a-z0-9-]+", text.casefold()))
        return list(dict.fromkeys(r["account"] for r in rows if words & names_of(r["host"]))), text

    def password(self, lid: int) -> str:
        try:
            return self.box.decrypt(self.db.one("SELECT blob FROM logins WHERE id=?", lid)["blob"]).decode()
        except (InvalidToken, TypeError):
            raise ValueError("This saved login can't be opened any more. Save it again.") from None

    def done(self, lid: int) -> None:
        self.db.run("UPDATE logins SET ok=1, used=? WHERE id=?", time.time(), lid)

    def delete(self, lid: int) -> None:
        self.db.run("DELETE FROM logins WHERE id=?", lid)


GOOGLE_NAMES = {"google", "youtube", "yt", "gmail", "gemini"}  # one sign-in opens them all


def names_of(host: str) -> set[str]:
    """What people call this website: "instagram" for www.instagram.com."""
    site = site_of(host if "//" in host else f"https://{host}")
    base = site.split(".")[0]
    return {base, site} | (GOOGLE_NAMES if base in GOOGLE_NAMES else set())


def clean_host(text: str) -> str:
    h = re.sub(r"^https?://", "", text.strip().lower()).split("/")[0].split("?")[0]
    if "@" in h or not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z0-9-]{2,}(?::\d+)?", h):
        raise ValueError("Give the address of the sign-in page, such as github.com.")
    return h


# The browsers Errand can work with: all built on Chromium, because it reads and drives a page through Chromium's own interface. Firefox and Safari have none like it.
# Name, commands on Linux, program on a Mac, program on Windows. The key is also the name of the profile folder.
BROWSERS = {
    "chrome": ("Chrome", ("google-chrome", "google-chrome-stable"), "Google Chrome", r"Google\Chrome\Application\chrome.exe"),
    "edge": ("Edge", ("microsoft-edge", "microsoft-edge-stable"), "Microsoft Edge", r"Microsoft\Edge\Application\msedge.exe"),
    "brave": ("Brave", ("brave-browser", "brave", "brave-browser-stable"), "Brave Browser", r"BraveSoftware\Brave-Browser\Application\brave.exe"),
    "vivaldi": ("Vivaldi", ("vivaldi", "vivaldi-stable"), "Vivaldi", r"Vivaldi\Application\vivaldi.exe"),
    "own-chromium": ("Chromium", ("chromium", "chromium-browser"), "Chromium", r"Chromium\Application\chrome.exe"),
}


def find_browser(kind: str) -> str | None:
    """Where this browser is installed on this computer."""
    _, commands, mac, windows = BROWSERS[kind]
    if sys.platform == "darwin":
        spots = [f"{root}/Applications/{mac}.app/Contents/MacOS/{mac}" for root in ("", str(Path.home()))]
    elif sys.platform == "win32":
        spots = [os.path.join(os.environ.get(v, ""), windows) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    else:
        spots = [shutil.which(n) or "" for n in commands]
    return next((s for s in spots if s and Path(s).exists()), None)


def find_chrome() -> str | None:
    """The user's own Google Chrome. Google only lets people sign in there, not in a browser that a program controls."""
    return find_browser("chrome")
