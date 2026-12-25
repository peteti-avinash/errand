"""SQLite storage. Every call is short, so it runs directly on the event loop."""
import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS secrets(name TEXT PRIMARY KEY, blob BLOB NOT NULL, hint TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS custom_providers(id TEXT PRIMARY KEY, label TEXT NOT NULL, base_url TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage(day TEXT, provider TEXT, model TEXT, calls INTEGER DEFAULT 0, input INTEGER DEFAULT 0,
  output INTEGER DEFAULT 0, cost REAL DEFAULT 0, PRIMARY KEY(day, provider, model));
CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY, title TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  role TEXT NOT NULL, content TEXT NOT NULL, meta TEXT NOT NULL DEFAULT '{}', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS attachments(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER REFERENCES chats(id) ON DELETE CASCADE, name TEXT NOT NULL, kind TEXT NOT NULL,
  path TEXT NOT NULL, text TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, chat_id INTEGER, task TEXT NOT NULL, status TEXT NOT NULL, model TEXT,
  result TEXT, started REAL NOT NULL, ended REAL, rating INTEGER);
CREATE TABLE IF NOT EXISTS steps(id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE, n INTEGER,
  kind TEXT NOT NULL, data TEXT NOT NULL, ok INTEGER, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY, run_id INTEGER, kind TEXT NOT NULL, site TEXT, summary TEXT NOT NULL,
  amount REAL, currency TEXT, status TEXT NOT NULL, created REAL NOT NULL, decided REAL);
CREATE TABLE IF NOT EXISTS allowed(site TEXT, kind TEXT, created REAL, PRIMARY KEY(site, kind));
CREATE TABLE IF NOT EXISTS spend(id INTEGER PRIMARY KEY, run_id INTEGER, site TEXT, amount REAL, currency TEXT, created REAL);
CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS logins(id INTEGER PRIMARY KEY, account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, host TEXT NOT NULL, username TEXT NOT NULL,
  blob BLOB NOT NULL, ok INTEGER NOT NULL DEFAULT 0, used REAL, created REAL NOT NULL, UNIQUE(account, host, username));
CREATE TABLE IF NOT EXISTS signed(account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, host TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY(account, host));
CREATE TABLE IF NOT EXISTS loops(id INTEGER PRIMARY KEY, chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, task TEXT NOT NULL, mode TEXT NOT NULL, every INTEGER NOT NULL,
  at TEXT, day TEXT, next REAL NOT NULL, last REAL, runs INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, about TEXT NOT NULL DEFAULT '', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ways(id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, task TEXT NOT NULL, url TEXT NOT NULL, site TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS panels(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, title TEXT NOT NULL, ask TEXT NOT NULL DEFAULT '', mode TEXT NOT NULL DEFAULT 'auto', list TEXT NOT NULL DEFAULT '', goal INTEGER NOT NULL DEFAULT 0, chat INTEGER, place REAL NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY AUTOINCREMENT, panel INTEGER NOT NULL, day TEXT NOT NULL, data TEXT NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS entries_of ON entries(panel, day);
CREATE TABLE IF NOT EXISTS ticks(panel INTEGER NOT NULL, day TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY(panel, day));
CREATE TABLE IF NOT EXISTS features(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, what TEXT NOT NULL, wish TEXT NOT NULL, phrases TEXT NOT NULL, examples TEXT NOT NULL, code TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft', replaces INTEGER, used INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, changed REAL NOT NULL);
CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, list TEXT NOT NULL, text TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS spent(id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, what TEXT NOT NULL, kind TEXT NOT NULL, n REAL NOT NULL, cur TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS owed(id INTEGER PRIMARY KEY AUTOINCREMENT, who TEXT NOT NULL, n REAL NOT NULL, cur TEXT NOT NULL, why TEXT NOT NULL DEFAULT '', day TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY AUTOINCREMENT, what TEXT NOT NULL, n REAL NOT NULL, n2 REAL, day TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY AUTOINCREMENT, verb TEXT NOT NULL, unit TEXT NOT NULL, n REAL NOT NULL, cur TEXT NOT NULL DEFAULT '', start TEXT NOT NULL, until TEXT NOT NULL DEFAULT '', per TEXT NOT NULL DEFAULT '', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS goal_log(id INTEGER PRIMARY KEY AUTOINCREMENT, goal INTEGER NOT NULL, n REAL NOT NULL, day TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS decks(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS flash(id INTEGER PRIMARY KEY AUTOINCREMENT, deck INTEGER NOT NULL, front TEXT NOT NULL, back TEXT NOT NULL, box INTEGER NOT NULL DEFAULT 0, due TEXT NOT NULL, last TEXT NOT NULL DEFAULT '', seen INTEGER NOT NULL DEFAULT 0, missed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY, text TEXT NOT NULL, created REAL NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(text, content='memories', content_rowid='id');
CREATE TRIGGER IF NOT EXISTS mem_ai AFTER INSERT ON memories BEGIN INSERT INTO memories_fts(rowid,text) VALUES(new.id,new.text); END;
CREATE TRIGGER IF NOT EXISTS mem_ad AFTER DELETE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts,rowid,text) VALUES('delete',old.id,old.text); END;
CREATE TRIGGER IF NOT EXISTS mem_au AFTER UPDATE ON memories BEGIN
  INSERT INTO memories_fts(memories_fts,rowid,text) VALUES('delete',old.id,old.text);
  INSERT INTO memories_fts(rowid,text) VALUES(new.id,new.text); END;
CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, site TEXT NOT NULL DEFAULT '', about TEXT NOT NULL DEFAULT '', run_id INTEGER, used INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ideas(id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, title TEXT NOT NULL, why TEXT NOT NULL, source TEXT NOT NULL DEFAULT '', action TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'new', scores TEXT NOT NULL DEFAULT '{}', before TEXT, created REAL NOT NULL, changed REAL NOT NULL);
CREATE TABLE IF NOT EXISTS troubles(kind TEXT NOT NULL, about TEXT NOT NULL, n INTEGER NOT NULL, detail TEXT NOT NULL, last REAL NOT NULL, PRIMARY KEY(kind, about));
CREATE TABLE IF NOT EXISTS scores(model TEXT NOT NULL, version TEXT NOT NULL, results TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY(model, version));
CREATE INDEX IF NOT EXISTS ix_msg ON messages(chat_id, id);
CREATE INDEX IF NOT EXISTS ix_step ON steps(run_id, id);
"""


class DB:
    def __init__(self, path: Path | str):
        self.conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        for n in range(40):  # two copies that start at the same moment get in each other's way here, and SQLite does not wait by itself
            try:
                for p in ("journal_mode=WAL", "foreign_keys=ON", "synchronous=NORMAL"):
                    self.conn.execute(f"PRAGMA {p}")
                self.conn.executescript(SCHEMA)
                break
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) or n == 39:
                    raise
                time.sleep(.05)
        for table, name, kind in (("chats", "page", "TEXT"),  # where the browser was last in this chat, to carry on from there
                                  ("chats", "account", "INTEGER"), ("chats", "project", "INTEGER"), ("attachments", "project", "INTEGER"), ("chats", "pinned", "INTEGER NOT NULL DEFAULT 0"),
                                  ("loops", "until", "TEXT")):  # what has to happen for this loop to end
            if name not in {r["name"] for r in self.all(f"PRAGMA table_info({table})")}:
                try:
                    self.run(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
                except sqlite3.OperationalError as e:  # another copy, started at the same moment, was quicker
                    if "duplicate column" not in str(e):
                        raise

    def tidy(self) -> None:
        """At the start of the app: anything left open by a crash is closed, never silently resumed."""
        now = time.time()
        self.run("UPDATE runs SET status='interrupted', ended=? WHERE ended IS NULL", now)
        self.run("UPDATE approvals SET status='expired', decided=? WHERE status='pending'", now)

    def all(self, sql: str, *a) -> list[dict]:
        return [dict(r) for r in self.conn.execute(sql, a)]

    def one(self, sql: str, *a) -> dict | None:
        r = self.conn.execute(sql, a).fetchone()
        return dict(r) if r else None

    def run(self, sql: str, *a) -> int:
        return self.conn.execute(sql, a).lastrowid

    def get(self, key: str, default=None):
        r = self.one("SELECT value FROM settings WHERE key=?", key)
        return json.loads(r["value"]) if r else default

    def set(self, key: str, value) -> None:
        self.run("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", key, json.dumps(value))

    def close(self) -> None:
        self.conn.close()
