"""Short messages in Telugu and Hindi, written by hand: "write a birthday message for amma in telugu". A small model wrote words that do not exist, and the larger ones took a minute."""
import re

# occasion: polite Telugu, how it reads, close Telugu, how it reads, and the same for Hindi. One form is enough where it speaks to a couple or a family.
_FAMILY = ("మీకు, మీ కుటుంబానికి {} శుభాకాంక్షలు! {}", "Meeku, mee kutumbaniki {} subhakankshalu! {}", "आपको और आपके परिवार को {} की हार्दिक शुभकामनाएँ! {}", "Aapko aur aapke parivaar ko {} ki haardik shubhkamnayein! {}")
_HOME = ("ఈ పండుగ మీ ఇంట్లో ఆనందాన్ని, ఆరోగ్యాన్ని నింపాలని కోరుకుంటున్నాను.", "Ee panduga mee intlo aanandanni, aarogyanni nimpalani korukuntunnanu.", "यह त्योहार आपके घर में खुशियाँ और सेहत लेकर आए।", "Yeh tyohaar aapke ghar mein khushiyan aur sehat lekar aaye.")
_YEAR = ("ఈ కొత్త సంవత్సరం మీకు ఆరోగ్యాన్ని, ఆనందాన్ని, విజయాన్ని ఇవ్వాలని కోరుకుంటున్నాను.", "Ee kotta samvatsaram meeku aarogyanni, aanandanni, vijayanni ivvalani korukuntunnanu.", "यह साल आपके लिए सेहत, खुशियाँ और सफलता लेकर आए।", "Yeh saal aapke liye sehat, khushiyan aur safalta lekar aaye.")


def _feast(te: str, te_read: str, hi: str, hi_read: str, wish: tuple = _HOME) -> dict:
    a, b, c, d = (f.format(n, w) for f, n, w in zip(_FAMILY, (te, te_read, hi, hi_read), wish))
    return {"telugu": [(a, b)], "hindi": [(c, d)]}


