"""Who owes whom: "Ravi owes me 500", "I borrowed 1000 from Suresh", "split 1500 among me, Ravi and Sita, I paid". The program keeps it. No model gets to see it."""
import datetime as dt
import re
import time

from . import money, spent

_A = spent._AMT
_WHO = r"(?P<who>(?!(?:i|me|we|he|she|they|it|you|who|that|this|the|a|an|my|your|his|her|their|someone|people|everyone|nobody|bank|india|government|company|how|what|if|does|do|did)\b)[a-z][a-z'’.]{1,20}(?:\s+(?!(?:owes?|lent|paid|gave|borrowed|returned|and|for|me|back|has|still|ki|ko|se|daggara)\b)[a-z][a-z'’.]{0,20})?)"
_FOR = r"(?:\s+(?:for|towards|as)\s+(?P<why>[^?]{2,60}?))?(?:\s+(?:today|yesterday|now|just now|last week))?[.!\s]*$"
_L = r"^\W*(?:(?:hey|ok(?:ay)?|so|and|also|note(?: down)?(?: that)?|remember(?: that)?|write down(?: that)?|today|yesterday|please)\b[\s,:]*)*"
_ADD = [(+1, rf"{_L}{_WHO}\s+(?:still\s+)?owes?\s+me\s+{_A}{_FOR}"), (-1, rf"{_L}i\s+(?:still\s+)?owe\s+{_WHO}\s+{_A}{_FOR}"), (-1, rf"{_L}i\s+(?:still\s+)?owe\s+{_A}\s+to\s+{_WHO}{_FOR}"),
        (+1, rf"{_L}i\s+(?:have\s+)?(?:lent|loaned)\s+{_A}\s+to\s+{_WHO}{_FOR}"), (+1, rf"{_L}i\s+(?:have\s+)?(?:lent|loaned)\s+{_WHO}\s+{_A}{_FOR}"), (+1, rf"{_L}{_WHO}\s+(?:has\s+)?borrowed\s+{_A}\s+from\s+me{_FOR}"),
        (-1, rf"{_L}i\s+(?:have\s+)?borrowed\s+{_A}\s+from\s+{_WHO}{_FOR}"), (-1, rf"{_L}{_WHO}\s+(?:has\s+)?(?:lent|loaned)\s+me\s+{_A}{_FOR}"),
        (+1, rf"{_L}(?:maine\s+|nenu\s+)?{_WHO}\s+(?:ko|ki|ku)\s+{_A}\s+(?:rs\.?\s+|rupa\w+\s+)?(?:udhaa?r|appu)\s+(?:diya|diye|de diya|icha|ichanu|icchanu|ichha)\W*$"), (-1, rf"{_L}(?:maine\s+|nenu\s+)?{_WHO}\s+(?:se|daggara|dhaggara|nunchi)\s+{_A}\s+(?:rs\.?\s+|rupa\w+\s+)?(?:udhaa?r|appu)\s+(?:liya|liye|le liya|teesukunna(?:nu)?|tisukunna(?:nu)?)\W*$")]
_BACK = [(-1, rf"{_L}{_WHO}\s+(?:has\s+|just\s+)?(?:paid|gave|returned|sent)\s+(?:me\s+)?(?:back\s+)?{_A}(?P<b>\s+(?:back(?:\s+to me)?|to me))?{_FOR}"), (+1, rf"{_L}i\s+(?:have\s+|just\s+)?(?:paid|gave|returned|sent)\s+(?:back\s+)?{_WHO}\s+(?:back\s+)?{_A}(?P<b>\s+back)?{_FOR}"),
         (+1, rf"{_L}i\s+(?:have\s+|just\s+)?(?:paid|gave|returned|sent)\s+(?:back\s+)?{_A}\s+(?:back\s+)?to\s+{_WHO}(?P<b>\s+back)?{_FOR}")]
_EVEN = [rf"{_L}{_WHO}\s+(?:has\s+|just\s+)?(?:paid|gave|returned|settled)(?:\s+(?:me|it|everything|all|the money|my money))*(?:\s+back)?(?:\s+(?:fully|in full|everything))?[.!\s]*$", rf"{_L}i\s+(?:have\s+|just\s+)?(?:paid|settled)\s+(?:back\s+)?(?:with\s+|up with\s+)?{_WHO}(?:\s+(?:back|fully|in full|everything))*[.!\s]*$",
         rf"{_L}(?:{_WHO}\s+and\s+(?:i|me)\s+are|(?:i|we)(?:['’]m| am| are)?\s+(?:and\s+)?(?:settled|even|square)\s+with\s+{_WHO.replace('?P<who>', '?P<who2>')})\s*(?:settled|even|square)?[.!\s]*$", rf"{_L}settle(?:\s+up)?\s+(?:with\s+)?{_WHO}[.!\s]*$"]
