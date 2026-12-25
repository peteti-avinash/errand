"""A quiz to take in the chat: "quiz me on the solar system", or on the answer or the file above. The model writes the questions, answers them a second time without seeing the key, and only those that agree are asked."""
import random
import re

MOST = 15
_N = r"(?P<n>\d{1,2}|a few|some|five|ten|three|fifteen|twenty)"
_LEAD = r"^\W*(?:(?:please|pls|plz|ok(?:ay)?|now|and|can you|could you|will you|i (?:want|need)(?: you)?(?: to)?|let['’]?s|hey|hi)\b[\s,]*)*"
_KIND = r"(?:mcqs?|multiple[- ]choice(?: questions?)?|quiz(?:zes)?(?: questions?)?|practice questions|objective questions|trivia(?: questions?)?)"
_ON = r"(?:\s+(?:on|about|from|of|for|in|over|based on|covering)\s+(?P<x>.{2,300}))?"
_ASKS = [re.compile(_LEAD + p, re.I | re.S) for p in (
    rf"(?:quiz|test|examine)\s+(?:me|us)(?:\s+with\s+{_N}\s+\w+)?{_ON}\W*$",
    rf"(?:ask|give|make|create|prepare|generate|set|write|start|take|do|have|play)\s+(?:me\s+|us\s+)?(?:an?\s+|the\s+|some\s+)?(?:short\s+|quick\s+|small\s+|little\s+|easy\s+|hard\s+)?(?:{_N}\s+)?(?:short\s+|quick\s+|easy\s+|hard\s+|difficult\s+|simple\s+)?(?:question\s+)?{_KIND}(?:\s+(?:for|to) (?:me|us))?(?:\s+with\s+\d{{1,2}}\s+questions?)?{_ON}\W*$",
    rf"ask\s+(?:me|us)\s+{_N}\s+(?:easy\s+|hard\s+|simple\s+|difficult\s+)?questions?{_ON}\W*$",
    rf"(?:{_N}\s+)?{_KIND}\s+(?:on|about|from|for)\s+(?P<x>.{{2,300}})$")]
_IT = re.compile(r"^(?:it|this|that|these|those|them|the (?:above|answer|text|file|pdf|document|page|notes?|chapter|topic|same)|(?:this|that) (?:\w+)|what (?:you|we) (?:said|just said|talked about|discussed)|above)\W*$", re.I)
_COUNT = {"a few": 5, "some": 5, "three": 3, "five": 5, "ten": 10, "fifteen": 15, "twenty": 15}


def wants(text: str) -> dict | None:
    """{n, about}: about is empty when the quiz is on what stands above."""
    t = " ".join(text.split())
    if len(t) > 400 or re.search(r"\b(?:website|site|app|online|google form|how (?:do|to)|what is|template|excel|word file|ppt|in (?:html|python|javascript|java)|code (?:for|of|a))\b", t, re.I):
        return None
    harder = re.search(r"[\s,]+with (hard|easi|eas)(?:er|y)? questions?(?: than before)?\W*$", t, re.I)
    t = t[:harder.start()] if harder else t
    for rx in _ASKS:
        if m := rx.match(t):
            g = m.groupdict()
            n = g.get("n") or (k[1] if (k := re.search(r"\bwith (\d{1,2}) questions?", t, re.I)) else None)
            x = re.sub(r"\s*\b(?:with|of|in|having)\s+\d{1,2}\s+questions?\b", "", g.get("x") or "", flags=re.I).strip(" .!?")
            n = _COUNT.get((n or "5").lower()) or int(n or 5)
            level = next((w for w in ("easy", "hard", "difficult", "simple") if re.search(rf"\b{w}\b", t, re.I) and w not in x.lower()), "hard" if harder and harder[1].lower() == "hard" else "easy" if harder else "")
            return {"n": max(2, min(MOST, n)), "about": "" if _IT.match(x) else x, "level": level}
    if m := _LO.match(t):
        n = (m["n"] or "5").lower()
        return {"n": max(2, min(MOST, _COUNT.get(n) or int(n))), "about": m["x"], "level": ""}
    return None