TEXTS = {
    "birthday": {"telugu": [("పుట్టినరోజు శుభాకాంక్షలు! మీరు ఎప్పుడూ ఆరోగ్యంగా, సంతోషంగా ఉండాలని కోరుకుంటున్నాను. ఈ రోజు మీకు చాలా ఆనందంగా గడవాలి.", "Puttinaroju subhakankshalu! Meeru eppudu aarogyanga, santoshanga undalani korukuntunnanu. Ee roju meeku chala aanandanga gadavali."),
                            ("పుట్టినరోజు శుభాకాంక్షలు! నువ్వు ఎప్పుడూ ఇలాగే నవ్వుతూ, సంతోషంగా ఉండాలి. నీ కలలన్నీ నిజం కావాలని కోరుకుంటున్నాను.", "Puttinaroju subhakankshalu! Nuvvu eppudu ilaage navvutu, santoshanga undali. Nee kalalanni nijam kavalani korukuntunnanu.")],
                 "hindi": [("जन्मदिन की हार्दिक शुभकामनाएँ! मेरी दुआ है कि आप हमेशा स्वस्थ और खुश रहें। आपका आज का दिन बहुत अच्छा बीते।", "Janmadin ki haardik shubhkamnayein! Meri dua hai ki aap hamesha swasth aur khush rahein. Aapka aaj ka din bahut achha beete."),
                           ("जन्मदिन मुबारक हो! तुम हमेशा ऐसे ही मुस्कुराते रहो। तुम्हारे सारे सपने सच हों।", "Janmadin mubarak ho! Tum hamesha aise hi muskurate raho. Tumhare saare sapne sach hon.")]},
    "anniversary": {"telugu": [("పెళ్లి రోజు శుభాకాంక్షలు! మీరిద్దరూ ఎప్పుడూ ఇలాగే ప్రేమగా, సంతోషంగా ఉండాలని కోరుకుంటున్నాను.", "Pelli roju subhakankshalu! Meeriddaru eppudu ilaage premaga, santoshanga undalani korukuntunnanu.")],
                    "hindi": [("शादी की सालगिरह मुबारक हो! आप दोनों का साथ और प्यार हमेशा ऐसे ही बना रहे।", "Shaadi ki saalgirah mubarak ho! Aap dono ka saath aur pyaar hamesha aise hi bana rahe.")]},
    "wedding": {"telugu": [("మీ పెళ్లికి హృదయపూర్వక శుభాకాంక్షలు! మీ కొత్త జీవితం ప్రేమతో, సంతోషంతో నిండి ఉండాలని కోరుకుంటున్నాను.", "Mee pelliki hrudayapurvaka subhakankshalu! Mee kotta jeevitam prematho, santoshamtho nindi undalani korukuntunnanu.")],
                "hindi": [("शादी की बहुत-बहुत बधाई! आप दोनों का नया जीवन प्यार और खुशियों से भरा रहे।", "Shaadi ki bahut-bahut badhaai! Aap dono ka naya jeevan pyaar aur khushiyon se bhara rahe.")]},
    "sankranti": _feast("సంక్రాంతి", "Sankranti", "मकर संक्रांति", "Makar Sankranti"), "ugadi": _feast("ఉగాది", "Ugadi", "उगादि", "Ugadi", _YEAR), "new year": _feast("నూతన సంవత్సర", "nutana samvatsara", "नए साल", "naye saal", _YEAR),
    "diwali": _feast("దీపావళి", "Deepavali", "दिवाली", "Diwali", ("ఈ దీపాల పండుగ మీ జీవితంలో వెలుగు నింపాలని కోరుకుంటున్నాను.", "Ee deepala panduga mee jeevitamlo velugu nimpalani korukuntunnanu.", "दीपों का यह त्योहार आपके जीवन में रोशनी लेकर आए।", "Deepon ka yeh tyohaar aapke jeevan mein roshni lekar aaye.")),
    "dasara": _feast("దసరా", "Dasara", "दशहरे", "Dussehre", ("మీరు చేసే ప్రతి పనిలోనూ విజయం కలగాలని కోరుకుంటున్నాను.", "Meeru chese prati panilonu vijayam kalagalani korukuntunnanu.", "आपको हर काम में सफलता मिले।", "Aapko har kaam mein safalta mile.")),
    "christmas": _feast("క్రిస్మస్", "Christmas", "क्रिसमस", "Christmas"),
    "thank you": {"telugu": [("మీరు చేసిన సహాయానికి చాలా ధన్యవాదాలు. అవసరమైన సమయంలో మీరు నాకు అండగా ఉన్నారు. అది నేను ఎప్పటికీ మర్చిపోను.", "Meeru chesina sahayaniki chala dhanyavadalu. Avasaramaina samayamlo meeru naaku andaga unnaru. Adi nenu eppatiki marchiponu."),
                             ("నువ్వు చేసిన సహాయానికి చాలా థాంక్స్. అవసరమైన సమయంలో నువ్వు నాకు అండగా ఉన్నావు. అది నేను ఎప్పటికీ మర్చిపోను.", "Nuvvu chesina sahayaniki chala thanks. Avasaramaina samayamlo nuvvu naaku andaga unnavu. Adi nenu eppatiki marchiponu.")],
                  "hindi": [("आपकी मदद के लिए बहुत-बहुत धन्यवाद। ज़रूरत के समय आपने मेरा साथ दिया, यह मुझे हमेशा याद रहेगा।", "Aapki madad ke liye bahut-bahut dhanyavaad. Zaroorat ke samay aapne mera saath diya, yeh mujhe hamesha yaad rahega."),
                            ("तुम्हारी मदद के लिए बहुत शुक्रिया। ज़रूरत के समय तुमने मेरा साथ दिया, यह मुझे हमेशा याद रहेगा।", "Tumhari madad ke liye bahut shukriya. Zaroorat ke samay tumne mera saath diya, yeh mujhe hamesha yaad rahega.")]},
    "sorry": {"telugu": [("నన్ను క్షమించండి. నా వల్ల మీకు బాధ కలిగింది, అది నా తప్పే. మళ్ళీ ఇలా జరగకుండా చూసుకుంటాను.", "Nannu kshaminchandi. Naa valla meeku baadha kaligindi, adi naa tappe. Malli ila jaragakunda chusukuntanu."),
                         ("నన్ను క్షమించు. నా వల్ల నీకు బాధ కలిగింది, అది నా తప్పే. మళ్ళీ ఇలా జరగకుండా చూసుకుంటాను.", "Nannu kshaminchu. Naa valla neeku baadha kaligindi, adi naa tappe. Malli ila jaragakunda chusukuntanu.")],
              "hindi": [("मुझे माफ़ कर दीजिए। मेरी वजह से आपको दुख हुआ, यह मेरी गलती थी। आगे से ऐसा नहीं होगा।", "Mujhe maaf kar dijiye. Meri vajah se aapko dukh hua, yeh meri galti thi. Aage se aisa nahi hoga."),
                        ("मुझे माफ़ कर दो। मेरी वजह से तुम्हें दुख हुआ, यह मेरी गलती थी। आगे से ऐसा नहीं होगा।", "Mujhe maaf kar do. Meri vajah se tumhein dukh hua, yeh meri galti thi. Aage se aisa nahi hoga.")]},
    "get well": {"telugu": [("మీరు త్వరగా కోలుకోవాలని కోరుకుంటున్నాను. బాగా విశ్రాంతి తీసుకోండి. ఏదైనా అవసరమైతే నాకు చెప్పండి.", "Meeru tvaraga kolukovalani korukuntunnanu. Baaga visranti teesukondi. Edaina avasaramaithe naaku cheppandi."),
                            ("నువ్వు త్వరగా కోలుకోవాలని కోరుకుంటున్నాను. బాగా విశ్రాంతి తీసుకో. ఏదైనా అవసరమైతే నాకు చెప్పు.", "Nuvvu tvaraga kolukovalani korukuntunnanu. Baaga visranti teesuko. Edaina avasaramaithe naaku cheppu.")],
                 "hindi": [("जल्दी ठीक हो जाइए। अच्छे से आराम कीजिए। कुछ भी चाहिए हो तो मुझे बताइए।", "Jaldi theek ho jaiye. Achhe se aaraam kijiye. Kuch bhi chahiye ho to mujhe bataiye."), ("जल्दी ठीक हो जाओ। अच्छे से आराम करो। कुछ भी चाहिए हो तो मुझे बताओ।", "Jaldi theek ho jao. Achhe se aaraam karo. Kuch bhi chahiye ho to mujhe batao.")]},
    "congratulations": {"telugu": [("మీకు హృదయపూర్వక అభినందనలు! మీ కష్టానికి తగిన ఫలితం దక్కింది. మీరు ఇలాగే మరిన్ని విజయాలు సాధించాలని కోరుకుంటున్నాను.", "Meeku hrudayapurvaka abhinandanalu! Mee kashtaniki tagina phalitam dakkindi. Meeru ilaage marinni vijayalu sadhinchalani korukuntunnanu."),
                                   ("నీకు హృదయపూర్వక అభినందనలు! నీ కష్టానికి తగిన ఫలితం దక్కింది. నువ్వు ఇలాగే మరిన్ని విజయాలు సాధించాలని కోరుకుంటున్నాను.", "Neeku hrudayapurvaka abhinandanalu! Nee kashtaniki tagina phalitam dakkindi. Nuvvu ilaage marinni vijayalu sadhinchalani korukuntunnanu.")],
                        "hindi": [("बहुत-बहुत बधाई हो! आपकी मेहनत रंग लाई। आप ऐसे ही आगे बढ़ते रहें।", "Bahut-bahut badhaai ho! Aapki mehnat rang laayi. Aap aise hi aage badhte rahein."), ("बहुत-बहुत बधाई हो! तुम्हारी मेहनत रंग लाई। तुम ऐसे ही आगे बढ़ते रहो।", "Bahut-bahut badhaai ho! Tumhari mehnat rang laayi. Tum aise hi aage badhte raho.")]},
}
_PARENT = {"telugu": [("పుట్టినరోజు శుభాకాంక్షలు! మీరు నా కోసం చేసిన ప్రతిదానికీ చాలా థాంక్స్. మీరు ఎప్పుడూ ఆరోగ్యంగా, సంతోషంగా ఉండాలని కోరుకుంటున్నాను.", "Puttinaroju subhakankshalu! Meeru naa kosam chesina pratidaniki chala thanks. Meeru eppudu aarogyanga, santoshanga undalani korukuntunnanu."),
                      ("పుట్టినరోజు శుభాకాంక్షలు! నువ్వు నా కోసం చేసిన ప్రతిదానికీ చాలా థాంక్స్. నువ్వు ఎప్పుడూ ఆరోగ్యంగా, సంతోషంగా ఉండాలని కోరుకుంటున్నాను.", "Puttinaroju subhakankshalu! Nuvvu naa kosam chesina pratidaniki chala thanks. Nuvvu eppudu aarogyanga, santoshanga undalani korukuntunnanu.")],
           "hindi": [("जन्मदिन की हार्दिक शुभकामनाएँ! आपने मेरे लिए जो कुछ किया है, उसके लिए बहुत-बहुत धन्यवाद। आप हमेशा स्वस्थ और खुश रहें।", "Janmadin ki haardik shubhkamnayein! Aapne mere liye jo kuch kiya hai, uske liye bahut-bahut dhanyavaad. Aap hamesha swasth aur khush rahein.")]}
