"""What Errand remembers about the user, answered here. With a cloud model the notes stay on this computer, so the model cannot know them, and it said that there were none."""
import datetime as dt
import re

from . import days
from .agent.tools import subject

_LEAD = r"^\W*(?:(?:hey|hi|ok(?:ay)?|so|and|please|pls|can you|could you|tell me|do you (?:know|remember))\b[\s,]*)*"
KNOW = re.compile(_LEAD + r"(?:what (?:do|did|have) you (?:know|remember(?:ed)?|sav(?:e|ed)|not(?:e|ed)|learn(?:ed)?|have)(?: (?:about|on) (?:me|us))?|what have i told you(?: about (?:me|myself))?|(?:show|list|see)(?: me)? (?:my|your|all|the|all my) (?:notes|memories|memory)|what(?:['’]s| is) in your memory|(?:do you )?(?:know|remember) (?:anything )?about me|who am i|about me)[?.!\s]*$", re.I)
_FORGET = re.compile(_LEAD + r"(?:forget|(?:delete|remove|erase)(?: (?:the|my|that|your))? (?:notes?|memory|memories|facts?))\s*(?:(?:about|that|on|of|says?|saying)\s+)*(?P<x>.*?)[.!\s]*$", re.I)
_ALL = re.compile(r"(?:everything|all)(?: (?:about me|you (?:know|remember)|of it|of them|notes|memories))*|", re.I)
EVERY = re.compile(r"^\W*delete all notes\W*$", re.I)
_MINE = re.compile(_LEAD + r"(?:what|whats|when|whens|who|whos|where|which|how (?:old|tall|many|much)|am|do|did|is)\b(?!.*\b(?:should|can|could|would|will)\b).*\b(?:my|i|me|mine)\b", re.I)
DAY = re.compile(_LEAD + r"what (?:did|have|all did) (?:i|we) (?:ask(?:ed)?(?: you)?|talk(?:ed)? about|discuss(?:ed)?|sa(?:y|id)|search(?:ed)?(?: for)?|do|done)\s*(?:to you |with you |about )?(?:on )?(?P<d>today|yesterday|(?:this|last) (?:week|month)|(?:last )?(?:mon|tues|wednes|thurs|fri|satur|sun)day)[?.!\s]*$", re.I)

# food that a note forbids. Words of the answer, by what the note says
_KIND = {"nut": "nut|almond|cashew|walnut|pistachio|hazelnut|pecan|peanut|badam|kaju|praline|nutella", "peanut": "peanut|groundnut|satay|mungfali|palli", "groundnut": "peanut|groundnut|satay", "milk": "milk|cheese|paneer|butter|curd|yogh?urt|cream|ghee|lassi|milkshake|buttermilk|raita|kheer",
         "wheat": "wheat|bread|toast|sandwich|roti|chapati|naan|pasta|noodle|maida|paratha|samosa|pizza|cake|biscuit|cookie|cracker|semolina|upma", "seafood": "seafood|fish|prawn|shrimp|crab|lobster|salmon|tuna|squid|oyster|mussel|sushi", "egg": "egg|omelette|omelet|mayonnaise|mayo|meringue", "soy": "soy|soya|tofu|edamame|tempeh",
         "meat": "chicken|mutton|beef|pork|lamb|bacon|ham|sausage|turkey|meat|fish|prawn|shrimp|crab|salmon|tuna|keema|pepperoni", "sesame": "sesame|tahini|hummus|til"}
_KIND |= {"dairy": _KIND["milk"], "lactose": _KIND["milk"], "gluten": _KIND["wheat"], "shellfish": "shellfish|prawn|shrimp|crab|lobster|oyster|mussel|squid", "fish": "fish|salmon|tuna|sushi|sardine|anchov", "soya": _KIND["soy"]}
_NO = re.compile(r"\ballerg(?:ic|y|ies)\s+(?:to|of|against)\s+(?P<a>[a-z ,/&]+)|\b(?P<b>[a-z]+)[- ](?:intoleran(?:t|ce)|allergy)\b|\b(?:can(?:no|['’])?t|must not|do(?:es)?(?: not|n['’]?t)|never|not allowed to)\s+(?:eat|have|drink)\s+(?P<c>[a-z ,/&]+)", re.I)
_FOOD = re.compile(r"\b(?:eat|eating|food|snacks?|recipes?|cook\w*|bak(?:e|ing)|dinner|lunch|breakfast|brunch|dish(?:es)?|meals?|drinks?|desserts?|sweets?|diet|menu|tiffin|restaurants?|cafe|ingredients?|smoothie|salad|soup|curry|khana|nashta|tasty|delicious|hungry|protein)\b", re.I)


