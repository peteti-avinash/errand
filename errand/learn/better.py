"""What the user says about Errand itself: "add the best skills from github", "read the browser better", "you are making mistakes".
A model said here that it cannot see the browser, asked which skills were meant, and was sorry without doing anything. The program knows what it can do, so it answers, and starts on it."""
import re
import time

from ..agent.tools import tidied

_GH = "https://github.com/"
# Read one by one on 25 December 2026: they are only instructions, need no code, and are of use to one person at home. The best-known packs are for programmers.
PICKS = [("tailored-resume-generator", "ComposioHQ/awesome-claude-skills/tree/HEAD/tailored-resume-generator", "fits your resume to a job advert"),
         ("content-research-writer", "ComposioHQ/awesome-claude-skills/tree/HEAD/content-research-writer", "researches and writes articles and posts with you, with sources"),
         ("meeting-insights-analyzer", "ComposioHQ/awesome-claude-skills/tree/HEAD/meeting-insights-analyzer", "reads the notes of a meeting and says how you came across"),
         ("doc-coauthoring", "anthropics/skills/tree/HEAD/skills/doc-coauthoring", "writes a longer document with you, part by part")]
_YOU = r"(?:you|u|ya|yourself|ur ?self|your ?self|errand)"
_SKILLS = re.compile(rf"\b(?:add|get|install|find|show|give|download|suggest|recommend|which|what|best|good|top|new|more)\b.*\bskills?\b.*(?:\bgit ?hub\b|\b(?:for|to|in|into) {_YOU}\b)|\bgit ?hub\b.*\bskills?\b", re.I)
_ADD = re.compile(r"^\W*(?:please\s+)?(?:add|install|get)\s+(?:(?:the|this|these|all|those)\s+)*(?:skills?\s+(?P<name>[\w-]+)(?:\s+from\s+git ?hub)?|(?P<all>(?:four|4)\s+skills|all(?: of (?:them|these))?|them(?: all)?))\W*$", re.I)
_LINK = re.compile(r"\b(?:add|install|get|use)\b.*(?P<link>https?://(?:www\.)?github\.com/[\w./-]+)", re.I)
_EYES = re.compile(rf"\b(?:see|seeing|read|reading|look(?:ing)?|understand(?:ing)?|view(?:ing)?)\b.{{0,40}}\b(?:browser|screen|web ?pages?|websites?|page|desktop)\b.{{0,25}}\b(?:better|be+ter|more|clearly|properly|well)\b|\bsee(?:ing)? more on\b.{{0,30}}\b(?:browser|screen|page|desktop)\b"
                   rf"|\b(?:can|do|could|are)\s+{_YOU}\s+(?:able to\s+)?(?:see|seeing|read|look at)\s+(?:the|my|your|ur)\s+(?:browser|screen|desktop|web ?pages?|tabs?)\b", re.I)
_BETTER = re.compile(rf"\b(?:improve|fix|upgrade|update|train|correct|repair|better)\s+{_YOU}\b(?!\s+(?:answer|mistake|grammar))|\b(?:you|u|errand)\s+(?:(?:are|r|is|keep|keeps|always|still|just|only)\s+)*(?:making|make|makes|made|doing|do)\s+(?:(?:so|too|a lot of|lots of|many|more|some|the same)\s+)*(?:mistakes?|errors?|wrong)\b"
                     rf"|\bself[- ]?improv\w*|\bremove the barriers?\b|\blearn from (?:your|ur) mistakes?\b|\b{_YOU} (?:should|must|need to|have to) (?:improve|get better|be better|learn)\b", re.I)
_DAILY = re.compile(r"^\W*(?:improve|get better|look for improvements)\s+(?:by yourself|yourself|on your own)\s+(?:every|each)\s+(?P<how>day|week)\W*$", re.I)