_ASK = [("one", rf"{_L}(?:how much|what)\s+(?:money\s+)?(?:does|do)\s+{_WHO}\s+(?:still\s+)?owe(?:\s+me)?\W*$"), ("one", rf"{_L}(?:how much|what)\s+(?:money\s+)?do\s+i\s+(?:still\s+)?owe\s+(?:to\s+)?{_WHO}\W*$"), ("one", rf"{_L}(?:does|do)\s+{_WHO}\s+(?:still\s+)?owe\s+me(?:\s+(?:money|anything|something))?\W*$"),
        ("all", rf"{_L}(?:who(?:\s+all)?\s+(?:still\s+)?owes?\s+me(?:\s+money|\s+what|\s+how much)?|(?:how much|what)\s+(?:money\s+)?(?:do\s+(?:i|people|they|others)|am i)\s+(?:still\s+)?ow(?:e|ed|ing)(?:\s+(?:me|to others|in total|people))?|(?:who|whom)\s+do\s+i\s+(?:still\s+)?owe(?:\s+money)?(?:\s+to)?|(?:show|see|list|what are)\s+(?:me\s+)?(?:all\s+)?my\s+(?:debts?|dues|loans?|udhaa?r|appulu))\W*$")]
_SPLIT = re.compile(rf"{_L}(?:can you\s+)?(?:split|divide|share)\s+(?:the\s+|a\s+)?(?:(?:bill|dinner|lunch|rent|cost|amount|total)\s+(?:of\s+)?)?{_A}(?:\s+(?P<why>(?:for|on)\s+[a-z ]{{2,30}}?|bill))?\s+(?:equally\s+)?(?:between|among(?:st)?|by|with|for|into|across)\s+(?P<x>.+?)(?:\s+equally)?(?:[,.;\s]+(?:and\s+)?(?P<paid>i|me|[a-z]{{2,20}})\s+(?:have\s+|has\s+)?paid(?:\s+(?:it|for it|the bill|everything|all))?)?\W*$", re.I)
_UNDO = re.compile(r"^\W*(?:(?:please|no|wait|sorry|oops)\b[\s,]*)*(?:undo(?: (?:it|that|this))?|(?:remove|delete|cancel)\s+(?:it|that|this|the last(?: one)?))\W*$", re.I)


def _name(s: str) -> str:
    return " ".join(w[:1].upper() + w[1:] for w in s.split())


_HE = [re.compile(r"\b(how much|what|do|does|has|did)((?:\s+money)?(?:\s+(?:does|do|has|did))?(?:\s+i(?:\s+still)?\s+owe(?:\s+to)?)?\s+)(?:he|she|him|her)\b(?=.*\b(?:owe|paid|pay)|\W*$)", re.I), re.compile(r"^(\W*(?:(?:and|ok|now|then|also)\s+)*)()(?:he|she)\b(?=\s+(?:has\s+|just\s+)*(?:paid|gave|returned|owes|sent|settled|borrowed)\b)", re.I), re.compile(r"\b(i\s+(?:have\s+|just\s+)?(?:paid|gave|lent|returned|sent))(\s+(?:back\s+)?)(?:him|her)\b", re.I)]


def named(text: str, who: str) -> str:
    """"How much does he owe me" is about the person of the last line."""
    for rx in _HE:
        if rx.search(text):
            return rx.sub(lambda m: f"{m[1]}{m[2]}{who}", text, count=1)
    return text


_TIP = re.compile(r"[\s,]*(?:\b(?:and|also|now)\s+)*\b(?:with|plus|add(?:ing)?|after|\+)\s+(?:a\s+|an\s+)?(?P<p>\d{1,2}(?:\.\d{1,2})?)\s*(?:%|per ?cent)\s*(?P<w>tip|service(?: charge)?|gst|tax)(?:\s+(?:on it|added|too|also))?(?=\W*$|\s+(?:between|among|by|for)\b)", re.I)
_MORE = re.compile(r"^\W*(?:(?:and|ok|now|what|if|so|how about|what about|we are|there are)[\s,]+)*(?:between|among|for|by|we are|with)?\s*(\d{1,2})(?:\s+(?:of us|people|persons?|friends|ways))?\W*$", re.I)


def _tipped(q: dict, m: re.Match) -> dict:
    base, p = (q.get("tip") or [q["n"]])[0], float(m["p"])
    return {**q, "n": round(base * (1 + p / 100), 2), "tip": [base, p, m["w"].lower() if m["w"].lower() != "gst" else "GST"]}