def careful(answer: str, asked: str, facts: list[str]) -> str:
    """A warning if the answer offers food that a note forbids. It works with every model, and the note does not leave this computer."""
    if not (_FOOD.search(asked) or _FOOD.search(answer)):
        return ""
    for f in facts:
        bad: list[str] = []
        for m in _NO.finditer(f):
            for x in re.split(r"\s*(?:,|/|&|\band\b|\bor\b)\s*", next(g for g in m.groups() if g).lower()):
                x = re.sub(r"^(?:all|any|some|the|raw|eating)\s+", "", x.strip())
                if not x or x.split()[0] in ("i", "my", "they", "he", "she", "we", "is", "it"):
                    break
                x = " ".join(x.split()[:2])
                one = re.sub(r"(?<=[^s])s$", "", x)
                bad.append(_KIND.get(one) or _KIND.get(one.split()[-1]) or re.escape(one))
        if re.search(r"\b(?:vegetarian|vegan|jain)\b", f, re.I) and not re.search(r"\b(?:not|no longer|isn['’]?t|non)[- ](?:a )?(?:vegetarian|vegan)", f, re.I) and _FOOD.search(asked):
            bad.append(_KIND["meat"])
            if re.search(r"\bvegan\b", f, re.I):
                bad += [_KIND["milk"], _KIND["egg"], "honey"]
        if bad:
            for m in re.finditer(rf"\b(?:{'|'.join(bad)})(?:s|es)?\b", answer, re.I):
                before, after = answer[max(0, m.start() - 28):m.start()], answer[m.end():m.end() + 12]
                if re.search(r"\b(?:no|not|without|avoid\w*|skip|instead of|free of|free from|leave out|contains? no|never|vegan|plant[- ]based|dairy[- ]free|mock|coconut|almond|soy|oat|peanut)\W+(?:\w+\W+){0,2}$", before, re.I) and not (m[0].lower() in ("butter",) and re.search(r"peanut\W*$", before, re.I) and "peanut" in "|".join(bad)) or re.match(r"[- ]?(?:free|less)\b", after, re.I):
                    continue
                return f"Careful: this mentions {m[0].lower()}, and you told me: “{f}”"
    return ""


_KEEP = re.compile(r"^\W*(?:(?:please|pls|hey|ok(?:ay)?|and|also|can you|could you)\b[\s,]*)*(?:note(?:\s+(?:down|this|this down))?\s*(?::|-\s|\bthat\b)|(?:note|note down|remember)(?=\s+(?:my|our)\b.*\b(?:is|are)\b)|(?:make|take|add|save)\s+a\s+note\s*(?::|-\s|,|\bthat\b)|keep in mind(?:\s+that|\s*:)?|write down\s*(?::|\bthat\b)|(?:save|remember)\s+this\s*(?::|-\s)|remember\s*(?::|\bthat\b))\s*(?P<x>\S.*)$", re.I | re.S)
_SECRET = re.compile(r"\b(?:password|passcode|pass word|pin|cvv|otp|atm code)\b[^.\n]{0,24}?(?:\bis\b|=|:)\s*(?!(?:on|in|at|under|with|behind|written|the|my|same|not|saved|kept)\b)\S{3,}", re.I)


def told(text: str) -> tuple[str, str]:
    """(what to keep, what to say) for "note: the spare key is with uncle Ravi". A model said "I have noted it", and nothing was kept."""
    t = " ".join(text.split())
    if not (m := _KEEP.match(t)) or len(t) > 320 or t.endswith("?") or re.search(r"[.!?]\s+(?:please|now|then|and|write|tell|what|how|can|give|make)\b", t, re.I):
        return "", ""
    x = m["x"].strip(" .!\"“”")
    if len(x.split()) < 3 or re.match(r"(?:to|buy|call|pay|send|bring|book|finish|submit|when|how|what|who|why|where|if|this|it|me)\b", x, re.I):
        return "", ""
    if _SECRET.search(x):
        return "", "I did not keep that. A password or PIN is safer under **Accounts**: there it is encrypted, and no model gets to see it."
    x = x[:1].upper() + x[1:]
    return x, f"Noted for every chat: “{x}”. You can see or delete it on the Memory page."


_FIND = re.compile(_LEAD + r"(?:where(?:['’]?s| is| are| did i (?:keep|put))|who(?:['’]?s)? (?:has|got|is)|when(?:['’]?s| is)|what(?:['’]?s| is))\s+the\s+", re.I)


