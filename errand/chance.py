"""Coins, dice, random numbers, picks, teams and passwords. A model only pretends to throw a coin (it says "heads" most of the time), and a password that a model wrote is known to the company that runs it. These come from the computer's own source of chance."""
import re
import secrets
import string

_R = secrets.SystemRandom()
_LEAD = r"^\W*(?:(?:please|pls|plz|hey|ok(?:ay)?|and|now|can you|could you|will you|i (?:want|need)(?: you to)?|let['’]?s)\b[\s,]*)*"
_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "some": 5}
_N = r"(?P<n>\d{1,3}|a|an|one|two|three|four|five|six|ten|some)"
_COIN = re.compile(rf"{_LEAD}(?:(?:flip|toss|throw)\s+(?:me\s+)?(?:(?:{_N}|the)\s+)?coins?|coin\s*(?:flip|toss)|heads or tails)(?:\s+for me)?\W*$", re.I)
_DICE = re.compile(rf"{_LEAD}(?:roll|throw)\s+(?:me\s+)?(?:(?:{_N}|the)\s+)?(?:(?P<sides>\d{{1,3}})[- ]sided\s+)?(?:dic?es?|d(?P<d>\d{{1,3}}))(?:\s+for me)?\W*$", re.I)
_NUMBER = re.compile(rf"{_LEAD}(?:(?:pick|give|generate|choose|tell|say|get|show)\s+(?:me\s+)?)?(?:{_N}\s+)?(?:(?P<r>random|lucky)\s+)?numbers?\s*(?:(?:between|from|in)?\s*(?P<a>-?\d{{1,9}})\s*(?:and|to|-|–)\s*(?P<b>-?\d{{1,9}}))?(?P<r2>\s+(?:at random|randomly))?\W*$", re.I)
_PICK = re.compile(rf"{_LEAD}(?:randomly\s+)?(?:pick|choose|select|draw)\s+(?:me\s+)?(?:{_N}\s+)?(?P<w>.{{0,40}}?)\s*(?:from|between|among|out of|of|:)\s*:?\s*(?P<x>.+?)(?P<r>\s+(?:at random|randomly))?\W*$", re.I | re.S)
_SHUFFLE = re.compile(rf"{_LEAD}(?:shuffle|mix up|randomi[sz]e|put in (?:a )?random order)\s*(?:the order of\s+|these(?: names)?\s*:?\s*|this list\s*:?\s*)?:?\s*(?P<x>.+?)\W*$", re.I | re.S)
_TEAMS = re.compile(rf"{_LEAD}(?:make|create|divide|split|form|put)\s+(?:me\s+)?(?:(?P<n>\d|two|three|four|five|six)\s+)(?:random\s+|equal\s+)?(?:teams?|groups?)\s*(?:from|of|with|out of|:)\s*:?\s*(?P<x>.+?)\W*$|{_LEAD}(?:divide|split|put)\s+(?P<x2>.+?)\s+(?:in|into)\s+(?P<n2>\d|two|three|four|five|six)\s+(?:random\s+|equal\s+)?(?:teams?|groups?)\W*$", re.I | re.S)
_PASS = re.compile(rf"{_LEAD}(?:(?:generate|make|create|give|suggest|need|get|write)\s+(?:me\s+)?)?(?:an?\s+|some\s+)?(?:(?:new|strong|random|secure|good|safe|long|short|very)\s+)*(?:(?P<n>\d{{1,2}})[- ](?:characters?|letters?|digits?|char)\s+(?:long\s+)?)?(?:(?:new|strong|random|secure|good|safe)\s+)*(?P<k>password|passcode|pin|pin code|passphrase)(?:\s+(?:generator|for (?!the|this)[\w .-]{{1,30}}|for me|(?:of|with)\s+(?P<n2>\d{{1,2}})\s*(?:characters?|letters?|digits?|words?|chars?)?|that is (?:strong|easy to remember)|(?P<easy>(?:that(?: is|['’]s) |which is )?(?:easy|simple) to remember)))*\W*$", re.I)
_EASY = ("amber anchor apple arrow autumn bamboo basket beach bell bridge brick butter button camel candle canyon carpet castle cedar cherry circle cloud clover cobra coconut comet copper coral cotton crayon cricket crystal dagger daisy desert dolphin dragon drum eagle ember engine falcon feather "
         "fern flute forest fossil fox galaxy garden garlic ginger glacier globe granite guitar hammer harbor hazel helmet honey horizon island ivory jacket jasmine jungle kettle kite ladder lagoon lantern lemon lily lion lotus magnet mango maple marble meadow meteor mirror monsoon moon mountain "
         "needle nest nickel oasis ocean olive onion orbit orchid otter owl paddle panda papaya parrot pebble pepper piano pillow planet plum pocket pond prism pumpkin quartz rabbit rain raven ribbon river robin rocket saddle saffron sailor salt sandal satin shadow shell silver spark spice spiral "
         "spruce stone storm sugar summit sunset swan tiger timber tulip tunnel turtle valley vanilla velvet violet violin walnut walrus willow window winter wolf yellow zebra").split()


def _count(w: str | None, most: int) -> int:
    return max(1, min(most, _WORDS.get((w or "1").lower()) or int(w or 1)))


def _names(x: str) -> list[str]:
    got = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", p).strip(" .!?\"'") for p in re.split(r"\s*[,;\n]\s*(?:and\s+|or\s+)?|\s+(?:and|or|vs\.?)\s+", x.strip())]
    return [g for g in got if g][:100]