_TE, _HI = "[\u0C00-\u0C7F]*", "[\u0900-\u097F]*"
_WHEN = [("anniversary", rf"(?:wedding |marriage )?anniversary|pelli ?roju|(?:shaadi ki )?saalgirah|పెళ్లి ?రోజు{_TE}|सालगिरह"), ("wedding", r"wedding|marriage|pelli(?:ki)?|shaadi"), ("birthday", rf"birth ?day|b-?day|puttina ?roju(?:ki|ku)?|janma?din|పుట్టిన ?రోజు{_TE}|जन्मदिन"), ("sankranti", rf"(?:makar(?:a)? )?sankra?nth?i|pongal|సంక్రాంతి{_TE}|संक्रांति"),
         ("ugadi", rf"ugadi|ఉగాది{_TE}|उगादि"), ("new year", rf"(?:happy )?new year|naya saal|కొత్త సంవత్సరం{_TE}|नया साल|नए साल"), ("diwali", rf"diwali|deepavali|దీపావళి{_TE}|दिवाली|दीपावली"), ("dasara", rf"dasara|dussehra|dasera|vijayadashami|దసరా{_TE}|दशहरा"), ("christmas", rf"christmas|x-?mas|క్రిస్మస్{_TE}|क्रिसमस"),
         ("thank you", r"thank ?(?:you|s|ing)|gratitude|dhanyavad(?:alu|amulu)?|dhanyavaad"), ("sorry", r"sorry|apology|apologi[sz]ing|kshamapana|maafi"), ("get well", r"get well(?: soon)?|speedy recovery"), ("congratulations", r"congrat(?:ulation)?s?(?:ory)?|abhinandanalu|badhaai")]