def _in(words: set[str], text: str) -> int:
    t = text.casefold()
    return sum(re.search(rf"\b{re.escape(w[:5])}", t) is not None for w in words)


THAT = re.compile(r"\W*(?:(?:and|so|ok(?:ay)?|but|then)\W+)*(?:(?:where|what|when|who|which one)(?:['’]?s|\s+(?:is|was|are|were))\s+(?:it|that|this|they|those|these|he|she)|where\s+did\s+i\s+(?:put|keep|leave|say)\s+(?:it|that|them)(?:\s+(?:is|was))?|what\s+did\s+i\s+(?:just\s+)?(?:say|tell you|note)|(?:say|repeat|tell me)\s+(?:it|that)(?:\s+again)?)(?:\s+(?:again|now|kept|exactly|then|please))*\W*$", re.I)


UNDO = re.compile(r"\W*(?:(?:no|ok(?:ay)?|please|actually|sorry)\W+)*(?:forget|delete|remove|erase|undo)\s+(?:it|that|this|(?:that|this|the(?:\s+last)?)\s+note)(?:\s+(?:note|again|now|please))*\W*$", re.I)


def about(text: str, rows: list[dict], withheld: bool) -> tuple[str, list[int]] | None:
    """The answer, and the notes to delete. None: this is about something else."""
    t = " ".join(text.split())
    if len(t) > 160:
        return None
    if KNOW.match(t):
        return ("This is what I remember about you:\n\n" + "\n".join(f"- {r['text']}" for r in rows) + "\n\nYou can change it on the Memory page, or write “forget that …”.") if rows else "I have no notes about you yet. Tell me something, for example “I am vegetarian”.", []
    if EVERY.match(t):
        return (f"Deleted all {len(rows)} notes." if len(rows) > 1 else "Deleted." if rows else "There are no notes."), [r["id"] for r in rows]
    if (m := _FORGET.match(t)) and not re.fullmatch(r"\W*(?:it|that|this|about it|the last (?:one|message)|what i said|to\b.*)\W*", m["x"], re.I) and (m["x"] or not re.search(r"\bforget\b", t, re.I)):
        if _ALL.fullmatch(m["x"]):
            return (f"That would delete all {len(rows)} notes about you, and they can't be brought back. If you want that, write “delete all notes”." if rows else "I have no notes about you."), []
        words = subject(m["x"])
        n = {r["id"]: _in(words, r["text"]) for r in rows}
        best = [r for r in rows if n[r["id"]] and n[r["id"]] >= max(1, len(words) * .6) and n[r["id"]] == max(n.values())]
        if best:
            return "I deleted this note: " + ", ".join(f"“{r['text'].rstrip('. ')}”" for r in best) + ". If part of it should stay, tell me again.", [r["id"] for r in best]
        return "I have no note about that." + (" Write “what do you know about me” to see them all." if rows else ""), []
    loose = not _MINE.match(t) and bool(_FIND.match(t))  # "where is the wifi password": only if one note has every word of it
    if (withheld and _MINE.match(t) or loose) and len(t.split()) <= 14 and (words := subject(re.sub(r"\b(?:any|some)(?:thing|one|body)?\b", "", t, flags=re.I))):
        hits = [r for r in rows if _in(words, r["text"]) == len(words)]
        if 0 < len(hits) <= (1 if loose else 3) and (not loose or len(words) > 1):
            return "You told me: " + ", ".join(f"“{r['text'].rstrip('. ')}”" for r in hits) + ".", []
    return None


_KIN = r"wife|husband|mother|mom|mum|father|dad|son|daughter|brother|sister|friend|boss|uncle|aunt|cousin|baby|girlfriend|boyfriend|partner|grandm\w+|grandf\w+|amma|nanna"
_BIRTH = re.compile(_LEAD + r"(?:(?P<old>how old (?:am i|(?:is|are) my (?P<w1>[\w ]{2,20}?))|(?:what(?:['’]?s| is) )?my (?:(?P<w2>[\w ]{2,20}?)['’]?s )?age)|(?:when(?:['’]?s| is)|what day is|how (?:many days|long)(?: (?:is it|left|are there|more))* (?:until|till|to|for|before)|days (?:until|till|to|for)) my (?:next )?(?:(?P<w3>[\w ]{2,20}?)['’]?s )?(?:next )?birth ?day)(?: now| today| exactly)?\W*$", re.I)


