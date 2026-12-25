"""Reads an answer aloud with a voice that is already on this computer (espeak-ng or flite). Nothing is sent anywhere. Where neither is installed, the browser's own voice is used."""
import asyncio
import re
import shutil
import tempfile
from pathlib import Path

MOST, PART = 20_000, 700  # characters of an answer that are read, and about how many at a time, so that it starts at once
_ASK = re.compile(r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|now|and|can you|could you|will you)\b[\s,]*)*(?:(?:read|say|speak|play)\s+(?:(?:this|that|it|these|the (?:answer|text|page|story|poem|above|last answer|brief|news)|your (?:answer|last answer|reply))\s+)?(?:(?:out\s+)?(?:aloud|loud(?:ly)?)|to me)|speak\s+(?:it|this|that|the answer)|read\s+(?:it|this|that)\s+for\s+me)(?:\s+(?:aloud|please|now|to me|again))*\W*$", re.I)
_STOP = re.compile(r"^\W*(?:(?:please|ok(?:ay)?|hey)\b[\s,]*)*(?:(?:stop|quit)\s+(?:reading|speaking|talking)(?:\s+(?:aloud|out loud|now|please|it|this|to me))*|be quiet|silence|shut up|shush)\W*$", re.I)
_SCRIPTS = [("te", "\u0c00", "\u0c7f"), ("hi", "\u0900", "\u097f"), ("ta", "\u0b80", "\u0bff"), ("kn", "\u0c80", "\u0cff"), ("ml", "\u0d00", "\u0d7f"), ("bn", "\u0980", "\u09ff"), ("gu", "\u0a80", "\u0aff"), ("pa", "\u0a00", "\u0a7f"), ("ar", "\u0600", "\u06ff")]


def read(text: str) -> str:
    """"aloud", "stop" or nothing."""
    t = " ".join(text.split())
    return "" if len(t) > 80 else "aloud" if _ASK.match(t) else "stop" if _STOP.match(t) else ""


def language(text: str) -> str:
    """By its letters. "en" for everything in Latin letters."""
    n = {k: sum(a <= c <= b for c in text) for k, a, b in _SCRIPTS}
    k = max(n, key=n.get)
    return k if n[k] * 3 > sum(c.isalpha() for c in text) else "en"


def plain(text: str) -> str:
    """What is said of an answer: no signs of formatting, no addresses, tables line by line."""
    t = re.sub(r"```.*?(?:```|\Z)", "\nHere stands a piece of code.\n", text[:MOST], flags=re.S)
    t = re.sub(r"!?\[([^\]]*)\]\([^)\s]*\)", r"\1", t)
    t = re.sub(r"https?://(?:www\.)?([\w.-]+)\S*", r"\1", t)
    out = []
    for line in t.splitlines():
        line = line.strip()
        if re.fullmatch(r"[|:\-\s*_=]+", line):
            continue
        if line.startswith("|"):
            line = ", ".join(c.strip() for c in line.strip("|").split("|") if c.strip())
        line = re.sub(r"^(?:#{1,6}|>|[-*•])\s+", "", line)
        line = re.sub(r"[*_`~#<>|\\]+", "", line)
        line = re.sub("[\U0001f000-\U0001ffff\u2600-\u27bf\ufe0f\u200d]", "", line)
        line = re.sub(r"₹\s?([\d,.]*\d)", r"\1 rupees", line)
        line = re.sub(r"(\d)\s*[–—]\s*(\d)", r"\1 to \2", line).replace(" – ", ", ").replace(" — ", ", ").replace("→", " to ").replace("°C", " degrees").strip()
        if re.search(r"\w", line):
            out.append(line if line[-1] in ".!?:;,।" else line + ".")
    return "\n".join(out)


def parts(text: str) -> list[str]:
    """In pieces of a few sentences."""
    out, now = [], ""
    for s in re.split(r"(?<=[.!?।])\s+|\n", plain(text)):
        while len(s) > PART:  # one endless sentence
            cut = s.rfind(" ", 0, PART) if " " in s[:PART] else PART
            out, now, s = [*out, *([now] if now else []), s[:cut]], "", s[cut:].strip()
        if now and len(now) + len(s) > (PART if out else 200):  # the first piece is short, so the voice begins quickly
            out.append(now)
            now = ""
        now = f"{now} {s}".strip()
    return out + [now] if now else out


def voice(lang: str) -> str:
    """The program that speaks this language, or nothing."""
    return (shutil.which("flite") if lang == "en" else None) or shutil.which("espeak-ng") or shutil.which("espeak") or ""


async def speak(text: str, lang: str) -> bytes:
    """One piece as sound (WAV)."""
    exe = voice(lang)
    if not exe:
        raise ValueError("There is no voice program on this computer.")
    with tempfile.TemporaryDirectory(prefix="errand-voice-") as d:
        said, wav = Path(d) / "said.txt", Path(d) / "said.wav"
        said.write_text(text, "utf-8")
        args = ["-voice", "slt", "-f", str(said), "-o", str(wav)] if Path(exe).name == "flite" else ["-v", "en-us" if lang == "en" else lang, "-s", "155", "-f", str(said), "-w", str(wav)]
        p = await asyncio.create_subprocess_exec(exe, *args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            await asyncio.wait_for(p.wait(), 30)
        except BaseException:
            if p.returncode is None:
                p.kill()
                await p.wait()
            raise
        if p.returncode or not wav.is_file():
            raise ValueError("The voice program on this computer did not work.")
        return wav.read_bytes()
