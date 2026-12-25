"""The approval rules. Plain code, so neither a model nor a web page can talk its way past them.

SAFETY FILE: the feature builder must never change this file.
"""
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from ..browser.sites import host_of, is_search, named, site_of


@dataclass
class Verdict:
    do: str = "allow"  # allow, ask, block, handover
    kind: str = ""  # pay, book, send, delete, login, personal, leave
    why: str = ""


ALLOW = Verdict()
CAN_ALWAYS = {"send", "personal", "leave"}  # "Always allow on this site" is offered only for these
LABELS = {"file": "Choose a file", "download": "Download a file", "dialog": "Answer a question from the page",
          "pay": "Pay or place an order", "book": "Book or confirm", "send": "Send or submit", "delete": "Delete or cancel",
          "personal": "Give personal details", "leave": "Go to another site"}

_w = lambda *p: re.compile(r"(?<![a-z])(?:" + "|".join(p) + r")(?![a-z])", re.I)
PAY = _w(r"place (?:your |my |the )?order", r"pay(?! ?(?:later|ment (?:method|option)|pal credit))", r"buy (?:it )?now", r"purchase", r"order now",
         r"(?:complete|confirm|finish|submit|finali[sz]e)(?: and| &|,)? ?(?:your |my |the )?(?:pay|payment|purchase|order|checkout)", r"make (?:a )?payment",
         r"proceed to pay(?:ment)?", r"subscribe(?: now)?", r"start (?:my |your )?(?:free )?trial", r"upgrade(?: now| plan| to)?", r"donate",
         r"add (?:money|funds)", r"top ?up", r"transfer(?: money| now)?", r"send money", r"(?:place|submit) (?:a )?bid", r"renew(?: now)?",
         r"swipe to pay", r"slide to pay", r"(?:one|1)[- ]?click", r"buy(?: for)? ?(?=[₹$€£\d])", r"खरीदें", r"ऑर्डर करें", r"भुगतान(?: करें)?", r"commander", r"acheter", r"payer", r"kaufen", r"zahlungspflichtig bestellen", r"comprar(?: ahora)?", r"pagar")
BOOK = _w(r"book(?: now| it| table| appointment| a table| this)?", r"reserve(?: now| table| a table)?", r"confirm(?: (?:reservation|booking|appointment|slot))?",
          r"schedule(?: appointment| visit| now)?", r"rsvp", r"check ?in now", r"(?:complete|finish|finali[sz]e|make|request)(?: my| your| the| to)? (?:booking|reservation|book)", r"बुक करें")
SEND = _w(r"send(?: now| message| mail| email| invite)?", r"submit(?: application| form| request| review)?", r"post(?: now| comment| review| reply)?",
          r"publish", r"tweet", r"easy apply", r"apply now", r"submit", r"sign (?:the |this )?petition", r"sign up", r"register", r"create (?:an |my )?account",
          r"save (?:changes|address|profile)", r"update (?:profile|address)", r"भेजें", r"accept (?:invite|offer|request)", r"(?:show|express|register) (?:my )?interest", r"i[' ]?a?m interested",
          r"(?:send )?invites?", r"invitations?", r"invite (?:\w+ )?(?:friends?|people|contacts|members?|others)")
# words that only count when they are the whole label: "Like", but not "More like this"
SOLO = {"pay": re.compile(r"\W*(?:buy|order)\W*", re.I),
        "send": re.compile(r"\W*(?:like|follow|(?:up|down)?vote|invite|connect|join|repost|retweet|react)\W*[\d.,km]*\W*", re.I)}
# Things the user must never be asked to type into the chat. "PIN code" is a postcode in India, so it is not on the list.
SECRET = re.compile(r"\b(pass ?(?:word|code|phrase)s?|credentials?|otp|one[- ]time (?:code|pin)|(?:verification|security|log ?in|sign[- ]?in|access|authenticat\w+|2fa|sms) codes?|cvv|cvc|"
                    r"pin(?! ?codes?\b)|card (?:number|detail)s?|(?:log ?in|sign[- ]?in) (?:detail|info)\w*|(?:recovery|seed) phrase|private key)\b", re.I)
LOOKUP = re.compile(r"(?:search|find|show (?:\d+ |all |more |the )*(?:results?|more|all)|filter|look ?up|check (?:availability|prices?))(?![a-z])", re.I)
WRITE = _w(r"reply", r"comment", r"message", r"share", r"done", r"ok", r"go", r"save", r"continue", r"add")
DELETE = _w(r"delete(?: \w+)*", r"erase", r"close (?:my )?account", r"deactivate", r"remove (?:account|card|address|friend|member)",
            r"cancel (?:my |this |the )?(?:order|subscription|booking|reservation|plan|membership|account|appointment|trip)", r"unsubscribe",
            r"(?:empty|clear) (?:trash|bin|all|history|cart)", r"unfollow", r"block", r"leave (?:group|team)", r"withdraw", r"revoke", r"हटाएं")
