"""Everyday sentences in Telugu and Hindi, written by hand: "good morning in telugu for my grandmother". A small model answered "Good morning gaaru!", and took seven seconds."""
import re

# what is said in English: Telugu, how it sounds, Hindi, how it sounds
_SAID = {
    "good morning": ("శుభోదయం", "Subhodayam", "सुप्रभात", "Suprabhat"),
    "good evening": ("శుభ సాయంత్రం", "Subha sayantram", "शुभ संध्या", "Shubh sandhya"),
    "good night": ("శుభ రాత్రి", "Subha ratri", "शुभ रात्रि", "Shubh ratri"),
    "thank you": ("ధన్యవాదాలు", "Dhanyavadalu", "धन्यवाद", "Dhanyavaad"),
    "sorry": ("క్షమించండి", "Kshaminchandi", "माफ़ कीजिए", "Maaf kijiye"),
    "how are you": ("మీరు ఎలా ఉన్నారు?", "Meeru ela unnaru?", "आप कैसे हैं?", "Aap kaise hain?"),
    "happy birthday": ("పుట్టినరోజు శుభాకాంక్షలు", "Puttinaroju subhakankshalu", "जन्मदिन मुबारक हो", "Janmadin mubarak ho"),
    "happy new year": ("నూతన సంవత్సర శుభాకాంక్షలు", "Nutana samvatsara subhakankshalu", "नया साल मुबारक हो", "Naya saal mubarak ho"),
    "happy anniversary": ("పెళ్లి రోజు శుభాకాంక్షలు", "Pelli roju subhakankshalu", "शादी की सालगिरह मुबारक हो", "Shaadi ki saalgirah mubarak ho"),
    "happy diwali": ("దీపావళి శుభాకాంక్షలు", "Deepavali subhakankshalu", "दिवाली की शुभकामनाएँ", "Diwali ki shubhkamnayein"),
    "happy sankranti": ("సంక్రాంతి శుభాకాంక్షలు", "Sankranti subhakankshalu", "मकर संक्रांति की शुभकामनाएँ", "Makar Sankranti ki shubhkamnayein"),
    "congratulations": ("అభినందనలు", "Abhinandanalu", "बधाई हो", "Badhaai ho"),
    "get well soon": ("మీరు త్వరగా కోలుకోవాలని కోరుకుంటున్నాను", "Meeru tvaraga kolukovalani korukuntunnanu", "जल्दी ठीक हो जाइए", "Jaldi theek ho jaiye"),
    "happy journey": ("శుభ ప్రయాణం", "Subha prayanam", "शुभ यात्रा", "Shubh yatra"),
    "welcome": ("స్వాగతం", "Swagatam", "स्वागत है", "Swagat hai"),
    "what is your name": ("మీ పేరు ఏమిటి?", "Mee peru emiti?", "आपका नाम क्या है?", "Aapka naam kya hai?"),
    "i don't understand": ("నాకు అర్థం కాలేదు", "Naaku artham kaledu", "मुझे समझ नहीं आया", "Mujhe samajh nahi aaya"),
    "how much is this": ("ఇది ఎంత?", "Idi enta?", "यह कितने का है?", "Yeh kitne ka hai?"),
    "please help me": ("దయచేసి నాకు సహాయం చేయండి", "Dayachesi naaku sahayam cheyandi", "कृपया मेरी मदद कीजिए", "Kripya meri madad kijiye"),
}
_ALSO = {"thanks": "thank you", "thank you very much": "thank you", "i am sorry": "sorry", "i'm sorry": "sorry", "goodnight": "good night", "gud morning": "good morning", "gm": "good morning", "gn": "good night", "happy bday": "happy birthday", "happy birthday to you": "happy birthday", "birthday wishes": "happy birthday", "birthday wish": "happy birthday",
         "new year wishes": "happy new year", "happy wedding anniversary": "happy anniversary", "wedding anniversary wishes": "happy anniversary", "happy marriage anniversary": "happy anniversary", "happy deepavali": "happy diwali", "diwali wishes": "happy diwali", "happy pongal": "", "sankranti wishes": "happy sankranti", "happy makar sankranti": "happy sankranti",
         "congrats": "congratulations", "safe journey": "happy journey", "have a safe journey": "happy journey", "what's your name": "what is your name", "i do not understand": "i don't understand", "i dont understand": "i don't understand", "how much does this cost": "how much is this", "how much is it": "how much is this", "help me please": "please help me", "please help": "please help me"}
