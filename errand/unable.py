"""What Errand can't do itself, said at once and by the program: calls, mail and messages to others. Models had offered to "find the number"."""
import re

_SOFT = r"^\W*(?:(?:please|pls|plz|hey|ok(?:ay)?|and|now|errand|can you|could you|will you|i want you to|just)\b[\s,]*)*"
_KIN = r"(?:mom|mum|mummy|mother|amma|dad|daddy|father|nanna|papa|brother|sister|wife|husband|son|daughter|uncle|aunt(?:y|ie)?|grand(?:ma|pa|mother|father)|boss|friend|teacher|doctor|dentist|landlord|manager|plumber|electrician|driver|bank|office|school|parents)"
_HELP = re.compile(rf"{_SOFT}(?:call|phone|ring|dial|get)\s+(?:me\s+)?(?:an?\s+|the\s+|for\s+(?:an?\s+|the\s+)?)?(?P<x>ambulance|police|fire (?:brigade|department|service|engine|truck)|emergency(?: services?| number)?|911|999|112|108|000)(?:\s+(?:now|quick(?:ly)?|fast|please|asap|for me|to my (?:home|house|place)))*\W*$", re.I)
_CALL = re.compile(rf"{_SOFT}(?:(?:make|place)\s+a\s+(?:phone |video )?call\s+to|(?:video )?call(?: up)?|phone|ring(?: up)?|dial|facetime)\s+(?P<x>(?:my\s+)?{_KIN}(?:\s+[A-Za-z]+)?|\+?\d[\d\s-]{{6,16}}|(?-i:[A-Z][a-z]+)(?:\s+(?-i:[A-Z][a-z]+))?)(?:\s+(?:now|right now|please|for me|on (?:whatsapp|phone|the phone|my phone)))*\W*$", re.I)
_ME = re.compile(rf"{_SOFT}(?P<how>e-?mail|mail|whatsapp|text|sms)\s+(?:it\s+|this\s+|that\s+)?(?:to\s+)?me\b\s*(?:with\s+|about\s+)?(?P<x>.*)$|{_SOFT}send\s+(?:me\s+)?(?P<x2>.+?)\s+(?:to my|on my|by|via|over|on|through)\s+(?P<how2>e-?mail|mail|inbox|whatsapp|sms|text)(?:\s+(?:id|address|number))?\W*$", re.I)
_NUMBER = {"us": "911", "ca": "911", "mx": "911", "gb": "999", "ie": "112 or 999", "au": "000", "nz": "111", "jp": "119", "cn": "120", "sg": "995", "ae": "998", "pk": "1122", "bd": "999", "lk": "1990", "za": "10177", "br": "192"}
_POLICE = {"jp": "110", "cn": "110", "sg": "999", "ae": "999", "pk": "15", "lk": "119", "za": "10111", "br": "190"}
_FIRE = {"cn": "119", "ae": "997", "lk": "110", "br": "193", "pk": "1122"}


def call(text: str, country: str) -> tuple[str, list[str]] | None:
    """(what to say, buttons), for "call my mom" and "call an ambulance"."""
    t = " ".join(text.split())
    if m := _HELP.match(t):
        who = m["x"].lower()
        n = _POLICE.get(country) if "police" in who else _FIRE.get(country) if "fire" in who else None
        n = n or _NUMBER.get(country, "112")
        return f"**I can't make calls. Ring {n} now from any phone.**" + (" For an ambulance, 108 works in most states too." if country == "in" and "police" not in who and "fire" not in who else ""), []
    if m := _CALL.match(t):
        who = re.sub(r"\s+(?:now|please)$", "", m["x"], flags=re.I)
        return f"I can't make calls, so please ring {re.sub(r'^my ', 'your ', who, flags=re.I)} from your phone. I can remind you, at a time you choose, or write down what you want to say.", [f"Remind me in 1 hour to call {who}"]
    return None


def mail_me(text: str) -> tuple[str, str] | None:
    """(what is wanted, what to say first), for "email me the summary of today's news": the thing itself can be done, only the sending can't."""
    m = _ME.match(" ".join(text.split()))
    if not m:
        return None
    how, x = (m["how"] or m["how2"]).lower(), (m["x"] or m["x2"] or "").strip(" .!")
    if len(x.split()) < 2 or re.match(r"(?:when|if|as soon as|once|every|at \d|tomorrow|later|back|on)\b", x, re.I) or re.match(r"(?:an?|the|this|that|my)\s+(?:e-?mail|mail|message|file|photo|document)\b", x, re.I):
        return None
    way = "email" if "mail" in how or how == "inbox" else "text messages" if how in ("sms", "text") else "WhatsApp messages"
    return x, f"I can't send {way}, so here it is in the chat instead."


_SCREEN = re.compile(rf"{_SOFT}(?:take|capture|grab|make)\s+(?:me\s+)?(?:an?\s+|the\s+)?(?:screen ?shot|screen capture|picture of (?:my|the) screen)(?:\s+(?:of (?:my |the |this )?(?:screen|laptop|computer|desktop)|now|please|for me))*\W*$|{_SOFT}(?:what(?:['’]?s| is| do you see)|see|look at|read)\s+(?:is\s+)?(?:on\s+)?(?:my|the)\s+screen(?:\s+(?:now|right now))?\W*$", re.I)


def screen(text: str, system: str) -> str:
    """"Take a screenshot": Errand never looks at the screen. How the user can do it here, not on three other systems."""
    if not _SCREEN.match(" ".join(text.split())):
        return ""
    keys = {"darwin": "Command, Shift and 4", "win32": "Windows, Shift and S"}.get(system, "the Print Screen key (PrtSc)")
    return f"I can't see or photograph your screen. Press {keys} for a picture of it, then paste or drop it here and ask me about it."