# who it is for: how Telugu and Hindi call them, and whether Telugu / Hindi is close
_WHO = [(rf"mother|mom|mum|mummy|amma(?:ki|ku)?|maa|mata ji|అమ్మ{_TE}|माँ|मम्मी", ("అమ్మా", "Amma", "माँ", "Maa"), (1, 0)), (rf"father|dad|daddy|nanna(?:ki|ku)?|papa|నాన్న{_TE}|पापा", ("నాన్నా", "Nanna", "पापा", "Papa"), (0, 0)),
        (r"(?:elder |older |big )sister|akka(?:ki|ku)?|didi", ("అక్కా", "Akka", "दीदी", "Didi"), (1, 0)), (r"(?:elder |older |big )brother|anna(?:yya)?(?:ki|ku)?|bhaiya", ("అన్నయ్యా", "Annayya", "भैया", "Bhaiya"), (1, 0)),
        (r"(?:younger |little |small )sister|chelli(?:ki|ku)?", ("చెల్లీ", "Chelli", "", ""), (1, 1)), (r"(?:younger |little |small )brother|tammudu|tammudi(?:ki|ku)", ("తమ్ముడూ", "Tammudu", "", ""), (1, 1)),
        (r"grandmother|grandma|granny|nanamma|dadi", ("నానమ్మా", "Nanamma", "दादी", "Dadi"), (0, 0)), (r"grandfather|grandpa|tatayya|dada ?ji", ("తాతయ్యా", "Tatayya", "दादाजी", "Dadaji"), (0, 0)), (r"sir|boss|manager|teacher|colleague|uncle|aunt(?:y|ie)?|parents|team|customers?|clients?|everyone|everybody|all|family|relatives|office|group|staff|students|instagram|facebook|insta|neighbou?rs?", ("", "", "", ""), (0, 0)),
        (r"(?:best |close )?friend|sister|brother|wife|husband|son|daughter|girlfriend|boyfriend|cousin|snehitudu|dost", ("", "", "", ""), (1, 1))]