def birthday(text: str, rows: list[dict], today: dt.date | None = None) -> str:
    """"How old am I?" and "when is my wife's birthday?", worked out from a note that gives the day."""
    m = _BIRTH.match(" ".join(text.split()))
    if not m:
        return ""
    who, today = (m["w1"] or m["w2"] or m["w3"] or "").lower().strip(), today or dt.date.today()
    for r in rows:
        t = r["text"]
        if not re.search(r"\b(?:born|birth ?day|birth|dob)\b", t, re.I) or not (re.search(rf"\b{re.escape(who)}\b", t, re.I) if who else not re.search(rf"\b(?:{_KIN})\b|\b(?!today|it|user|let)[a-z]+['’]s birth", t, re.I)):
            continue
        d = re.search(rf"\b(?:(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({days._MON})|({days._MON})\s+(\d{{1,2}})(?:st|nd|rd|th)?)\b(?:,?\s+(\d{{4}}))?", t, re.I)
        if not d:
            continue
        day, month, year = int(d[1] or d[4]), [x[:3].lower() for x in days.MONTHS].index((d[2] or d[3])[:3].lower()) + 1, int(d[5] or 0)
        try:
            dt.date(year or 2024, month, day)
        except ValueError:
            continue
        on = lambda y: dt.date(y, month, day) if (month, day) != (2, 29) or y % 4 == 0 and (y % 100 or y % 400 == 0) else dt.date(y, 3, 1)
        nxt = on(today.year) if on(today.year) >= today else on(today.year + 1)
        left, you = (nxt - today).days, f"Your {who}" if who else "You"
        far = "today" if not left else "tomorrow" if left == 1 else f"in {left} days"
        if m["old"]:
            if not year or year > today.year:
                return ""
            return f"{you} {'is' if who else 'are'} **{(nxt.year if not left else nxt.year - 1) - year}**, born on {day} {days.MONTHS[month - 1]} {year}." + (" Happy birthday!" if not left and not who else "")
        turns = f" {you} {'turns' if who else 'turn'} {nxt.year - year}." if year and year < nxt.year else ""
        return f"{you + '’s' if who else 'Your'} birthday is **{far}**{', on ' + days.long(nxt) if left > 1 else ''}.{turns}"
    return ""


def of_day(text: str, db, me: int) -> str:
    """"What did I ask you yesterday", "last week", "on Monday": the user's own messages of that time."""
    m = DAY.match(" ".join(text.split()))
    if not m:
        return ""
    d, today = " ".join(m["d"].lower().split()), dt.date.today()
    monday, one = today - dt.timedelta(today.weekday()), dt.timedelta(1)
    if d.endswith("week"):
        first, end = (monday, today + one) if d.startswith("this") else (monday - dt.timedelta(7), monday)
    elif d.endswith("month"):
        now = today.replace(day=1)
        first, end = (now, today + one) if d.startswith("this") else ((now - one).replace(day=1), now)
    else:  # today, yesterday, or the last day of that name
        back = 0 if d == "today" else 1 if d == "yesterday" else (today.weekday() - ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].index(d.removeprefix("last ")[:3])) % 7 or 7
        first = today - dt.timedelta(back)
        end = first + one
    rows = db.all("SELECT content, meta, created FROM messages WHERE role='user' AND id<>? AND created>=? AND created<? ORDER BY id", me, *(dt.datetime.combine(x, dt.time()).timestamp() for x in (first, end)))
    said: dict[str, dt.date] = {}
    for r in rows:
        if '"loop"' not in (r["meta"] or ""):
            said.setdefault(" ".join(r["content"].split())[:90], dt.date.fromtimestamp(r["created"]))
    many, name = (end - first).days > 1 or d.startswith("this"), lambda x: f"{x:%A}, {x.day} {x:%B}"
    when = d.capitalize() if many or d in ("today", "yesterday") else f"On {name(first)},"
    if not said:
        return f"{'Y' if d in ('today', 'yesterday') else when + ' y'}ou asked me nothing {'else ' if d == 'today' else ''}{d if d in ('today', 'yesterday') else ''}".rstrip() + "."
    if many:  # day by day
        by: dict[str, list[str]] = {}
        for x, on in said.items():
            by.setdefault(name(on), []).append(x)
        return f"{when} you asked me:\n\n" + "\n\n".join(f"**{k}**\n\n" + "\n".join(f"- {x}" for x in v[:6]) + (f"\n- and {len(v) - 6} more" if len(v) > 6 else "") for k, v in list(by.items())[-10:])
    more = f"\n\nThat is the end of it; there were {len(said)} in all." if len(said) > 15 else ""
    return f"{when} you asked me:\n\n" + "\n".join(f"- {x}" for x in list(said)[-15:]) + more
