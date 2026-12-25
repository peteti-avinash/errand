"""Hindi and Telugu written in English letters: "mujhe 15000 ke andar accha phone batao", "youtube kholo", "arijit singh ke gaane chalao". Everyday orders only; the weather has its own words."""
import re

_SHOW = r"batao|bataiye|bataye|btao|bata do|dikhao|dikhaiye|dikha do|chahiye|chaiye|suggest karo|suggest kar do|dedo|do|cheppu|cheppandi|cheppava|chupinchu|chupinchandi|chupandi|kavali|suggest cheyyi|suggest cheyandi"
_GOOD = r"sabse|accha|achha|acha|achhe|acche|ache|acchi|achhi|achi|badhiya|badiya|best|manchi|top|sasta|saste|sasti"
_SMALL = r"mujhe|muje|mujko|mereko|mere ko|mere liye|humein|naku|naaku|nenu|maku|koi|ek|oka|ka|ki|ke|ko|wala|wali|vaala|wale|bhai|bhaiya|yaar|anna|please|plz|pls|zara|jara|hai|kaunsa|kaun sa|sa|si|rupees|rupaye|rupay|rs|range|budget|mein|me|lo|unna"
_LIMIT = re.compile(r"(?:rs\.?\s*|₹\s*)?(?P<n>\d[\d,]*)\s*(?P<k>k|hazaa?r|thousand|lakh)?\s*(?:rs|rupees|rupaye|rupay)?\s*(?:(?:ke|k)\s+)?(?:andar|anadar|ander|neeche|niche|under|se\s+kam|tak|lopu|lopala|kinda|budget\s+(?:mein|me|lo))\b", re.I)
_AT = r"(?:(?P<site>[a-z][\w.]*)\s+(?:pe|par|mein|me|lo)\s+)?"
_OPEN = re.compile(r"^\W*(?P<x>[\w. ]+?)\s+(?:ko\s+)?(?:kholo|kholna|khol\s+(?:do|dijiye|de)|open\s+(?:karo|kar\s+do|kar|karna|cheyyi|cheyi|chey|cheyandi|cheyyandi)|teruvu)\W*$", re.I)
_SEARCH = re.compile(rf"^\W*{_AT}(?P<x>.+?)\s+(?:search\s+(?:karo|kar\s+do|kar|cheyyi|cheyi|chey|cheyandi)|dhoondo|dhundo|dhundho|dhoondh\s+do|vetuku|vethuku|vetukandi)\W*$", re.I)
_PLAY = re.compile(rf"^\W*{_AT}(?P<x>.+?)\s+(?:chalao|chala\s+do|bajao|baja\s+do|sunao|suna\s+do|laga\s+do|lagao|play\s+(?:karo|kar\s+do|kar|cheyyi|cheyi|chey|cheyandi)|pettu|pettandi)\W*$", re.I)
_PAUSE = re.compile(r"^\W*(?:(?:gaana|gana|song|video|music|isko|ise|paata|adi)\s+)?(?:band\s+(?:karo|kar\s+do)|roko|rok\s+do|aapu|aapeyyi|apeyi|aapandi)\W*$", re.I)
_MEANING = re.compile(r"\b(?:translate|meaning|matlab|ardham|artham|bolte|antaru|likho|likh|raayi|rayi|poem|kavita|story|kahani|yaad|gurthu)\b", re.I)


def _bare(x: str) -> str:
    return " ".join(re.sub(rf"\b(?:{_SMALL})\b", " ", x, flags=re.I).split())


