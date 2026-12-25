"""What the user tells Errand about Errand itself: its look, its search engine, its messages, and this chat. A model asked for this says "done" and does nothing."""
import re

from .browser.sites import ENGINES

_L = r"^\W*(?:(?:hey|hi|ok(?:ay)?|errand|now|please|pls|plz|can you|could you|will you|just|and|i want(?: you)?(?: to)?)\b[\s,]*)*"
_E = r"(?:\s+(?:please|pls|now|again|for me|from now on|always|errand|in errand|for errand|by default))*\W*$"
_CHAT = r"(?:this|the|our|my|current|whole|entire|full)(?:\s+(?:current|whole|entire|full))?\s+(?:chat|conversation|errand)(?:\s+history)?"
_NAMES = {"google": "Google", "duckduckgo": "DuckDuckGo", "duck duck go": "DuckDuckGo", "bing": "Bing", "brave": "Brave Search", "brave search": "Brave Search", "yahoo": "Yahoo"}
_EN = "(?P<v>" + "|".join(sorted(_NAMES, key=len, reverse=True)) + ")"
_WAYS = [("theme", rf"{_L}(?:(?:switch|change|go|turn|put|set|use|enable|activate|make)\b\s*(?:it|errand|the (?:screen|app|look|theme)|everything|on|back)?\s*(?:in)?(?:to)?\s*(?:the\s+)?)?(?P<v>dark|night|black|light|day|white|bright)\s*(?:mode|theme|look)(?:\s+on)?{_E}"),
         ("other", rf"{_L}(?:(?:turn|switch)\s+off|disable|stop|no(?: more)?|leave)\s+(?:the\s+)?(?P<v>dark|night|light|day)\s*(?:mode|theme|look){_E}|{_L}(?:turn|switch)\s+(?:the\s+)?(?P<v2>dark|night|light|day)\s*(?:mode|theme|look)\s+off{_E}"),
         ("auto", rf"{_L}(?:use|follow|match)\s+(?:the\s+)?(?:look|theme|mode)?\s*(?:of\s+)?(?:my|the)\s+(?:computer|system|laptop)(?:['’]s)?\s+(?:look|theme|mode){_E}"),
         ("search", rf"{_L}(?:use|set|make|take)\s+{_EN}\s+(?:as|for)\s+(?:(?:my|the|your|every|all)\s+)*(?:default\s+)?(?:search(?:es|ing)?(?:\s+engine)?){_E}|{_L}(?:change|switch|set)\s+(?:(?:my|the|your)\s+)?(?:default\s+)?search(?:\s+engine)?\s+to\s+{_EN.replace('<v>', '<v2>')}{_E}|{_L}always\s+(?:search|use)\s+(?:(?:with|on|using|in)\s+)?{_EN.replace('<v>', '<v3>')}(?:\s+(?:to|for)\s+search(?:ing)?)?{_E}"),
         ("quiet", rf"{_L}(?:stop|turn off|switch off|disable|no more|mute|don['’]?t (?:send|show)(?: me)?)\s+(?:(?:sending|showing)\s+(?:me\s+)?)?(?:(?:me|the|your|all|any|these|those)\s+)*(?P<own>desktop\s+|errand\s+|errand['’]s\s+)?(?:notifications?|desktop messages?|pop-?up messages?)(?P<own2>\s+(?:from|of|by)\s+(?:errand|you))?{_E}"),
         ("loud", rf"{_L}(?:turn on|switch on|enable|allow|start|show(?: me)?|send me)\s+(?:(?:the|your|all)\s+)*(?:desktop\s+|errand\s+|errand['’]s\s+)(?:notifications?|messages?){_E}"),
         ("rename", rf"{_L}(?:rename|name|call|title)\s+{_CHAT}\s+(?:to|as)?\s*[:\"'“‘]?(?P<v>.{{1,80}}?)[\"'”’]?\W*$|{_L}change\s+(?:the\s+)?(?:name|title)\s+of\s+{_CHAT}\s+to\s+[\"'“‘]?(?P<v2>.{{1,80}}?)[\"'”’]?\W*$"),
         ("file", rf"{_L}(?:export|save|download|convert|turn|make|give me|get me|get)\s+{_CHAT}(?:\s+(?:as|to|into|in))?(?:\s+(?:an?\s+)?(?P<v>word|docx?|text|txt|markdown|md|pdf|file)(?:\s+(?:file|document|format|doc))?)?{_E}"),
         ("pin", rf"{_L}pin\s+{_CHAT}(?:\s+(?:to|at|on)\s+(?:the\s+)?top)?{_E}"), ("unpin", rf"{_L}unpin\s+{_CHAT}{_E}"),
         ("sure", rf"^\W*yes,? delete this chat\W*$"), ("delete", rf"{_L}(?:delete|remove|erase|clear|wipe)\s+{_CHAT}{_E}"),
         ("deleteall", rf"{_L}(?:delete|remove|erase|clear|wipe)\s+(?:(?:all|every|my|our|the|of|old|previous|past)\s+)*(?:chats|conversations|errands|chat history){_E}")]


def read(text: str) -> dict | None:
    """{do, v}, or None if this is about something else."""
    t = " ".join(text.split())
    if len(t) > 160:
        return None
    for do, rx in _WAYS:
        if m := re.match(rx, t, re.I):
            g = m.groupdict()
            v = next((x for k, x in g.items() if k.startswith("v") and x), "") or ""
            low = v.lower()
            if do == "theme":
                return {"do": "theme", "v": "dark" if low in ("dark", "night", "black") else "light"}
            if do == "other":
                return {"do": "theme", "v": "light" if low in ("dark", "night") else "dark"}
            if do == "auto":
                return {"do": "theme", "v": "auto"}
            if do == "search":
                return {"do": "search", "v": _NAMES[low]}
            if do in ("quiet", "loud"):
                return {"do": do, "v": bool(g.get("own") or g.get("own2") or "desktop" in t.lower())}  # said that Errand's own are meant?
            if do == "file":
                return {"do": "file", "v": "md" if low in ("text", "txt", "markdown", "md") else "docx", "pdf": low == "pdf"}
            return {"do": do, "v": v.strip()}
    return None


def address(engine: str) -> str:
    return ENGINES[engine]


def transcript(title: str, messages: list[dict]) -> str:
    """A whole chat as text, for a file."""
    out = [f"# {title}"]
    for m in messages:
        if m["meta"].get("error") or m["meta"].get("file", {}).get("chat") or not m["content"].strip():
            continue
        out.append(f"**You:** {m['content'].strip()}" if m["role"] == "user" else re.sub(r"^#{1,3} ", "#### ", m["content"].strip(), flags=re.M))
    return "\n\n".join(out)