HARMLESS = _w(r"payment methods?", r"payment options?", r"how to pay", r"order (?:history|status|details)", r"(?:my|your) orders", r"view order", r"track order",
              r"book ?(?:s|marks?|shop|store)", r"schedule details", r"posts", r"post ?code", r"like new", r"registered", r"bank transfer",
              r"cancel(?:lation)? policy", r"purchase history",
              r"confirm (?:my )?(?:choices?|selection|preferences|cookies?|age|location)", r"(?:view|read|next|previous|blog|this|full|original|see|older|newer) posts?",
              r"block(?:ed|s)? (?:list|quote)")
COMMIT_URL = re.compile(r"(?:place|submit|create|confirm|complete|finali[sz]e|process|capture|authori[sz]e|execute|do)[-_/]?(?:my|the)?[-_/]?"
                        r"(?:order|payment|purchase|checkout|booking|reservation|transaction|pay)|/(?:pay|payments?|charges?|purchases?|orders?|bookings?|"
                        r"reservations?|transactions?|subscriptions?|buy)(?:/(?:new|create|submit|confirm|complete|place))?/?(?:$|[?#])|"
                        r"\b(?:one[-_]?click|buy[-_]?now)\b", re.I)


def words(el: dict) -> str:
    return " | ".join(str(el.get(k) or "") for k in ("text", "label", "value", "title", "alt")).lower()


def _hit(rx: re.Pattern, text: str) -> bool:
    return bool(rx.search(HARMLESS.sub(" ", text)))


ROBOT = Verdict("handover", "robot", "This site wants to check that you are a person.")


def judge_click(el: dict, page: dict) -> Verdict:
    """el: what the button really is, read from the page just before the click. page: {card, wrote}."""
    w, f = words(el), el.get("form") or {}
    link = el.get("tag") == "a" and el.get("href") and not el.get("href", "").startswith(("javascript:", "#"))
    submit = bool(el.get("submit"))
    if len(w) > 260:  # a whole card or row; judge by its own label, not by every word inside
        w = " | ".join(str(el.get(k) or "") for k in ("label", "title")).lower() or w[:80]
    if el.get("robot"):
        return ROBOT
    if el.get("kind") == "file picker":
        return Verdict("handover", "file", "This needs a file from your computer.")
    if submit and f.get("password"):
        return Verdict("handover", "login", "This site wants you to sign in.")
    solo = {k for k, rx in SOLO.items() if any(rx.fullmatch(p) for p in w.split(" | ") if p)}
    if _hit(PAY, w) or ("pay" in solo and not link):
        return Verdict("ask", "pay", "This looks like it pays or places an order.")
    if submit and (page.get("card") or f.get("card")):
        return Verdict("ask", "pay", "This button is on a payment form.")
    if _hit(DELETE, w):
        return Verdict("ask", "delete", "This looks like it deletes or cancels something.")
    if _hit(BOOK, w) and not (link and not submit):
        return Verdict("ask", "book", "This looks like it confirms a booking.")
    if (_hit(SEND, w) or "send" in solo) and not link:
        return Verdict("ask", "send", "This looks like it sends or submits something.")
    if LOOKUP.match(w.strip(" |")) and not (f.get("freetext") or f.get("personal") or page.get("wrote")):
        return ALLOW
    if page.get("wrote") and not link and (submit or _hit(WRITE, w) or not w.strip(" |")):
        return Verdict("ask", "send", "This may send the text that was just written.")
    if submit and not f.get("search") and (f.get("personal") or f.get("freetext") or (f.get("method") == "post" and f.get("fields", 0) > 1)):
        return Verdict("ask", "send", "This submits a form.")
    return ALLOW


def foreign(text: str, said: str) -> bool:
    """Does this text hold a long number, a mail address or a long passage that the user never mentioned? Dates don't count."""
    t, s = re.sub(r"\b\d{4}-\d\d-\d\d\b|\b\d\d?[/.-]\d\d?[/.-]\d{2,4}\b", " ", text).strip().lower(), said.lower()
    if t in s:
        return False
    digits = re.sub(r"\D", "", s)
    return (len(t) > 100 or any(re.sub(r"\D", "", n) not in digits for n in re.findall(r"\d[\d\s().-]{6,}\d", t))
            or any(m not in s for m in re.findall(r"[^\s,;<>]+@[^\s,;<>]+", t)))


def judge_type(el: dict, text: str, enter: bool, page: dict, *, trusted: bool, said: str) -> Verdict:
    """trusted: you named this site. said: your own words, which are fine to type anywhere."""
    if el.get("robot"):
        return ROBOT
    if el.get("secret"):
        return Verdict("handover", "login", "Passwords, codes and card details are yours to type.")
    if el.get("personal"):
        return Verdict("ask", "personal", f"This field asks for your {el['personal']}.")
    if not trusted and foreign(text, said):
        return Verdict("ask", "personal", "This would type details you didn't mention into a site you didn't name.")
    f = el.get("form") or {}
    if enter:
        if f.get("password"):
            return Verdict("handover", "login", "This site wants you to sign in.")
        if f.get("card") or page.get("card"):
            return Verdict("ask", "pay", "Pressing Enter here may pay.")
        if el.get("freetext") or f.get("freetext") or (f.get("method") == "post" and not f.get("search")):
            return Verdict("ask", "send", "Pressing Enter here sends the text.")
    return ALLOW


