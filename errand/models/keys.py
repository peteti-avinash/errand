"""Encrypted storage for API keys. The master key lives in the system keyring, or in a private file if there is none."""
import logging
import os
import re
import time
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

PATTERNS = re.compile(r"\b(sk-[\w-]{12,}|nvapi-[\w-]{12,}|gsk_\w{12,}|xai-[\w-]{12,}|AIza[\w-]{20,}|sk-ant-[\w-]{12,}|Bearer\s+[\w.\-]{12,})")


class KeyringLocked(ValueError):
    pass


LOCKED = "The keyring of this computer is locked, and it holds the key to your saved API keys and logins. Unlock it (signing in to your desktop does that), then start Errand again."


class NoBox:
    """Stands in while the real key can't be reached: nothing is lost, and nothing is saved that could not be read later."""

    def encrypt(self, _) -> bytes:
        raise KeyringLocked(LOCKED)

    def decrypt(self, _) -> bytes:
        raise InvalidToken


def _master(home: Path, used: bool) -> bytes | None:
    f = home / "master.key"
    if os.environ.get("ERRAND_KEYRING") != "file" and not f.exists():
        try:
            import keyring
            v = keyring.get_password("errand", "master")
            if not v:
                v = Fernet.generate_key().decode()
                keyring.set_password("errand", "master", v)
                if keyring.get_password("errand", "master") != v:
                    raise RuntimeError("keyring did not keep the key")
            return v.encode()
        except Exception as e:  # no keyring on this computer (servers, containers), or it is locked
            if used:  # a new key would make everything saved so far unreadable for good
                logging.getLogger("errand").warning("The system keyring can't be opened (%s)", type(e).__name__)
                return None
            logging.getLogger("errand").warning("No system keyring (%s); using a private key file", type(e).__name__)
    if not f.exists():
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as h:
            h.write(Fernet.generate_key())
    return f.read_bytes().strip()


class KeyStore:
    def __init__(self, db, home: Path):
        key = _master(home, any(db.one(f"SELECT 1 FROM {t}") for t in ("secrets", "logins")))
        self.db, self.box, self.locked = db, Fernet(key) if key else NoBox(), key is None
        self._live: dict[str, str] = {}
        self.also: set[str] = set()  # passwords in use right now, kept out of logs and answers too
        for r in db.all("SELECT name FROM secrets"):
            self.get(r["name"])

    def set(self, name: str, secret: str) -> None:
        secret = secret.strip()
        if not 8 <= len(secret) <= 500 or re.search(r"\s", secret):
            raise ValueError("That doesn't look like an API key.")
        self.db.run("INSERT INTO secrets VALUES(?,?,?,?) ON CONFLICT(name) DO UPDATE SET blob=excluded.blob, hint=excluded.hint",
                    name, self.box.encrypt(secret.encode()), "…" + secret[-4:], time.time())
        self._live[name] = secret

    def get(self, name: str) -> str | None:
        if name not in self._live:
            r = self.db.one("SELECT blob FROM secrets WHERE name=?", name)
            if not r:
                return None
            try:
                self._live[name] = self.box.decrypt(r["blob"]).decode()
            except InvalidToken:
                return None  # the keyring entry changed; the user has to paste the key again
        return self._live[name]

    def hint(self, name: str) -> str | None:
        r = self.db.one("SELECT hint FROM secrets WHERE name=?", name)
        return r["hint"] if r else None

    def delete(self, name: str) -> None:
        self.db.run("DELETE FROM secrets WHERE name=?", name)
        self._live.pop(name, None)

    def redact(self, text: str) -> str:
        for s in [*self._live.values(), *self.also]:
            text = text.replace(s, "[key hidden]")
        return PATTERNS.sub("[key hidden]", text)


class RedactFilter(logging.Filter):
    def __init__(self, store: KeyStore):
        super().__init__()
        self.store = store

    def filter(self, rec: logging.LogRecord) -> bool:
        rec.msg, rec.args = self.store.redact(rec.getMessage()), ()
        if rec.exc_info:
            rec.exc_text = self.store.redact(logging.Formatter().formatException(rec.exc_info))
            rec.exc_info = None
        return True
