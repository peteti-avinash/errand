"""Sharing the graphics card: wait while other programs need it. Without nvidia-smi (AMD, Mac, no GPU) nothing is checked."""
import asyncio
import shutil
import time
from pathlib import Path

BUSY_MB = 1500
PCI = Path("/sys/bus/pci/devices")
_total = 0  # MB, known after the first look


def _states() -> list[str]:
    try:
        return [(d / "power/runtime_status").read_text().strip() for d in PCI.iterdir() if (d / "vendor").read_text().strip() == "0x10de" and (d / "class").read_text().startswith("0x03")]
    except OSError:
        return []


BROKEN = "The graphics chip of this computer has stopped, so the AI model here is many times slower. Restarting the computer brings it back."


def broken() -> bool:
    """The driver gave up, for example because memory ran out while the chip went to sleep. Everything then runs on the processor, and only a restart helps."""
    return "error" in _states()


def asleep() -> bool:
    """A laptop switches its NVIDIA chip off while nobody needs it. Asking nvidia-smi would wake it, which costs power, and some laptops show a message each time. Only known on Linux."""
    states = _states()
    return bool(states) and all(s == "suspended" for s in states)


async def usage() -> tuple[int, int] | None:
    """(used, total) in MB."""
    global _total
    if _total and asleep():
        return 0, _total
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        p = await asyncio.create_subprocess_exec(exe, "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits",
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(p.communicate(), 5)
        used, total = out.decode().splitlines()[0].split(",")
        _total = int(total)
        return int(used), _total
    except (OSError, ValueError, IndexError, TimeoutError):
        return None


async def others(ollama) -> int:
    """MB used by programs other than Ollama's models."""
    if asleep():
        return 0
    u = await usage()
    if not u:
        return 0
    mine = sum(m.get("size_vram", 0) for m in await ollama.loaded()) / 1e6
    return max(0, int(u[0] - mine))


async def wait_until_free(ollama, model: str, on_wait=None, patience: float | None = None) -> bool:
    """False if the card is still busy after `patience` seconds. Without patience it waits as long as it takes."""
    told, end = False, None if patience is None else time.monotonic() + patience
    while True:
        if any(m.get("name") == model for m in await ollama.loaded()) or await others(ollama) < BUSY_MB:
            return True
        if end and time.monotonic() > end:
            return False
        if on_wait and not told:
            told = True
            await on_wait("Another program is using the graphics card. Waiting for it to finish…")
        await asyncio.sleep(2 if end else 5)


def free_memory() -> int | None:
    """MB that programs can still use. Only known on Linux."""
    try:
        with open("/proc/meminfo") as f:
            return next(int(x.split()[1]) // 1024 for x in f if x.startswith("MemAvailable"))
    except (OSError, StopIteration, ValueError):
        return None


def low_memory(mb: int = 1500) -> bool:
    """Little free memory now, or Linux had to stop a program for it. Only known on Linux; elsewhere it says no."""
    try:
        with open("/proc/meminfo") as f:
            m = {k: int(v.split()[0]) // 1024 for k, v in (x.split(":", 1) for x in f)}
        return m["MemAvailable"] < mb or (m["SwapTotal"] > 0 and m["SwapFree"] < m["SwapTotal"] * 0.1)
    except (OSError, KeyError, ValueError):
        return False