_LO = re.compile(rf"^\W*(?:(?:naku|naaku|nannu|mujhe|mujhse|mera|please|ok)\s+)*(?P<x>.{{2,120}}?)\s+(?:meeda|mida|gurinchi|par|pe|pai|ke baare? (?:mein|me)|lo nunchi)\s+(?:oka\s+|ek\s+|chinna\s+|chota sa\s+)?(?:{_N}\s+)?(?:quiz|mcqs?|prashnalu|questions?|sawaa?l)(?:\s+(?:pettu|pettandi|cheyy?i|cheyandi|adugu|adugandi|ivv?u|ivvandi|iyyi|lo|le lo|lijiye|karo|do|de do|dijiye|banao|pucho|puchho|poocho))?\W*$", re.I | re.S)


def more(text: str, last: dict) -> dict | None:
    """Right after a quiz: "make it harder", "5 more", "next quiz on rockets"."""
    t = " ".join(text.split()).strip(" .!?")
    t = re.sub(r"^(?:(?:please|pls|ok(?:ay)?|now|and|give me|ask me|show me|can you|do|make|i want)\s+)+|\s+(?:please|pls)$", "", t, flags=re.I)
    m = re.fullmatch(r"(?:(?:it|them|the questions|these)\s+)?(?:(?:a )?(?:bit|little|much)\s+)?(?:(?P<n>\d{1,2}|five|ten)\s+)?(?P<w>harder|tougher|more difficult|easier|simpler|more|new|another|next|again|one more|different|other)(?:\s+(?P<n2>\d{1,2}|five|ten))?(?:\s+(?:ones?|quiz|quizzes|round|questions?|mcqs?|time))*(?:\s+(?:on|about|from|for)\s+(?P<x>.{2,120}))?", t, re.I)
    if not m or m["x"] and m["w"].lower() in ("more", "new", "different", "other") and not re.search(r"\b(?:quiz\w*|questions?|mcqs?|round)\b", t[:m.start("x")], re.I):
        return None  # "more about article 21" wants to be told something
    n = (m["n"] or m["n2"] or "").lower()
    level = "hard" if re.match(r"hard|tough|more diff", m["w"], re.I) else "easy" if re.match(r"eas|simp", m["w"], re.I) else ""
    x = m["x"] if m["x"] and not _IT.match(m["x"]) else ""
    return {"n": max(2, min(MOST, _COUNT.get(n) or int(n or len(last["items"])))), "about": x or last["title"], "level": level}


def paper(q: dict) -> str:
    """The quiz as text, with the answers at the end: what is copied, printed or put into a file."""
    return f"# Quiz: {q['title']}\n\n" + "\n\n".join(f"**{i}. {x['q']}**\n\n" + "\n".join(f"- {'ABCD'[k]}) {o}" for k, o in enumerate(x["options"])) for i, x in enumerate(q["items"], 1)) + "\n\n## Answers\n\n" + "\n".join(f"{i}. {'ABCD'[x['right']]}) {x['options'][x['right']]}. {x['why']}".rstrip() for i, x in enumerate(q["items"], 1))


SHAPE = {"type": "object", "additionalProperties": False, "required": ["title", "items"], "properties": {"title": {"type": "string", "description": "2 to 5 words"}, "items": {"type": "array", "minItems": 2, "maxItems": 20, "items": {
    "type": "object", "additionalProperties": False, "required": ["q", "options", "right", "why"], "properties": {
        "q": {"type": "string"}, "options": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "string"}}, "right": {"type": "integer", "minimum": 0, "maximum": 3, "description": "the place of the right option: 0, 1, 2 or 3"},
        "why": {"type": "string", "description": "One short sentence: why that is right"}}}}}}
