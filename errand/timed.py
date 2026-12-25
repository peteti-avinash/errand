""""Write a script, 45 seconds": as many words as can be said in that time. A model wrote 160 words for it, and they take more than a minute."""
import re

PACE = 2.5  # words a second, read aloud at a normal speed
_SAID = re.compile(r"\b(?:script|voice ?over|narration|speech|monologue|shorts|(?:yt|you ?tube) short|reels?|intro|toast)\b", re.I)
_LONG = re.compile(r"\b(\d{1,3}(?:\.\d)?|one|two|three|five|half a)[\s-]*(seconds?|secs?|s|minutes?|mins?)\b", re.I)
_WRITES = re.compile(r"\b(?:write|make|give|create|draft|need|want|script)\b", re.I)
_CLAIM = re.compile(r"\n+[*_(\s]*(?:about|around|approx\w*\.?|roughly|~|≈|total:?|word count:?)?\s*(\d{2,4})\s+words[^\n]{0,30}$", re.I)


def wanted(text: str) -> int:
    """How many seconds what is to be written has to last, read aloud. 0: nothing was said about it."""
    if len(text) > 400 or not _SAID.search(text) or not _WRITES.search(text) or len(m := _LONG.findall(text)) != 1:
        return 0
    n = {"one": 1, "two": 2, "three": 3, "five": 5, "half a": .5}.get(m[0][0].lower()) or float(m[0][0])
    n *= 60 if m[0][1].lower().startswith("m") else 1
    return int(n) if 5 <= n <= 1800 else 0


def spoken(text: str) -> int:
    """The words of a script that are said: not "[0–10 sec]", "**Hook:**", "(music fades)" or what the writer says about it."""
    n = 0
    text = re.split(r"\n\s*(?:---+|\*\*\*+)\s*(?=\n)(?=(?:.*\n?){1,8}$)", text)[0] if len(text) > 200 else text  # below a line at the end the writer speaks about the script
    lines = text.split("\n")
    voice = [x for x in lines if re.match(r"\W*(?:narrator|voice ?-?over|vo|v\.o\.|speaker|host)\b[^:\n]{0,20}:\W*\w", x, re.I)]
    for x in voice or lines:  # where the voice is marked, the rest is what is seen
        x = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", x)
        if re.match(r"\s*(?:#|---|\||[*_(]*(?:(?:I )?assumed|Note|Tip|Here(?:'s| is)|This (?:script|is)|Let me know|Want me|Visuals?\b|Total|About \d))", x, re.I):
            continue
        x = re.sub(r"^\W*[A-Z][\w /–-]{0,24}:\W*(?=\S|$)", " ", re.sub(r"^\s*\**\s*\d[\d:–\s-]*(?:s|secs?|seconds?)?\s*\**\s*:?", " ", x))
        n += len(re.findall(r"[^\W_][\w'’%.,-]*", x))
    return n


def note(seconds: int) -> str:
    return (f"(Note from the app, not the user: {seconds} seconds read aloud are about {round(seconds * PACE)} words. Keep the words that are said to {round(seconds * PACE * .9)} to {round(seconds * PACE)} in all, "
            "so few sentences for each part. Do not mention this note or a number of words.)")


def other_length(seconds: int, words: int) -> str:
    if words < seconds * PACE:
        return (f"(Note from the app, not the user: that has only {words} words to say, which takes about {round(words / PACE)} seconds. It has to last {seconds}. Write it again with about {round(seconds * PACE)} words that are said: "
                "one or two more facts that you are sure of, no filler. Do not mention this note or a number of words.)")
    return (f"(Note from the app, not the user: that has {words} words to say, which takes about {round(words / PACE)} seconds. It has to last {seconds}. Write it again with at most {round(seconds * PACE)} words that are said. "
            "Leave out whole sentences and keep the strongest. Do not mention this note or a number of words.)")


def latin(text: str) -> bool:
    """Telugu and Hindi are said at another pace, and their words are counted in another way."""
    return sum(ord(c) > 0x8FF and ord(c) < 0xE00 for c in text) < 10


def fits(text: str, seconds: int) -> bool:
    return seconds * PACE * .78 <= spoken(text) <= seconds * PACE * 1.08


def off(text: str, seconds: int) -> float:
    """How far it is from the length that was asked for."""
    return abs(spoken(text) - seconds * PACE)


def lasts(text: str) -> str:
    n = spoken(text)
    s = round(n / PACE)
    return f"Read aloud, this takes about {f'{s} seconds' if s < 100 else f'{s // 60} min {s % 60:02d} s'} ({n} words)."


def counted(text: str) -> str:
    """A number of words that the model gives at the end is a guess. It gets the right one."""
    if not (m := _CLAIM.search(text)):
        return text
    n = len(re.findall(r"[^\W_][\w'’.,-]*", re.sub(r"\[[^\]]*\]", " ", text[:m.start()])))
    return text if abs(n - int(m[1])) <= max(2, n * .03) else text[:m.start(1)] + str(n) + text[m.end(1):]
