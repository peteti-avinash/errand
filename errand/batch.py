"""Several things handed over in one message: "do these: 1. ... 2. ... 3. ...". Each gets its own errand and they run side by side, or one after the other when one needs the one before it."""
import re

MOST = 8
_ITEM = re.compile(r"^\s*(?:\(?\d{1,2}[.):]|[-*•+]|\(?[a-h]\))\s+(?=\S)(.+?)\s*$", re.I)
_WHAT = r"(?:things?|tasks?|jobs?|errands?|works?|requests?|to-?dos?|list)"
_HEAD = re.compile(r"^\W*(?:(?:please|pls|plz|can you|could you|hey|hi|hello|ok(?:ay)?|now|errand|i (?:want|need) you to|i have)\b[\s,]*)*(?:(?:do|handle|finish|complete|run|start|work on|take care of|help me with|get)\s+(?:all\s+)?(?:of\s+)?"
                   rf"(?:(?:these|the following|this|my|some|\d+|two|three|four|five|a few)\s*)+{_WHAT}?(?:\s+done)?|(?:my\s+|today['’]?s\s+|these\s+|\d+\s+|two\s+|three\s+|four\s+|five\s+)*{_WHAT}(?:\s+(?:to do|for you|for today|i need(?: done)?))?)"
                   r"(?:\s+(?:for me|at once|all at once|at the same time|together|today|now|in parallel|side by side|please|quickly))*\W*$", re.I)
_LEAD = r"^\W*(?:(?:please|pls|plz|also|and|then|can you|could you|i (?:want|need) (?:you )?to|help me(?: to)?|now)\b[\s,]*)*"
_ASKS = re.compile(_LEAD + r"(?:find|search|look|check|compare|write|draft|make|create|plan|suggest|recommend|summari[sz]e|explain|translate|remind|book|order|open|play|tell|show|give|list|get|calculate|convert|set|add|track|watch|buy|prepare|generate|build|design|send|read|"
                   r"research|work out|figure out|choose|pick|download|save|what|who|when|where|which|why|how|is|are|does|do|did|can|will|should|has|have)\b", re.I)
_TOPIC = re.compile(r"\b(?:weather|forecast|prices?|rates?|news|scores?|distance|fares?|timings?|result|meaning|recipe|difference|vs)\b", re.I)
_LEANS = re.compile(r"(?:^\W*(?:and\s+)?(?:then|after (?:that|this)|next|finally)\b|\b(?:it|them|those|that one|this one|the (?:first|second|third|last|cheapest|best|above|same|other) (?:one|two|three|result|option)s?|the (?:results?|answers?|above|summary)|(?:from|of|about|with) (?:that|this|these))\b)", re.I)


def asks(item: str) -> bool:
    """A request that can stand alone, not "milk" and not half a sentence."""
    return 4 <= len(item) <= 300 and len(item.split()) > 1 and (_ASKS.match(item) is not None or _TOPIC.search(item) is not None)


def split(text: str, heavy=lambda t: False) -> dict | None:
    """{items, order}: order when one needs the one before it. heavy: needs a website or makes a file; a list of plain questions is better answered in one go."""
    text = text.strip()
    if len(text) > 2500 or "```" in text:
        return None
    lines = [x for x in text.split("\n") if x.strip()]
    head, items = False, []
    if len(lines) > 1:
        rest = lines
        if not _ITEM.match(lines[0]) and _HEAD.match(lines[0]):
            head, rest = True, lines[1:]
        marks = [_ITEM.match(x) for x in rest]
        if all(marks):
            items = [m[1] for m in marks]
        elif not any(marks) and (head or len(rest) > 1):
            items = [x.strip() for x in rest]
    elif m := re.match(r"^(.{2,90}?)\s*(?::|[-–—]\s)\s*(.+)$", text):
        if _HEAD.match(m[1]):
            head, rest = True, m[2]
            numbered = re.split(r"(?:^|\s+)\(?\d{1,2}[.)]\s+", rest)
            items = [x for x in numbered if x.strip()] if len(numbered) > 2 else re.split(r"\s*;\s*", rest) if ";" in rest else re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+(?=" + _ASKS.pattern.removeprefix(_LEAD) + ")", rest, flags=re.I)
    elif len(numbered := re.split(r"(?:^|\s+)\(?\d{1,2}[.)]\s+", text)) > 2 and not numbered[0].strip():
        items = numbered[1:]
    items = [x.strip(" ;,") for x in items if x and x.strip(" ;,")]
    if not 2 <= len(items) <= MOST or not all(asks(x) for x in items) or not (head or any(heavy(x) for x in items)):
        return None
    return {"items": items, "order": any(_LEANS.search(x) for x in items[1:])}


def gist(text: str, most: int = 240) -> str:
    """The answer in one or two sentences, for the list of what is done."""
    name = ""
    for part in re.split(r"\n\s*\n", text.strip()):
        t = part.strip()
        if m := re.fullmatch(r"\*\*([^*\n]{2,70}?)[.:]?\*\*", t):  # only a name, such as the city above its weather
            name = name or f"{m[1]}: "
            continue
        if not t or t.startswith(("#", "|", "```", "---")) or re.match(r"(?:here(?:['’]s| is| are)|sure)\b[^\n]*:$", t, re.I):
            continue
        t = re.sub(r"^\s*(?:[-*+•]|\d{1,2}[.)])\s+", "", t.split("\n")[0] if re.match(r"\s*(?:[-*+•]|\d{1,2}[.)])\s", t) else " ".join(t.split()))
        t = name + re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
        if len(t) <= most:
            return t
        cut = t[:most]
        stop = max(cut.rfind(". "), cut.rfind("। "), cut.rfind("! "), cut.rfind("? "))
        t = cut[:stop + 1] if stop > 60 else cut.rsplit(" ", 1)[0] + "…"
        return t + "**" if t.count("**") % 2 else t
    return name[:-2] or next((re.sub(r"^#+\s*", "", x).strip() for x in text.split("\n") if x.strip("#|-` ")), "")[:most]