_WORD = r"(?:message|msg|sms|wish(?:es)?|greetings?|text|whats ?app|status|sandesh(?:am)?|card|మెసేజ్|సందేశం|శుభాకాంక్షలు|मैसेज|संदेश|शुभकामनाएँ)"
_FILLER = re.compile(rf"\b(?:please|pls|can|could|you|write|draft|make|create|give|send|need|want|i|me|us|a|an|the|my|our|for|to|on|in|of|with|short|small|little|nice|good|sweet|simple|beautiful|cute|lovely|some|one|her|his|their|him|them|is|today|tomorrow|happy|day|language|english|letters|script|both|and|also|now|what|how|about|ok|oka|chinna|manchi|rayi|raayi|rayandi|raasi|ivvu|ivvandi|cheppu|kavali|na|naa|maa|mee|lo|ki|ku|kosam|ek|chhota|sa|accha|likho|likh|do|dijiye|ke|liye|mein|me|ka|par|festival|soon)\b|(?:ఒక|చిన్న|మంచి|రాయి|రాయండి|రాసి|ఇవ్వు|ఇవ్వండి|కోసం|మా|నా|కి|కు|తెలుగులో|एक|छोटा|सा|लिखो|लिखिए|के|लिए|मेरी|मेरे|हिंदी|हिन्दी|में|को)(?![\u0900-\u0C7F])|[^\w\u0900-\u0C7F]+", re.I)
_CLOSE = {"polite": 0, "formal": 0, "respectful": 0, "close": 1, "casual": 1, "informal": 1, "friendly": 1}


def _find(rx: str, t: str):
    return re.search(rf"(?<![\w\u0900-\u0C7F])(?:{rx})(?![\w\u0900-\u0C7F])", t, re.I)


def read(text: str, last: dict | None = None) -> dict | None:
    """{when, lang, who, name, near}: which message is wanted. Nothing if it has wishes of its own ("mention her garden"), which a model has to write."""
    t = " ".join(text.replace("’", "'").split()).replace("'s ", " ")
    if len(t) > 130 or "\n" in text.strip():
        return None
    lang = "telugu" if _find(r"telugu", t) or re.search("[\u0C00-\u0C7F]", t) else "hindi" if _find(r"hindi", t) or re.search("[\u0900-\u097F]", t) else ""
    when, what = next(((k, m) for k, rx in _WHEN if (m := _find(rx, t))), ("", None))
    if not (when and lang and _find(_WORD, t)) and not (last and len(t.split()) <= 8):
        return None
    if last and not _find(_WORD, t) and when in ("thank you", "sorry", "congratulations"):
        return None  # "thanks", said to Errand itself
    rest = t.replace(what[0], " ", 1) if what else t
    who = next(((i, m) for i, (rx, *_) in enumerate(_WHO) if (m := _find(rx, rest))), None)
    rest = rest.replace(who[1][0], " ", 1) if who else rest
    how = next((k for k in _CLOSE if _find(k, rest)), "")
    rest = re.sub(rf"(?<![\w]){_WORD}(?![\w])|\b(?:telugu|hindi)\b" + (rf"|\b(?:more\s+)?{how}\b" if how else ""), " ", rest, flags=re.I)
    name = (m := re.search(r"\b(?:for|to)\s+(?:my\s+)?([A-Z][a-z]{2,14}|[a-z]{3,14})\b", rest)) and not _FILLER.fullmatch(m[1]) and m[1] or ""
    rest = rest.replace(name, " ", 1) if name else rest
    if _FILLER.sub("", rest) or (last and not (when or lang or who or name or how)):
        return None
    old = last or {"when": "", "lang": "", "who": -1, "name": "", "near": None}
    if not (when or old["when"]) or not (lang or old["lang"]):
        return None
    new = {"when": when or old["when"], "lang": lang or old["lang"], "who": who[0] if who else -1 if name else old["who"], "name": name.title() if name else "" if who else old["name"], "near": _CLOSE[how] if how else None if who or name else old["near"]}
    return None if last and new == {k: last.get(k) for k in new} else new


def answer(q: dict) -> str:
    hi, forms = q["lang"] == "hindi", (_PARENT if q["when"] == "birthday" and q["who"] in (0, 1) else TEXTS[q["when"]])[q["lang"]]
    _, call, close = _WHO[q["who"]] if q["who"] >= 0 else ("", ("", "", "", ""), (0, 0))
    near = close[hi] if q["near"] is None else q["near"]
    script, reads = forms[min(near, len(forms) - 1)]
    a, b = (q["name"], q["name"]) if q["name"] else call[2 * hi:2 * hi + 2]
    if a:
        script, reads = f"{a}, {script}", f"{b}, {reads}"
    note = ""
    if len(forms) > 1:
        note = f"\n\nThis speaks to them {'the close way' if near else 'politely'} ({('तुम' if near else 'आप') if hi else ('నువ్వు' if near else 'మీరు')}). Say “{'polite' if near else 'close'}” for the other way."
    return f"{script}\n\nIn English letters:\n\n{reads}{note}"
