"""What Errand says about itself: which model answers, and where the user's words go. A model asked this makes something up, often that it is another company's assistant."""
import re

_L = r"^\W*(?:(?:hey|hi|hello|ok(?:ay)?|so|and|but|wait|errand|please|tell me|by the way|btw)\b[\s,]*)*"
_E = r"(?:\s+(?:now|right now|here|exactly|really|btw|by the way|please|errand|for me|in this chat))*\W*$"
_MINE = r"(?:my|our|the|this|these)\s+(?:(?:personal|private|chat)\s+)?(?:data|chats?|messages?|info(?:rmation)?|conversations?|details|history|files?|passwords?|questions?|prompts?)"
_NAMES = r"(?:chat ?gpt|gpt[- ]?[\w.]*|open ?ai|claude|anthropic|gemini|google|bard|llama|meta ai|qwen|deepseek|mistral|grok|copilot|siri|alexa|perplexity|hark|nemotron|nvidia)"
_WAYS = [("model", rf"{_L}(?:which|what)(?:['’]?s| is)?\s+(?:(?:kind of|type of|the|your)\s+)*(?:ai\s+|language\s+|chat\s+)*(?:model|llm|ai|version|engine)(?:\s+(?:are you(?:\s+(?:using|running(?: on)?|based on|built on))?|do you (?:use|run|run on)|is this|am i (?:using|talking to|chatting with)|is (?:it|errand) using|is answering|powers? you|behind you|(?:do|did) you use for this))?{_E}"),
         ("model", rf"{_L}are you\s+(?:(?:based on|using|running(?: on)?|made by|from|really|just|a|an)\s+)*{_NAMES}(?:\s*(?:model|or\s+{_NAMES}))*{_E}"), ("model", rf"{_L}what are you (?:running|based|built) on{_E}"),
         ("data", rf"{_L}(?:are|do|will|did|can|would)\s+you\s+(?:ever\s+)?(?:send(?:ing)?|shar(?:e|ing)|stor(?:e|ing)|sav(?:e|ing)|collect(?:ing)?|sell(?:ing)?|upload(?:ing)?|us(?:e|ing)|keep(?:ing)?|record(?:ing)?|train(?:ing)?(?: on)?)\s+{_MINE}(?:\s+(?:anywhere|to (?:any(?:one|body)|the (?:cloud|internet)|{_NAMES}|a server|others?)|online|somewhere|with (?:any(?:one|body)|others?|{_NAMES})|in the cloud|for training|for ai training))*{_E}"),
         ("data", rf"{_L}where\s+(?:does|do|is|are|will)\s+{_MINE}\s+(?:go|going|stored|saved|kept|sent|end up|live)(?:\s+to)?{_E}"), ("data", rf"{_L}(?:is|are)\s+(?:{_MINE}|errand)\s+(?:really\s+)?(?:private|safe|secure|local|encrypted|confidential)(?:\s+(?:with you|here))?{_E}"),
         ("data", rf"{_L}(?:who|can (?:any(?:one|body)|others?|someone|you|{_NAMES}))\s+(?:else\s+)?(?:can\s+)?(?:see|read|access)\s+{_MINE}{_E}"), ("data", rf"{_L}(?:do|can|will)\s+you\s+work\s+(?:offline|without (?:the )?(?:internet|wifi|a connection))|{_L}are you (?:offline|online|local|in the cloud){_E}"), ("data", rf"{_L}(?:what(?:['’]?s| is) your\s+)?privacy(?: policy)?{_E}"),
         ("who", rf"{_L}(?:who|what)\s+(?:are|r)\s+(?:you|u){_E}"), ("who", rf"{_L}who\s+(?:made|created|built|developed|owns|designed|programmed)\s+(?:you|u|errand|this app){_E}"), ("who", rf"{_L}what(?:['’]?s| is)\s+(?:your|ur)\s+name{_E}"), ("who", rf"{_L}are\s+you\s+(?:a\s+|an\s+)?(?:human|real(?: person)?|robot|bot|ai|person|machine){_E}"), ("who", rf"{_L}(?:tell me\s+)?about\s+(?:yourself|you){_E}|{_L}introduce yourself{_E}")]