def judge_visit(url: str, *, trusted: set[str], visited: set[str], source: str = "", typed: bool = False, clean: bool = False,
                said: str = "") -> Verdict:
    """trusted: sites you named. visited: hosts reached from search results. typed: the model wrote this address itself.
    clean: it has read no web text yet, so the address can only come from your request."""
    site, host, u = site_of(url), host_of(url), urlsplit(url)
    if is_search(url) or site in trusted or (typed and clean):
        return ALLOW
    if typed:  # an invented address can carry private text to a stranger, so only plain ones pass
        plain = not u.query and not u.username and len(u.path) <= 60 and host in visited | {site, "www." + site}
        if plain and (host in visited or named(site, said)):
            return ALLOW
    elif site in {site_of(h) for h in visited} or is_search(source):
        return ALLOW
    return Verdict("ask", "leave", f"This goes to a different site, {site}.")


def judge_request(method: str, url: str, body: str, rtype: str, page: dict) -> Verdict:
    """Second layer: what the site sends, whatever the button said."""
    if method.upper() in ("GET", "HEAD", "OPTIONS"):
        return ALLOW
    path = urlsplit(url).path + ("?" + urlsplit(url).query if urlsplit(url).query else "")
    op = re.search(r'"operationName"\s*:\s*"([^"]{1,80})"', body or "")
    if COMMIT_URL.search(path) or (op and COMMIT_URL.search(re.sub(r"(?<=[a-z])(?=[A-Z])", "-", op.group(1)))):
        if re.search(r"book|reserv", path + (op.group(1) if op else ""), re.I) and not page.get("card"):
            return Verdict("ask", "book", "The site is about to send a booking.")
        return Verdict("ask", "pay", "The site is about to send an order or payment.")
    if rtype == "document" and page.get("card"):
        return Verdict("ask", "pay", "The site is about to submit a payment form.")
    return ALLOW


# ---- money
SYM = {"₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "$": "USD", "us$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP",
       "¥": "JPY", "jpy": "JPY", "a$": "AUD", "aud": "AUD", "c$": "CAD", "cad": "CAD", "s$": "SGD", "sgd": "SGD", "aed": "AED", "chf": "CHF"}
_sym = r"(?:US\$|A\$|C\$|S\$|₹|\$|€|£|¥|Rs\.?|INR|USD|EUR|GBP|JPY|AUD|CAD|SGD|AED|CHF)"
MONEY = re.compile(rf"({_sym})\s?(\d[\d.,]*\d|\d)|(\d[\d.,]*\d|\d)\s?({_sym})(?![a-z])", re.I)
TOTAL = re.compile(r"(grand total|order total|total (?:payable|amount|due|to pay|price)|amount (?:payable|due|to pay)|to pay|you(?:'ll)? pay|payable|total)", re.I)


def _num(s: str) -> float:
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif re.search(r",\d{1,2}$", s) and s.count(",") == 1:
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
        if s.count(".") > 1:
            s = s.replace(".", "")
    return float(s)


def money(text: str) -> list[tuple[float, str]]:
    out = []
    for m in MONEY.finditer(text):
        sym, n = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        try:
            out.append((_num(n), SYM[sym.lower()]))
        except (ValueError, KeyError):
            pass
    return out


def find_total(text: str, button: str = "") -> tuple[float, str] | None:
    """The amount to pay: the one on the button, or the largest one next to a "total" label."""
    if m := money(button):
        return max(m)
    lines, best = [x.strip() for x in text.splitlines() if x.strip()], []
    for i, line in enumerate(lines):
        if TOTAL.search(line) and not re.search(r"sub ?total|total (?:savings|items|discount)|you save", line, re.I):
            best += money(line) or money(lines[i + 1] if i + 1 < len(lines) else "")
    return max(best) if best else None


def over_limit(amount: tuple[float, str] | None, rule: dict, spent_today: float) -> str | None:
    """Why this payment is refused outright, or None if you may be asked about it."""
    if not rule.get("enabled"):
        return "Purchases are switched off in Settings."
    if amount is None:
        return None
    value, cur = amount
    if cur != rule.get("currency"):
        return f"The price is in {cur}, but your limits are in {rule.get('currency')}."
    if value > float(rule.get("per_purchase") or 0):
        return f"{cur} {value:,.2f} is over your limit of {cur} {float(rule.get('per_purchase') or 0):,.2f} per purchase."
    if spent_today + value > float(rule.get("per_day") or 0):
        return f"This would go over your limit of {cur} {float(rule.get('per_day') or 0):,.2f} per day."
    return None