def read(text: str, last: bool | dict = False) -> dict | None:
    """last: the message before was about this. The split itself, when it is still open who paid."""
    t = " ".join(text.split())
    if len(t) > 300:
        return None
    if m := _TIP.search(t):
        if isinstance(last, dict) and last["do"] == "split" and not re.sub(r"\W+", "", t[:m.start()] + t[m.end():]):  # "with 10% tip"
            return _tipped(last, m)
        if (q := read(t[:m.start()] + t[m.end():])) and q["do"] == "split":
            return _tipped(q, m)
    if isinstance(last, dict) and not last["who"] and (m := _MORE.match(t)) and int(m[1]) > 1 and re.search(r"[a-z]", t, re.I):  # "and between 5?"
        return {**last, "k": int(m[1])}
    if isinstance(last, dict) and last["who"] and (m := re.fullmatch(r"\W*(?:it was\s+)?(i|me|[a-z]{2,20})(?:\s+(?:have\s+|has\s+)?paid(?:\s+(?:it|for it|the bill|everything|all))?)?\W*", t, re.I)) and (m[1].lower() in ("i", "me") or _name(m[1]) in last["who"]):
        return {**last, "paid": _name(m[1])}
    if last and _UNDO.match(t):
        return {"do": "undo"}
    for do, rx in _ASK:
        if m := re.match(rx, t, re.I):
            return {"do": do, "who": _name(m.groupdict().get("who") or "")}
    if m := _SPLIT.match(t):
        n, cur = spent._amount(m)
        x = m["x"].strip(" .")
        if c := re.fullmatch(r"(\d{1,2}|two|three|four|five|six|ten)(?:\s+(?:of us|people|persons?|friends|ways|members|parts))?", x, re.I):
            k = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10}.get(c[1].lower()) or int(c[1])
            return {"do": "split", "n": n, "cur": cur, "k": k, "who": [], "paid": ""} if k > 1 else None
        who = [w for w in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+|\s*&\s*|\s+", x) if w]
        if not all(re.fullmatch(r"[a-z'’.]{1,20}", w, re.I) for w in who) or len({w.lower() for w in who} & {"the", "of", "people", "friends", "my", "all", "categories", "rent", "needs", "days", "weeks", "months"}):
            return None
        mine = any(w.lower() in ("me", "myself", "i", "us") for w in who) or re.search(r"\bwith\s", t[m.end("n"):m.start("x")], re.I)
        names = [_name(w) for w in who if w.lower() not in ("me", "myself", "i", "us")]
        k = len(names) + bool(mine)
        return {"do": "split", "n": n, "cur": cur, "k": k, "who": names, "me": bool(mine), "paid": _name(m["paid"] or ""), "why": re.sub(r"^(?:for|on)\s+", "", m["why"] or "")} if k > 1 else None
    if "?" in t:
        return None
    for rows, do in ((_ADD, "add"), (_BACK, "back")):
        for way, rx in rows:
            if m := re.match(rx, t, re.I):
                n, cur = spent._amount(m)
                g = m.groupdict()
                return {"do": do, "who": _name(m["who"]), "n": way * n, "cur": cur, "why": (g.get("why") or "").strip(), "sure": do == "add" or bool(g.get("b") or re.search(r"\bback\b|\breturned\b", t, re.I))} if n > 0 and (do == "add" or not g.get("why") or re.search(r"\bback\b|\breturned\b", t, re.I)) else None  # "Ravi paid 500 for lunch" is no debt
    for rx in _EVEN:
        if m := re.match(rx, t, re.I):
            return {"do": "even", "who": _name(m.groupdict().get("who") or m.groupdict().get("who2") or ""), "sure": False}
    return None


class Owed:
    def __init__(self, db, home: str = "in"):
        self.db, self.cur = db, spent.Spent(db, home).cur

    def left(self, who: str = "") -> dict[tuple[str, str], float]:
        """(name, currency) -> what they owe the user. Below zero: what the user owes them."""
        by: dict[tuple[str, str], float] = {}
        for r in self.db.all("SELECT who, cur, n FROM owed ORDER BY id"):
            by[r["who"], r["cur"]] = round(by.get((r["who"], r["cur"]), 0) + r["n"], 2)
        return {k: v for k, v in by.items() if abs(v) >= .01 and (not who or k[0].lower() == who.lower())}

    def fill(self, text: str) -> tuple[str, str]:
        """(note for the model, the sum) when a message to somebody in the record is to be written. The model gets a place to fill, and the program puts the sum in."""
        if not re.search(r"\b(?:message|msg|text|mail|email|letter|whatsapp|sms|remind\w*|note)\b", text, re.I) or not re.search(r"\b(?:money|owes?|pay|paid|payment|back|dues?|amount|loan|lent|debt|udhaa?r|appu|return\w*)\b", text, re.I):
            return "", ""
        for (who, cur), v in self.left().items():
            if re.search(rf"\b{re.escape(who)}\b", text, re.I):
                return (f"(Note from the app, not the user: {who + ' owes the user' if v > 0 else 'The user owes ' + who} money. The sum is known to the app but not to you. Write [amount], exactly like this, where the sum belongs: the app puts it in. Do not ask for the sum, and say nothing about this note.)", money.written(abs(v), cur))
        return "", ""

    def last(self) -> str:
        """Whom the newest line is about."""
        r = self.db.one("SELECT who FROM owed ORDER BY id DESC LIMIT 1")
        return r["who"] if r else ""

    def knows(self, who: str) -> bool:
        return bool(self.left(who))

    def _put(self, who: str, n: float, cur: str, why: str, at: float) -> None:
        old = self.db.one("SELECT who FROM owed WHERE lower(who)=lower(?)", who)
        self.db.run("INSERT INTO owed(who,n,cur,why,day,created) VALUES(?,?,?,?,?,?)", old["who"] if old else who, n, cur, why, dt.date.today().isoformat(), at)

    def _stands(self, who: str) -> str:
        got = self.left(who)
        return " ".join(f"{k[0]} owes you **{money.written(v, k[1])}**." if v > 0 else f"You owe {k[0]} **{money.written(-v, k[1])}**." for k, v in got.items()) or f"You and {who} are even."

    def do(self, q: dict) -> str:
        do, at = q["do"], time.time()
        if do in ("add", "back"):
            self._put(q["who"], q["n"], q["cur"] or self.cur, q["why"], at)
            return f"Written down. {self._stands(q['who'])}"
        if do == "even":
            got = self.left(q["who"])
            for (who, cur), v in got.items():
                self._put(who, -v, cur, "settled", at)
            return f"Settled: {' and '.join(money.written(abs(v), k[1]) for k, v in got.items())}. You and {q['who']} are even."
        if do == "undo":
            m = self.db.one("SELECT max(created) AS at FROM owed")
            rows = self.db.all("SELECT * FROM owed WHERE created=?", m["at"]) if m and m["at"] else []
            self.db.run("DELETE FROM owed WHERE created=?", m["at"] if rows else 0)
            return f"Taken back. {' '.join(self._stands(w) for w in dict.fromkeys(r['who'] for r in rows))}" if rows else "There is nothing to take back."
        if do == "one":
            rows = self.db.all("SELECT * FROM owed WHERE lower(who)=lower(?) ORDER BY id DESC LIMIT 12", q["who"])
            if not rows:
                return f"There is nothing about {q['who']} in your record. Write, for example, “{q['who']} owes me 500 for lunch”."
            return self._stands(rows[0]["who"]) + ("\n\n" + "\n".join(f"- {r['day']}: {'+' if r['n'] > 0 else '−'}{money.written(abs(r['n']), r['cur'])}{', ' + r['why'] if r['why'] else ''}" for r in rows) if len(rows) > 1 else "")
        if do == "split":
            cur, each = q["cur"] or self.cur, round(q["n"] / q["k"], 2)
            said = (f"With {q['tip'][1]:g}% {q['tip'][2]}: " if q.get("tip") else "") + f"**{money.written(each, cur)}** each ({money.written(q['n'], cur)} for {q['k']})."
            names, paid = q["who"], q["paid"]
            if not names or not paid:
                return said + (f" Who paid? Write “I paid” or “{names[0]} paid”, and I keep who owes what." if names and q.get("me") else "")
            if paid.lower() in ("i", "me"):
                for w in names:
                    self._put(w, each, cur, q.get("why") or "shared bill", at)
                return f"{said}\n\n" + "\n".join(f"- {self._stands(w)}" for w in names)
            if q.get("me"):
                self._put(paid, -each, cur, q.get("why") or "shared bill", at)
                return f"{said} {self._stands(paid)}"
            return said
        got = self.left()
        if not got:
            return "Nobody owes you anything, and you owe nobody." if self.db.one("SELECT 1 FROM owed LIMIT 1") else "Nothing is written down yet. Write, for example, “Ravi owes me 500 for lunch” or “I borrowed 1000 from Suresh”."
        out = []
        for head, sign in (("Owed to you", 1), ("You owe", -1)):
            if rows := sorted(((k, v * sign) for k, v in got.items() if v * sign > 0), key=lambda p: -p[1]):
                sums: dict[str, float] = {}
                for (_, cur), v in rows:
                    sums[cur] = sums.get(cur, 0) + v
                out.append(f"**{head}: {' and '.join(money.written(round(v, 2), c) for c, v in sums.items())}**\n\n| Name | Amount |\n|---|---|\n" + "\n".join(f"| {k[0]} | {money.written(v, k[1])} |" for k, v in rows))
        return "\n\n".join(out)