_LOOSE = re.compile(rf"{_L}(?:which|what)(?:['’]?s| is)?\s+(?:the\s+)?(?:model|version|engine)(?:\s+is\s+(?:this|it))?{_E}", re.I)  # in the middle of a chat about cars this is about the car


def read(text: str, first: bool = True) -> str:
    """What is asked about Errand: "model", "data", "who" or nothing. first: nothing was said in this chat before."""
    t = " ".join(text.split())
    if len(t) > 120 or not first and _LOOSE.match(t):
        return ""
    return next((k for k, rx in _WAYS if re.match(rx, t, re.I)), "")


_GOES = {"chat": "what you write in a chat, and the files you add to it", "browse": "what you ask for in the browser, with the pages it opens", "vision": "pictures you add, and pictures of web pages", "background": "release notes I read to improve myself"}


def _and(words: list[str]) -> str:
    return " and ".join(x for x in (", ".join(words[:-1]), words[-1]) if x)


def answer(what: str, router, db, last: dict | None = None) -> str:
    """last: the meta of the last answer in this chat that a model wrote."""
    jobs = {j: router.choice(j) for j in _GOES}
    (pid, model), browse = jobs["chat"], jobs["browse"]
    name = lambda p, m: f"**{m}** on this computer" if router.is_local(p) else f"**{m}** from {router.label(p)}, over the internet"
    now = f"Your chats are answered by {name(pid, model)}."
    may = db.get("cloud_fallback", False)
    spare = list(dict.fromkeys((b["provider"], b["model"]) for b in db.get("backup", []) or [] if not router.is_local(b["provider"]))) if may or not router.is_local(pid) else []
    if what == "who":
        return f"I'm Errand, an assistant program that runs on your own computer. I'm not a person. {now} The company behind that model did not make me. Ask “what can you do?” to see what I'm good at."
    if what == "model":
        out = [now]
        if browse != jobs["chat"]:
            out.append(f"Tasks in the browser are done by {name(*browse)}.")
        if spare := [x for x in spare if x != jobs["chat"]]:
            out.append(f"If that one can't answer, {_and([name(*x) for x in spare])} can step in.")
        if last and last.get("model") and last["model"] != model:
            out.append(f"The last answer here came from **{last['model']}**{' on this computer' if last.get('local') else ''}.")
        return " ".join(out) + "\n\nSums, dates, reminders, lists and records are done by the program itself, without a model. You can choose another model under Settings."
    away: dict[str, list[str]] = {}
    for j, words in _GOES.items():
        if not router.is_local(jobs[j][0]):
            away.setdefault(router.label(jobs[j][0]), []).append(words)
    more = [x for x in dict.fromkeys(router.label(p) for p, _ in spare) if x not in away]
    stays = router.is_local(pid) and not more
    out = ["**Your chats stay here.** They are answered by a model on this computer, and what you write in them goes to no AI company."] if stays else []
    if away:
        out.append("**What goes to an AI company:**\n\n" + "\n".join(f"- To {k}: {'; '.join(v)}." for k, v in away.items()))
    if more:
        out.append(f"**When a model can't answer,** the same goes to {_and(more)}, because you {'allowed that' if may else 'chose it as a backup'} under Settings.")
    if away or more:
        out.append("Free plans may learn from what you send. Each provider's terms are linked under Settings.")
    keeps = db.get("keep_private_local", True)
    out.append("**Websites** I open or search for you see what any visitor shows them: the address, and the words of the search.")
    if keeps:
        out.append("**What I keep from every AI company:** your saved notes, your goals, your records of spending, debts and health, passwords and API keys saved in Errand, and the names of files I find on this computer. A file you add to a message goes along with it.")
    else:
        out.append("**Passwords and API keys** saved in Errand go to no AI company. Your notes and records may go along with a question, because you allowed that under Settings.")
    out.append("Chats are stored on this computer only, and deleting one deletes it here." + (" Without internet, chats, sums, reminders and lists still work, but websites don't." if stays else ""))
    return "\n\n".join(out)
