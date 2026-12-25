"""Where Errand keeps its data. Set ERRAND_HOME to move it (tests do)."""
import os
import shutil
import sys
import time
from pathlib import Path


def work() -> Path:
    """For files that are only needed for a while: tests and practice tasks. On the disk, because on many Linux computers /tmp is kept in memory, and a few hundred Chrome profiles fill it."""
    p = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "errand"
    p.mkdir(parents=True, exist_ok=True)
    return p


def sweep(folder: Path, prefix: str, hours: float = 24) -> None:
    """What a run left behind that was stopped the hard way."""
    for d in folder.glob(f"{prefix}*"):
        try:
            if d.is_dir() and not d.is_symlink() and time.time() - d.stat().st_mtime > hours * 3600:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def home() -> Path:
    if os.environ.get("ERRAND_HOME"):
        p = Path(os.environ["ERRAND_HOME"])
    elif sys.platform == "win32":
        p = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "errand"
    elif sys.platform == "darwin":
        p = Path.home() / "Library/Application Support/errand"
    else:
        p = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "errand"
    p.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        p.chmod(0o700)
    return p
