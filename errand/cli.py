"""The `errand` command."""
import argparse
import asyncio
import getpass
import logging
import logging.handlers
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser

import httpx

from . import paths
from .app import command, create_app, token
from .models.router import DEFAULT_MODEL, PROVIDERS


def ask(port: int, path: str = "code") -> dict | None:
    """Asks the running server for something, or None if it isn't running."""
    try:
        r = httpx.post(f"http://127.0.0.1:{port}/api/{path}", headers={"Authorization": f"Bearer {token(paths.home())}"}, timeout=3)
        return r.json() if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None


def link(port: int) -> str | None:
    """A one-time sign-in link from the running server."""
    r = ask(port)
    return f"http://127.0.0.1:{port}/login?code={r['code']}" if r and "code" in r else None


def last_port(home) -> int:
    """Where Errand was started last. Two at the same time would use the same Chrome profile and the same database."""
    try:
        return int((home / "port").read_text())
    except (OSError, ValueError):
        return 0


def serve(port: int, show: bool) -> None:
    import uvicorn

    from .core import Core
    home = paths.home()
    file = logging.handlers.RotatingFileHandler(home / "errand.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[file, logging.StreamHandler()], format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    async def main() -> None:
        core = Core(home)

        def restart() -> None:
            nonlocal again
            again = srv.should_exit = True
        srv = uvicorn.Server(uvicorn.Config(create_app(core, port, restart), host="127.0.0.1", port=port, log_config=None, access_log=False, ws_max_size=65536))

        def opener() -> None:
            for _ in range(60):
                time.sleep(0.25)
                if url := link(port):
                    print(f"\nErrand is running. Open it here (works once):\n  {url}\nPress Ctrl+C to stop.\n", flush=True)
                    if show:
                        webbrowser.open(url)
                    return
        threading.Thread(target=opener, daemon=True).start()
        (home / "port").write_text(str(port))
        try:
            await srv.serve()
        finally:
            await core.close()
    again = False
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    if again:  # the same terminal, the new program
        print("Starting the new version…", flush=True)
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, "-c", "from errand.cli import main; main()", "--no-open", "--port", str(port)])


def free(port: int) -> bool:
    with socket.socket() as s:
        if os.name == "posix":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def setup() -> int:
    ok = True
    if any(shutil.which(c) for c in ("google-chrome", "google-chrome-stable", "chrome")) or sys.platform != "linux":
        print("Chrome: found, or checked at first use.")
    else:
        print("Chrome is not installed. Downloading a private copy of Chromium…")
        ok = subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"]).returncode == 0
    if not shutil.which("ollama"):
        print("Ollama is not installed. Get it from https://ollama.com to use a free model on this computer, or add an API key in Settings.")
    elif DEFAULT_MODEL not in subprocess.run(["ollama", "list"], capture_output=True, text=True).stdout:
        print(f"To use the free local model, run: ollama pull {DEFAULT_MODEL}   (about 6.6 GB)")
    else:
        print(f"Local model: {DEFAULT_MODEL} is ready.")
    return 0 if ok else 1


def save_key(pid: str) -> int:
    from .db import DB
    from .models.keys import KeyStore
    if pid not in PROVIDERS:
        print("Unknown provider. Choose one of: " + ", ".join(PROVIDERS))
        return 1
    key = sys.stdin.readline() if not sys.stdin.isatty() else getpass.getpass(f"{PROVIDERS[pid][0]} key (hidden): ")
    home = paths.home()
    db = DB(home / "errand.db")
    try:
        store = KeyStore(db, home)
        store.set(pid, key)
        print(f"Saved, encrypted. The key ends in {store.hint(pid)}")
    except ValueError as e:
        print(e)
        return 1
    finally:
        db.close()
    return 0


def main() -> None:
    p = argparse.ArgumentParser(prog="errand", description="A personal agent that runs on your own computer.")
    p.add_argument("command", nargs="?", default="start", choices=["start", "url", "setup", "key"])
    p.add_argument("name", nargs="?", help="provider, for the key command")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--no-open", action="store_true", help="do not open the web page")
    a = p.parse_args()
    if a.command == "setup":
        sys.exit(setup())
    if a.command == "key":
        sys.exit(save_key(a.name or ""))
    port = next((p for p in (a.port, last_port(paths.home())) if p and ask(p)), 0)
    if a.command == "start" and port and (now := ask(port)) and now.get("old") and not now.get("busy") and ask(port, "restart") is not None:
        print("Errand was updated, so the running one starts again with the new version.")
        time.sleep(1)
        for _ in range(60):
            if ask(port):
                break
            time.sleep(0.5)
    url = link(port) if port else None
    if a.command == "url" or url:
        print(url or f"Errand is not running. Start it with: {command()}")
        if url and a.command == "start" and not a.no_open:
            webbrowser.open(url)
        sys.exit(0 if url else 1)
    if not free(a.port):
        print(f"Another program already uses port {a.port}. Start Errand on another one: {command()} --port {a.port + 1}")
        sys.exit(1)
    serve(a.port, not a.no_open)
