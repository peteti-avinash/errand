"""Skills: written know-how for a kind of task, in the open SKILL.md format. A skill is only text for the model. It cannot run code, and it cannot change what needs permission."""
import re
import shutil
from pathlib import Path
from urllib.parse import quote

import httpx

BUILT_IN = Path(__file__).parent / "skills"
MAX_TEXT, SHOWN = 20000, 3500


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]


def parse(text: str, fallback: str = "") -> dict:
    """Reads a SKILL.md: a few lines about it between --- marks, then the instructions."""
    m = re.match(r"\s*---\s*\n(.*?)\n---\s*\n?(.*)", text, re.S)
    head, body = (m[1], m[2]) if m else ("", text)
    info: dict[str, str] = {}
    key = ""
    for ln in head.splitlines():
        if k := re.match(r"([A-Za-z][\w-]*):\s*(.*)$", ln):
            key = k[1].lower()
            info[key] = "" if k[2].strip() in (">", "|", ">-", "|-") else k[2].strip().strip("\"'")
        elif key and ln.startswith((" ", "\t")):  # a value that goes on over several lines
            info[key] = (info[key] + " " + ln.strip()).strip()
    name = slug(info.get("name") or fallback)
    if not name or len(body.strip()) < 10:
        raise ValueError("That is not a skill: it needs a name and instructions.")
    if len(text) > MAX_TEXT * 3:
        raise ValueError("That skill is too long.")
    return {"name": name, "description": re.sub(r"\s+", " ", info.get("description", ""))[:400], "when": re.sub(r"\s+", " ", info.get("when", ""))[:400],
            "web": {"yes": True, "true": True, "no": False, "false": False}.get(info.get("web", "").lower()), "body": body.strip()[:MAX_TEXT]}


# Words that are in almost every message. A skill that is started by these alone would take over the whole chat.
COMMON = set("a an and are ask best but can check could do find for from get give go have help how i in is it like look make me my need new no not of ok on one open or play please read say search see show so some "
             "tell that the then there this to today up use want was what when where which who why will with write yes you your".split())