WRITE = ("Write a multiple-choice quiz. Each question has exactly four options: one is right beyond doubt, the other three are plausible and clearly wrong. No \"all of the above\", no trick questions, no question whose answer changes from year to year, "
         "no two questions about the same fact. Mix easy and harder ones. Keep questions under 25 words and options under 10. Write in simple English, unless the subject is given in another alphabet or another language is asked for.")
KEY = {"type": "object", "additionalProperties": False, "required": ["answers"], "properties": {"answers": {"type": "array", "items": {"type": "integer", "minimum": -1, "maximum": 3}}}}
SOLVE = "Answer this quiz carefully. For each question in order, give the number of the right option (0 to 3), or -1 if none or more than one is right, or if you are not completely sure of it."


def sound(got: dict) -> list[dict]:
    """Questions with four different options and a key that points at one of them, each question once."""
    out, seen = [], set()
    for x in got.get("items") or []:
        try:
            q, opts, right = " ".join(str(x["q"]).split()), [" ".join(str(o).split()) for o in x["options"]], int(x["right"])
            if all(re.match(rf"\(?(?:{a}|{i}|{i + 1})[).:]\s", o, re.I) for i, (a, o) in enumerate(zip("abcd", opts))):  # "A) Mars", but not the "B." of "B. R. Ambedkar"
                opts = [re.sub(r"^\(?\w[).:]\s+", "", o) for o in opts]
        except (KeyError, TypeError, ValueError):
            continue
        key = re.sub(r"\W+", "", q.casefold())
        if len(q) < 6 or key in seen or len(opts) != 4 or not all(opts) or len({o.casefold() for o in opts}) != 4 or not 0 <= right < 4 or any(a != b and re.search(rf"(?<!\w){re.escape(a.casefold())}(?!\w)", b.casefold()) and not re.search(r"\d", a) for a in opts for b in opts) or re.search(r"\b(?:all|none|both) of (?:the above|these)\b|\bboth [a-d] and [a-d]\b", " ".join(opts), re.I):
            continue
        first = [next(iter(re.findall(r"[^\W\d_]{4,}", o.casefold())), "") for o in opts]  # "Nalanda University" begins with the word that the question names
        if [i for i, w in enumerate(first) if w and re.search(rf"\b{w}\b", q.casefold())] == [right]:
            continue  # "Which ancient university was located in Nalanda?" says its own answer
        seen.add(key)
        out.append({"q": q, "options": opts, "right": right, "why": " ".join(str(x.get("why") or "").split())[:300]})
    return out


def sheet(items: list[dict]) -> str:
    return "\n\n".join(f"Question {i}: {x['q']}\n" + "\n".join(f"{k}: {o}" for k, o in enumerate(x["options"])) for i, x in enumerate(items, 1))


def agreed(items: list[dict], answers: list) -> list[dict]:
    return [x for x, a in zip(items, answers) if a == x["right"]]


def told(q: dict) -> str:
    """What a model gets to know of a quiz in the chat, so that "why is 3 wrong?" can be answered."""
    given = q.get("given") or []
    rows = []
    for i, x in enumerate(q["items"]):
        g = given[i] if i < len(given) else None
        rows.append(f"{i + 1}. {x['q']} Options: {'; '.join(x['options'])}. Right: {x['options'][x['right']]}." + (f" The user chose: {x['options'][g]}." if g is not None else " Not answered yet, so do not tell the answer unless asked."))
    return "\n".join(rows)


def mixed(items: list[dict], seed: int | None = None) -> list[dict]:
    """Models like to put the right one second. Numbers stay in their order."""
    r, out = random.Random(seed), []
    for x in items:
        right, opts = x["options"][x["right"]], list(x["options"])
        nums = [float(m[0].replace(",", "")) if (m := re.match(r"[-\d][\d,]*(?:\.\d+)?", o)) else None for o in opts]
        if all(n is not None for n in nums):
            opts = [o for _, o in sorted(zip(nums, opts), key=lambda p: p[0])]
        else:
            r.shuffle(opts)
        out.append({**x, "options": opts, "right": opts.index(right)})
    return out