def in_english(text: str) -> str:
    """The order in plain English, or the text as it was."""
    t = " ".join(text.split())
    if not 1 < len(t.split()) <= 16 or _MEANING.search(t):
        return text
    if _PAUSE.match(t):
        return "pause it"
    if (m := _OPEN.match(t)) and 0 < len(x := _bare(m["x"]).split()) <= 4:
        return f"open {re.sub(r'(?i)^(?:mera|meri|mere|naa)$', 'my', x[0])} {' '.join(x[1:])}".strip()
    if m := _PLAY.match(t):
        x = re.sub(r"\b(?:gaane|gaana|gane|gana|geet|paatalu|paata|patalu)\b", "songs", m["x"], flags=re.I)
        heard = m["site"] and re.match(r"(?:youtube|yt|spotify|jiosaavn|gaana|wynk)\b", m["site"], re.I) or re.search(r"\b(?:songs?|music|videos?|trailers?|bhajans?|ghazals?|movies?|playlist|album|podcast)\b", x, re.I)
        good = re.search(rf"\b(?:{_GOOD})\b", x, re.I)
        if heard and (x := _bare(re.sub(rf"\b(?:{_GOOD})\b", " ", x, flags=re.I))):  # not the fan, a joke, or a phone call
            return f"play {'best ' if good else ''}{x} on {(m['site'] or 'youtube').lower()}"
    if (m := _SEARCH.match(t)) and (x := _bare(m["x"])):
        return f"search {m['site']} for {x}" if m["site"] else f"search for {x}"
    n, good, show = _LIMIT.search(t), re.search(rf"\b(?:{_GOOD})\b", t, re.I), re.search(rf"\b(?:{_SHOW})\W*$", t, re.I)
    if show and (n or good) and (re.search(rf"\b(?:{_SMALL})\b", t, re.I) or not good or good[0].lower() not in ("best", "top")):
        x = _LIMIT.sub(" ", t[:show.start()])
        x = re.sub(r"\b(?:peru|perlu|naam)\b", " ", x, flags=re.I)
        if re.fullmatch(r"\W*(?:(?:kuch|kuchh|emaina|edaina|cheez|baat|joke|story)\W*)+", _bare(re.sub(rf"\b(?:{_GOOD})\b", " ", x, flags=re.I)) or "kuch", re.I):
            return text
        cheap = "" if n or not re.search(r"\bsast[aei]\b", t, re.I) else "cheap "
        if 0 < len((x := _bare(re.sub(rf"\b(?:{_GOOD})\b", " ", x, flags=re.I))).split()) <= 6:
            k = {"k": "000", "h": "000", "t": "000", "l": "00000"}.get((n["k"] or " ")[0].lower(), "") if n else ""
            return f"best {cheap}{x}" + (f" under {n['n'].replace(',', '')}{k}" if n else "")
    return text


_TE = re.compile(r"(?<!\w)(?:naku|naaku|nenu|naa|meeru|miru|meeku|neeku|niku|nuvvu|oka|okati|cheppu|cheppandi|chepandi|cheppagalava|enti|emiti|yenti|ela|elaa|ekkada|eppudu|enduku|endhuku|kavali|undi|undhi|unnaya|unnayi|ledu|ledhu|cheyyi|cheyyandi|cheyali|ivvu|ivvandi|gurinchi|baga|bagundi|bagunda|inka|inko|inkoti|inkokati|matladu|telusa|telusu|ante|kuda|ivala|eeroju|repu|ninna|evaru|manchi|chala)(?!\w)", re.I)
_HI = re.compile(r"(?<!\w)(?:mujhe|mujhko|mera|meri|mere|tum|aap|kya|kaise|kaisa|kaisi|kyu|kyun|kyon|hai|hain|nahi|nahin|batao|bataiye|bata|sunao|suna|chahiye|karo|karna|karu|karun|aur|ek|kal|aaj|accha|acha|achha|kuch|kaha|kahan|kab|kaun|kitna|kitne|kitni|samjhao|bolo|dusra|dusri|phir|thoda|matlab|yaar)(?!\w)", re.I)


def typed(text: str, before: list[str] = ()) -> str:
    """Telugu or Hindi in English letters, or nothing. One word is enough when the message before was written like that: "inkoti"."""
    if len(text) > 400 or not text.isascii() or re.search(r"\b(?:in|to) english\b|\btranslat|\bmeans?\b|\bmeaning\b", text, re.I):
        return ""
    te, hi = len(_TE.findall(text)), len(_HI.findall(text))
    if max(te, hi) < 2:
        old = typed(before[-1]) if before and len(text.split()) <= 5 else ""
        return old if old and (te if old == "Telugu" else hi) else ""
    return "Telugu" if te > hi else "Hindi"