_WHO = {  # who is spoken to: Telugu, Hindi. Two words where the two sides of a family differ
    "mother|mom|mum|mummy|amma": ("అమ్మ", "Amma", "माँ", "Maa"), "father|dad|daddy|nanna|papa": ("నాన్న", "Nanna", "पापा", "Papa"),
    "grandmother|grandma|granny": ("నానమ్మ", "Nanamma", "दादी", "Dadi"), "grandfather|grandpa|grandad": ("తాతయ్య", "Tatayya", "दादाजी", "Dadaji"),
    "elder sister|older sister|big sister": ("అక్క", "Akka", "दीदी", "Didi"), "elder brother|older brother|big brother": ("అన్నయ్య", "Annayya", "भैया", "Bhaiya")}
_OTHER = {"grandmother": ("your mother's mother is “అమ్మమ్మ” (Ammamma)", "your mother's mother is “नानी” (Nani)"), "grandfather": ("", "your mother's father is “नानाजी” (Nanaji)")}
_P = "|".join(sorted((re.escape(p) for p in [*_SAID, *_ALSO]), key=len, reverse=True))
_FOR = r"(?:\s+(?:for|to|wish(?:es)?\s+(?:for|to))\s+(?:my\s+|our\s+)?(?P<{0}>" + "|".join(_WHO) + r"))?"
_ASK = [re.compile(rf"^\W*(?:(?:please|pls|hey|ok|and|now|can you|could you|tell me|write|say|send me|give me|a|wish)\b[\s,]*)*(?:how (?:do|can|should|to)\s*(?:you|i|we)?\s*(?:say|write|wish|tell)\s+|what is\s+|translate\s+|say\s+)?(?:to\s+)?[\"'“‘]?(?P<p>{_P})[\"'”’]?{_FOR.format('w')}\s+(?:in|into|to)\s+(?P<l>telugu|hindi)(?:\s+(?:language|script|letters))?{_FOR.format('w2')}\W*$", re.I),
        re.compile(rf"^\W*(?P<p>{_P})\s+(?P<l>telugu|hindi)\s+(?:lo|me|mein)(?P<w>)(?P<w2>)(?:\s+(?:ela cheppali|kaise (?:bole|kahe|bolte hai)\w*))?\W*$", re.I)]
_NEXT = re.compile(r"^\W*(?:(?:and|now|what about|how about|ok)\b[\s,]*)*(?:in\s+(?P<l>telugu|hindi)|(?P<p>" + _P + r"))\W*$", re.I)


def read(text: str, last: dict | None = None) -> dict | None:
    t = " ".join(text.replace("’", "'").split())
    m = next((m for rx in _ASK if (m := rx.match(t))), None)
    if m:
        p = m["p"].lower()
        p = _ALSO.get(p, p)
        w = (m["w"] or m["w2"] or "").lower()
        return {"p": p, "l": m["l"].lower(), "w": w} if p else None
    if last and (m := _NEXT.match(t)):
        p = (m["p"] or last["p"]).lower()
        p = _ALSO.get(p, p)
        return {**last, "p": p, "l": (m["l"] or last["l"]).lower()} if p else None
    return None


def answer(q: dict) -> str:
    hi = q["l"] == "hindi"
    said = _SAID[q["p"]][2 * hi:2 * hi + 2]
    names = next((v[2 * hi:2 * hi + 2] for k, v in _WHO.items() if q["w"] and q["w"] in k.split("|")), None)
    line, sound = (f"{names[0]}, {said[0]}", f"{names[1]}, {said[1][0].lower() + said[1][1:]}") if names else said
    more = ""
    if q["p"] == "how are you" and not names:
        more = ("To a woman: “आप कैसी हैं?” (Aap kaisi hain?)" if hi else "To a friend: “నువ్వు ఎలా ఉన్నావు?” (Nuvvu ela unnavu?)") + "."
    if q["w"] and (key := next((k for k in _OTHER if q["w"] in next((ks for ks in _WHO if ks.startswith(k)), "").split("|")), "")) and (note := _OTHER[key][hi]):
        more = note[0].upper() + note[1:] + "."
    return f"**{line}**\n\nIt is said: *{sound.rstrip('?')}*." + (f" {more}" if more else "")