class Skills:
    def __init__(self, db, home: Path):
        self.db, self.mine = db, home / "skills"
        self.found: list[dict] = []  # what the last look at a link brought, not added yet

    def all(self) -> list[dict]:
        off, out = set(self.db.get("skills_off", [])), {}
        for folder, own in ((BUILT_IN, False), (self.mine, True)):
            for f in sorted(folder.glob("*/SKILL.md")) if folder.is_dir() else []:
                try:
                    s = parse(f.read_text(encoding="utf-8"), f.parent.name)
                except (OSError, ValueError):
                    continue
                out[s["name"]] = {**s, "own": own, "on": s["name"] not in off}
        return sorted(out.values(), key=lambda s: (not s["own"], s["name"]))

    def pick(self, text: str) -> tuple[dict | None, str]:
        """The skill for this message: named with /its-name, or because the message uses its words. Also the message without the name."""
        have = [s for s in self.all() if s["on"]]
        if m := re.match(r"\s*/([a-z0-9-]+)\b\s*(.*)", text, re.S | re.I):
            s = next((s for s in have if s["name"] == m[1].lower()), None)
            return s, (m[2].strip() or f"Do this on the page that is open: {s['description']}") if s else text
        if re.match(r"\W*(?:please\s+)?(?:remember|remind|translate|note|save|correct|rewrite)\b", text, re.I):
            return None, text  # about these words themselves, not an order to go and do it
        if re.match(r"\W*(?:please\s+)?(?:write|draft|reply|compose)\b", text, re.I) or re.search(r"\b(?:caption|poem|essay|story|speech|letter|joke|song|quote)s? (?:for|about|on|of)\b", text, re.I):
            have = [s for s in have if s["web"] is not True]
        if re.match(r"\W*(?:(?:my|our|he|she|they|it|you)\b|(?:i|we)\b(?!\s+(?:\w+\s+)?(?:want|need|wanna|would|have to|must|should)\b)|(?:is it|was|were|did|does|why|should i|what (?:should|did|does|do) \w+)\b"
                    r"|(?:the|that|this)\b.*\b(?:was|were|is|are|had|made|makes)\b|what (?:is|are) (?:an?|the meaning)\b)|.*\b(?:means?|meaning)\b", text, re.I):
            return None, text  # tells or asks something in which these words only happen to occur
        pasted = re.search(r"\b(?:this|it|page|text)\b[^:\n]{0,30}(?::\s*|\n\s*)(?!\s*(?:https?:|www\.|[\w-]+\.[a-z]{2,}\b))\S.{24,}", text, re.I | re.S)
        if pasted and re.match(r"\W*(?:please\s+|can you\s+)*(?:summar|explain|analy)", text, re.I):
            return None, text  # the text to work on is in the message
        low, best = " " + re.sub(r"[^\w']+", " ", text.lower().replace("’", "'")) + " ", (0, None)
        for s in have:
            for w in [*s["when"].split(","), *([s["name"].replace("-", " ")] if "-" in s["name"] else [])]:
                w = " ".join(re.sub(r"[^\w']+", " ", w.lower()).split())
                if len(w) > 3 and not set(w.split()) <= COMMON and f" {w} " in low and len(w) > best[0]:
                    best = (len(w), s)
        return best[1], text

    def set_on(self, name: str, on: bool) -> None:
        off = set(self.db.get("skills_off", []))
        self.db.set("skills_off", sorted(off - {name} if on else off | {name}))

    def save(self, text: str) -> str:
        s = parse(text)
        d = self.mine / s["name"]
        d.mkdir(parents=True, exist_ok=True)
        head = "\n".join(f"{k}: {v}" for k, v in (("name", s["name"]), ("description", s["description"]), ("when", s["when"]), ("web", {True: "yes", False: "no"}.get(s["web"], ""))) if v)
        (d / "SKILL.md").write_text(f"---\n{head}\n---\n{s['body']}\n", encoding="utf-8")
        self.set_on(s["name"], True)
        return s["name"]

    def delete(self, name: str) -> None:
        d = self.mine / slug(name)
        if not slug(name) or not (d / "SKILL.md").is_file():
            raise ValueError("Built-in skills can be switched off, but not deleted.")
        shutil.rmtree(d)

    async def look(self, link: str, transport=None) -> list[dict]:
        """Reads the skills behind a GitHub link: one skill, or a plugin with several. Nothing is added yet, so the user can read them first."""
        m = re.match(r"(?:https://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?:/(?:tree|blob)/([^/\s]+)(?:/([^\s?#]*))?)?/?(?:[?#].*)?$", link.strip())
        if not m:
            raise ValueError("Paste a GitHub link, such as https://github.com/name/skills.")
        owner, repo, branch, path = m[1], m[2], m[3], re.sub(r"/?SKILL\.md$", "", m[4] or "")
        try:
            async with httpx.AsyncClient(timeout=20, transport=transport, headers={"User-Agent": "errand"}) as c:
                r = await c.get(f"https://api.github.com/repos/{owner}/{repo}/git/trees/{quote(branch or 'HEAD')}?recursive=1")
                if r.status_code != 200:
                    raise ValueError("That GitHub page was not found, or GitHub wants me to wait a while." if r.status_code in (403, 404, 429) else f"GitHub answered with an error ({r.status_code}).")
                files = [t["path"] for t in r.json().get("tree", []) if t.get("type") == "blob"]
                spots = [f for f in files if f.endswith("SKILL.md") and (not path or f.startswith(path + "/")) and not f.startswith(".")][:40]
                self.found = []
                for f in spots:
                    t = await c.get(f"https://raw.githubusercontent.com/{owner}/{repo}/{quote(branch or 'HEAD')}/{quote(f)}")
                    folder = f.rsplit("/", 1)[0] if "/" in f else ""
                    try:
                        s = parse(t.text, folder.rsplit("/", 1)[-1] or repo)
                    except ValueError:
                        continue
                    code = any(x.startswith(folder + "/") and re.search(r"\.(py|js|ts|sh|mjs|rb|ps1)$", x) for x in files) if folder else False
                    self.found.append({**s, "text": t.text, "code": code, "from": f"{owner}/{repo}"})
        except httpx.HTTPError as e:
            raise ValueError("GitHub could not be reached.") from e
        if not self.found:
            raise ValueError("There are no skills behind this link.")
        return [{k: v for k, v in s.items() if k != "text"} for s in self.found]

    def add(self, names: list[str]) -> list[str]:
        def named(s: dict) -> str:  # many skills take their name from the folder
            if not s["text"].lstrip().startswith("---"):
                return f"---\nname: {s['name']}\n---\n{s['text']}"
            head = re.match(r"\s*---\s*\n(.*?)\n---", s["text"], re.S)
            return s["text"] if head and re.search(r"^name:\s*\S", head[1], re.M | re.I) else re.sub(r"^\s*---\s*\n", f"---\nname: {s['name']}\n", s["text"], count=1)
        return [self.save(named(s)) for s in self.found if s["name"] in names]


def shown(s: dict | None) -> str:
    return s["body"][:SHOWN] if s else ""