def read(text: str, last: dict | None = None) -> dict | None:
    """{do, ...}, or None. last: the throw before, for "again"."""
    t = text.strip()
    if len(t) > 1500:
        return None
    if last and re.match(r"^\W*(?:(?:and|ok|please|now|do it)\b[\s,]*)*(?:again|once more|one more(?: time)?|another(?: one)?|re-?roll|flip again|roll again|next)\W*$", t, re.I):
        return last
    if last and last["do"] in ("password", "words", "pin") and re.match(r"^\W*(?:(?:and|but|so|ok)\b[\s,]*)*(?:is|are)\s+(?:it|that|this|they|these)\s+(?:a\s+)?(?:really\s+)?(?:safe|strong|secure|good|ok(?:ay)?)(?:\s+(?:enough|one|password))*\W*$", t, re.I):
        return {"do": "safe", "of": last["do"], "n": last.get("n", 0)}
    if m := _COIN.match(t):
        return {"do": "coin", "n": _count(m["n"], 100)}
    if m := _DICE.match(t):
        return {"do": "dice", "n": _count(m["n"], 20), "sides": max(2, int(m["sides"] or m["d"] or 6))}
    if (m := _NUMBER.match(t)) and (m["r"] or m["r2"] or m["a"] and re.search(r"\b(?:pick|choose)\b", t, re.I)):
        a, b = sorted((int(m["a"]), int(m["b"]))) if m["a"] else (1, 100)
        return {"do": "number", "n": _count(m["n"], 50), "a": a, "b": b}
    if m := _TEAMS.match(t):
        xs, n = _names(m["x"] or m["x2"]), _count(m["n"] or m["n2"], 9)
        return {"do": "teams", "n": n, "x": xs} if n > 1 and len(xs) >= n * 2 - 1 and max(map(len, xs)) < 40 else None
    if (m := _SHUFFLE.match(t)) and 2 < len(xs := _names(m["x"])) and max(map(len, xs)) < 60:
        return {"do": "shuffle", "x": xs}
    if (m := _PICK.match(t)) and (re.search(r"\brandom(?:ly)?\b", t, re.I) or re.search(r"\b(?:names?|winners?|lucky)\b", m["w"], re.I)) and 1 < len(xs := _names(m["x"])) and max(map(len, xs)) < 60:
        return {"do": "pick", "n": min(_count(m["n"], 50), len(xs)), "x": xs}
    if m := _PASS.match(t):
        k = m["k"].lower()
        if k == "password" and re.fullmatch(r"\W*password\W*", t, re.I):
            return None
        n = int(m["n"] or m["n2"] or 0)
        return {"do": "pin", "n": max(4, min(12, n or 4))} if k.startswith("pin") or k == "passcode" else {"do": "words"} if k == "passphrase" or m["easy"] or "easy to remember" in t.lower() else {"do": "password", "n": max(8, min(64, n or 16))}
    return None


def password(n: int) -> str:
    """Letters, digits and signs, without those that look alike. Each kind is in it."""
    kinds = ["abcdefghijkmnpqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789", "!@#$%&*+-=?"]
    while True:
        p = "".join(secrets.choice("".join(kinds)) for _ in range(n))
        if all(any(c in k for c in p) for k in kinds) and p[0] in string.ascii_letters:
            return p


def answer(q: dict) -> str:
    do = q["do"]
    if do == "safe":
        return "A PIN is only as safe as the lock on tries: a phone or a bank card stops after a few wrong ones. For a website, use a password instead." if q["of"] == "pin" else f"Yes. {'Six words and a number' if q['of'] == 'words' else str(q['n']) + ' characters'} chosen by chance can't be guessed by trying{' in any useful time' if q['of'] == 'words' or q['n'] < 12 else ''}. Use it for one website only, keep it in a password manager or in Errand under Settings, Accounts and logins, and switch on two-step sign-in there."
    if do == "coin":
        got = [secrets.choice(("Heads", "Tails")) for _ in range(q["n"])]
        return f"**{got[0]}**" if len(got) == 1 else f"{', '.join(got)}.\n\n**{got.count('Heads')} heads, {got.count('Tails')} tails**" if len(got) <= 20 else f"**{got.count('Heads')} heads, {got.count('Tails')} tails**"
    if do == "dice":
        got = [secrets.randbelow(q["sides"]) + 1 for _ in range(q["n"])]
        return f"**{got[0]}**" if len(got) == 1 else f"{' + '.join(map(str, got))} = **{sum(got)}**"
    if do == "number":
        a, b, n = q["a"], q["b"], q["n"]
        got = _R.sample(range(a, b + 1), n) if n <= b - a + 1 else [_R.randint(a, b) for _ in range(n)]
        return f"**{', '.join(map(str, got))}**" + (f" (from {a} to {b})" if (a, b) == (1, 100) else "")
    if do == "pick":
        return f"**{', '.join(_R.sample(q['x'], q['n']))}**"
    if do == "shuffle":
        return "\n".join(f"{i}. {x}" for i, x in enumerate(_R.sample(q["x"], len(q["x"])), 1))
    if do == "teams":
        xs = _R.sample(q["x"], len(q["x"]))
        return "\n".join(f"- **Team {i + 1}**: {', '.join(xs[i::q['n']])}" for i in range(q["n"]))
    p = "".join(str(secrets.randbelow(10)) for _ in range(q["n"])) if do == "pin" else "-".join(secrets.choice(_EASY) for _ in range(6)) + f"-{secrets.randbelow(90) + 10}" if do == "words" else password(q["n"])
    return f"`{p}`\n\nMade by chance on this computer. No AI model saw it. It stays in this chat until you delete the chat."