def read(text: str) -> tuple[str, str]:
    """("skills" | "add" | "link" | "eyes" | "better" | "daily", what), or two empty ones."""
    t = " ".join(tidied(text).split())
    if len(t) > 220:
        return "", ""
    if m := _DAILY.match(t):
        return "daily", {"day": "daily", "week": "weekly"}[m["how"].lower()]
    if (m := _LINK.search(t)) and re.search(r"\bskills?\b", t, re.I):
        return "link", m["link"]
    if (m := _ADD.match(t)) and (not m["name"] or m["name"].lower() in {p[0] for p in PICKS}):
        return "add", (m["name"] or "").lower()
    if re.search(r"\b(?:resume|cv|job|career|python|java|coding|interview|student|learn(?:ing)?)\b", t, re.I) and not re.search(r"\bgit ?hub\b", t, re.I):
        return "", ""
    return next(((k, "") for k, rx in (("skills", _SKILLS), ("eyes", _EYES), ("better", _BETTER)) if rx.search(t)), ("", ""))


def skills(have: set[str]) -> tuple[str, list[str]]:
    new = [p for p in PICKS if p[0] not in have]
    if not new:
        return "You already have the ones from GitHub that suit me. For another one, write “add the skill” with its GitHub link.", []
    text = ("These skills from GitHub suit me. They are only written instructions, so nothing is installed on your computer:\n\n" + "\n".join(f"{i}. **[{n}]({_GH}{link})**: {what}" for i, (n, link, what) in enumerate(new, 1)) +
            "\n\nThe best-known packs there, such as Superpowers, are for programmers and need programs that I do not run. A skill tells me how to do one kind of work. It does not make me see or click better: that is in my own program.")
    return text, ([f"Add the {len(new)} skills"] if len(new) == 4 else []) + [f"Add the skill {n}" for n, *_ in new]


def link_of(name: str) -> str:
    return next(_GH + p[1] for p in PICKS if p[0] == name)


def eyes(pictures: str) -> str:
    """pictures: which model looks at pictures, or nothing if none does."""
    see = f"When that is not enough, I take a picture of the page and **{pictures}** tells me what is on it, what is in the way and what to press." if pictures else "None of your models can look at pictures, so I work from the text alone. Choose one that can under Settings, AI models."
    return ("Yes, I see the pages in my own browser, the one you can watch next to the chat. I read the text of each page and a list of everything that can be pressed or filled in. " + see +
            "\n\nI do this as soon as a step fails, when a page has hardly any text to read, and when I am going in circles.\n\nWhat I can't see is the rest of your desktop: other programs and your own browser windows. For those, add a screenshot to a message, and I will tell you what is there and what to do.")


def better(db, now: float | None = None) -> tuple[str, list[str]]:
    """What went wrong lately, and what is done about it."""
    now = now or time.time()
    bad = db.all("SELECT task, status, rating FROM runs WHERE (status IN ('failed','unfinished') OR rating=-1) AND started>? ORDER BY id DESC LIMIT 3", now - 14 * 86400)
    n = db.one("SELECT count(*) n FROM lessons")["n"]
    caught = (db.one("SELECT sum(n) n FROM troubles WHERE kind='answer'") or {}).get("n") or 0
    on = db.get("improve", "daily") != "off"
    text = ("You are right to say so. This is what I do about mistakes, without being asked:\n\n"
            "- I check each answer from the web against what you wrote. If it does not fit, I look again before you see it.\n"
            "- When you write “no, I meant …” or “that is wrong”, I read your messages again and redo it.\n"
            "- What you tell me to always or never do, I keep as a lesson. You can see and delete them on the Memory page.\n"
            f"- {'When you are away, I try again what failed, and look for better models and ideas.' if on else 'When you are away, I can also try again what failed, and look for better models and ideas. That is switched off now.'}")
    if caught or n:
        text += f"\n\nSo far: {caught} answer{'s' * (caught != 1)} that did not fit, and {n} lesson{'s' * (n != 1)} from you."
    if bad:
        text += "\n\nThese went wrong lately. Press one, and I do it again:"
    else:
        text += "\n\nWhich answer was wrong? Write “no, I meant …” right under it, and I do it again."
    return text, [r["task"][:200] for r in {r["task"]: r for r in bad}.values()] + ([] if on else ["Improve yourself every day"])
