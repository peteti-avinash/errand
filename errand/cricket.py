"""Match questions about national cricket teams, answered from Wikipedia: "who won the last india match", "when is the next india match". The search engines are often shut, and the score websites refuse every program."""
import datetime as dt
import re
import time

import httpx

from .facts import WHO

URL = "https://en.wikipedia.org/w/api.php"
KEEP = 600  # seconds that a page is kept, so that a second question asks Wikipedia for nothing
_shut = 0.0  # until then Wikipedia wants to be left alone
_TEAMS = {"India": ("Indian", "ind", "IND"), "Australia": ("Australian", "aus", "AUS"), "England": ("English", "eng", "ENG"), "Pakistan": ("Pakistani", "pak", "PAK"), "Sri Lanka": ("Sri Lankan", "sl|srilanka", "SL"), "Bangladesh": ("Bangladeshi", "ban|bd", "BAN"), "New Zealand": ("New Zealand", "nz|newzealand|kiwis", "NZ"),
          "South Africa": ("South African", "sa|southafrica|proteas", "SA"), "West Indies": ("West Indian", "wi|windies|westindies", "WI"), "Afghanistan": ("Afghan", "afg", "AFG"), "Zimbabwe": ("Zimbabwean", "zim", "ZIM"), "Ireland": ("Irish", "ire", "IRE")}
_PAGE = {t: f"{t} national cricket team" for t in _TEAMS} | {"England": "England cricket team", "West Indies": "West Indies cricket team"}
_SURE = {"India", "Pakistan", "Sri Lanka", "Bangladesh", "Afghanistan", "West Indies"}  # an England match may be football
_BY = {w: t for t, (_, more, code) in _TEAMS.items() for w in (t.lower(), code.lower(), *more.split("|"))}
_T = r"(?:" + "|".join(sorted(map(re.escape, _BY), key=len, reverse=True)) + r")"
_NOT = re.compile(r"\b(?:women['’]?s?|girls|u-?19|under[- ]19|hockey|football|soccer|rugby|kabaddi|tennis|badminton|chess|olympics?|ipl|wpl|ranji|world cup|asia cup|champions trophy|final|first|19\d\d|20\d\d|why|how many|how often|highest|record|squad|tickets?|book|buy|watch|where can|live|stream\w*|highlights|predict\w*|will|might|should|toss|captain|movie|film|war|election|remind)\b", re.I)
_LAST = re.compile(r"\b(?:who won|who (?:has )?win|did .{2,30} (?:win|lose|beat)|(?:result|score|outcome|winner)s?\b|has .{2,30} won|how did .{2,30} do)\b", re.I)
_NEXT = re.compile(r"\b(?:when|which day|what (?:day|time|date)|whom?|at what time|next|upcoming)\b.*\b(?:next|upcoming|play(?:ing)?|match|game)\b", re.I)
_AFTER = re.compile(r"^\W*(?:and\s+|ok\s+)?(?:when(?:['’]?s| is)?\s+)?(?:the\s+)?(?:next|upcoming)(?:\s+(?:one|match|game))?\W*$", re.I)
_MORE = [("best", r"best player|(?:player|man|woman) of the match|\bmotm\b|\bmom\b"), ("runs", r"(?:top|highest|best|leading) (?:run )?(?:scorer|score|batter|batsman|batsmen)|(?:most|highest) runs|who scored(?: the most| more)?\W*$|best batting"), ("wickets", r"(?:most|top|highest) wickets?|(?:best|top) bowl\w*|who took (?:the )?(?:most )?wickets"),
         ("venue", r"^\W*(?:and\s+)?(?:where|which (?:ground|stadium|city|place))\b(?:.*\b(?:it|match|played|game|held)\b)?"), ("toss", r"\btoss\b"), ("scores", r"(?:what (?:was|were|is)|tell me|show me)?\s*(?:the\s+)?(?:final\s+)?scores?(?:card)?\W*$|how many runs did they"), ("day", r"^\W*(?:and\s+)?(?:when was (?:it|that|the match)|which day was (?:it|that))\W*$")]
_MONTHS = "January February March April May June July August September October November December".split()


def read(text: str, last: dict | None = None) -> dict | None:
    """What is asked, or None. last: the question before, for "when is the next one"."""
    t = " ".join(text.split())
    if last and _AFTER.match(t):
        return {**last, "do": "next", "day": ""}
    if len(t) > 110 or _NOT.search(t):
        return None
    teams = list(dict.fromkeys(_BY[w.lower()] for w in re.findall(rf"\b{_T}\b", re.sub(r"\bsri lanka['’]?s?\b", "srilanka", t, flags=re.I), re.I)))
    form = "T20I" if re.search(r"\bt-?20i?s?\b|\btwenty ?20\b", t, re.I) else "ODI" if re.search(r"\bodis?\b|\bone[- ]day", t, re.I) else "Test" if re.search(r"\btests?\b", t, re.I) else ""
    game = bool(form or re.search(r"\bcricket\b", t, re.I))
    if not teams or len(teams) > 2 or not (game or set(teams) & _SURE) or not (game or len(teams) == 2 or re.search(r"\b(?:match|game|series|won|win|lose|play\w*)\b", t, re.I)):
        return None
    day = "yesterday" if re.search(r"\byesterday|\blast night", t, re.I) else "today" if re.search(r"\btoday|\btonight", t, re.I) else ""
    do = "next" if _NEXT.search(t) and not re.search(r"\b(?:last|latest|previous|yesterday|won|result|score)\b", t, re.I) else "last" if _LAST.search(t) or re.search(r"\b(?:last|latest|previous|recent|yesterday['’]?s?)\b.*\b(?:match|game|odi|t20i?|test)\b", t, re.I) and len(t.split()) < 10 else ""
    return {"do": do, "team": teams[0], "other": teams[1] if len(teams) > 1 else "", "form": form, "day": day} if do else None


def more(text: str, last: dict | None) -> str:
    """"Who was the best player?" about the match that was just told. A model had made up his runs."""
    t = " ".join(text.split())
    m = (last or {}).get("match")
    if not m or len(t) > 70 or re.search(rf"\b{_T}\b.*\b{_T}\b|\b(?:ever|history|career|all[- ]time|world|series|ipl)\b", t, re.I):
        return ""
    ask = next((k for k, rx in _MORE if re.search(rx, t, re.I)), "")
    if not ask:
        return ""
    a, b = m["teams"]
    two = lambda k, what: "\n".join(f"- {t}: {x}" for t, x in zip((a, b) if k == "runs" else (b, a), (m[k + "1"], m[k + "2"])) if x) or f"Wikipedia does not say {what}."
    said = {"best": lambda: f"**{m['best']}** was the player of the match." if m["best"] else "Wikipedia does not name a player of the match.", "runs": lambda: two("runs", "who scored the most runs"), "wickets": lambda: two("wickets", "who took the most wickets"), "venue": lambda: f"At **{m['venue']}**." if m["venue"] else "Wikipedia does not say where.",
            "toss": lambda: f"{m['toss'].rstrip('.')}." if m["toss"] else "Wikipedia does not say who won the toss.", "scores": lambda: "\n".join(f"- {t}: {s}" for t, s in zip((a, b), m["scores"]) if s) or "The scores are not on the page that I read.", "day": lambda: f"On **{m['on']}**."}[ask]()
    return said + ("" if ask in ("venue", "day") else f"\n\nThat is the {m['name']}, {a} against {b}.")


def _clean(s: str, most: int = 120) -> str:
    s = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{(?:cr|cr-rt|crw|flagicon)\|([A-Z]+)[^}]*\}\}", lambda m: _BY.get(m[1].lower(), m[1]), s)
    s = re.sub(r"\{\{(?:nowrap|small|nobr)\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|\[?https?://\S+[^\]]*\]?|<[^>]+>|'{2,}|[`*_|]", " ", s).replace("&nbsp;", " ")
    return " ".join(s.split())[:most].strip()


def _days(s: str) -> tuple[dt.date, dt.date] | None:
    """The first and the last day of a match: "27 November – 1 December 2026", "17–21 December 2026", {{Start date|2026|12|24}}."""
    if m := re.search(r"\{\{\s*start[ -]date[^|}]*\|(?:df=\w+\|)?(\d{4})\|(\d{1,2})\|(\d{1,2})", s, re.I):
        d = dt.date(int(m[1]), int(m[2]), int(m[3]))
        return d, d
    mon = "|".join(_MONTHS)
    if not (m := re.search(rf"(?:(\d{{1,2}})(?:\s+({mon}))?(?:\s+(\d{{4}}))?\s*(?:–|—|-|&ndash;|to)\s*)?(\d{{1,2}})\s+({mon})\s+(\d{{4}})", s)):
        return None
    end = dt.date(int(m[6]), _MONTHS.index(m[5]) + 1, int(m[4]))
    return (dt.date(int(m[3] or m[6]) - (not m[3] and bool(m[2]) and _MONTHS.index(m[2]) > _MONTHS.index(m[5])), _MONTHS.index(m[2] or m[5]) + 1, int(m[1])) if m[1] else end), end


def matches(page: str, wikitext: str) -> list[dict]:
    """Every match that a page about a tour lists."""
    out, head = [], ""
    for m in re.finditer(r"^=+\s*(?P<h>[^=\n]+?)\s*=+\s*$|\{\{\s*(?:single|two|limited)[ -](?:innings|overs)[ -](?:cricket )?match\s*\n(?P<b>.*?)\n\}\}", wikitext, re.I | re.M | re.S):
        if m["h"]:
            head = _clean(m["h"], 40)
            continue
        f = {k.strip().lower(): v.strip() for k, v in re.findall(r"^\s*\|\s*([\w -]+?)\s*=[ \t]*(.*?)(?=\n\s*\||\Z)", m["b"], re.M | re.S)}
        days = _days(f.get("date", ""))
        teams = [_clean(f.get("team1", ""), 30), _clean(f.get("team2", ""), 30)]
        form = next((x for x in ("T20I", "ODI", "Test") if re.search(rf"\b{x}\b", head, re.I)), "")
        if days and form and all(t in _TEAMS for t in teams):
            out.append({"name": head, "form": form, "from": days[0], "to": days[1], "teams": teams, "scores": [_clean(f.get("score1", ""), 40), _clean(f.get("score2", ""), 40)], "result": _clean(f.get("result", "")).rstrip("."), "venue": _clean(f.get("venue", ""), 90), "time": (re.match(r"\d{1,2}:\d\d", f.get("time", "")) or [""])[0], "best": re.sub(r"\s*\([A-Z][A-Za-z]{1,3}\)", "", _clean(f.get("motm", ""), 60)), "page": page, "toss": _clean(f.get("toss", "")), **{k: _clean(re.sub(r"<br\s*/?>", ", ", f.get(k, "")), 90) for k in ("runs1", "runs2", "wickets1", "wickets2")}})
    return out


def _tours(a: str, b: str, today: dt.date, years: int) -> list[str]:
    seasons = [s for y in range(today.year, today.year - years, -1) for s in (f"{y}–{(y + 1) % 100:02d}", str(y))] + [f"{today.year - years}–{(today.year - years + 1) % 100:02d}"]
    return [f"{_TEAMS[x][0]} cricket team in {'the ' if y == 'West Indies' else ''}{y} in {s}" for s in seasons for x, y in ((a, b), (b, a))]


def _day(d: dt.date, today: dt.date) -> str:
    near = {0: "today", 1: "tomorrow", -1: "yesterday"}.get((d - today).days)
    return f"{near}, {d:%A} {d.day} {d:%B}" if near else f"{d:%A} {d.day} {d:%B} {d.year}"


def _line(m: dict, today: dt.date, team: str, home: str = "") -> str:
    other = next(t for t in m["teams"] if t != team)
    there = "" if home == "in" and " in India in " in m["page"] else " local time"
    when = _day(m["from"], today) if m["from"] == m["to"] else f"{m['from'].day} {m['from']:%B} to {m['to'].day} {m['to']:%B} {m['to'].year}"
    return f"{m['name']} against {other}, {when}" + (f", at {m['time']}{there}" if m["time"] and not m["result"] else "") + (f", {m['venue']}" if m["venue"] else "")


def say(q: dict, rows: list[dict], today: dt.date, home: str = "") -> tuple[str, dict | None]:
    team = q["team"]
    rows = sorted((m for m in rows if team in m["teams"] and (not q["other"] or q["other"] in m["teams"]) and (not q["form"] or m["form"] == q["form"])), key=lambda m: (m["from"], m["to"]))
    done = [m for m in rows if m["result"] and m["from"] <= today]
    to_come = [m for m in rows if not m["result"] and m["to"] >= today]
    if q["do"] == "next":
        return (f"The next {team} match is the **{_line(to_come[0], today, team, home)}**.", to_come[0]) if to_come else ("", None)
    if not done:
        return "", None
    m = done[-1]
    late = [x for x in rows if not x["result"] and m["to"] < x["to"] < today]  # played, but not written down there yet
    wanted = {"yesterday": today - dt.timedelta(days=1), "today": today}.get(q["day"])
    first = "" if not wanted or m["from"] <= wanted <= m["to"] else f"Wikipedia has no {team} result for {q['day']}" + (" yet. " if any(x["from"] <= wanted <= x["to"] for x in rows) else ". ") + "The last one it has: "
    scores = "; ".join(f"{t} {s}" for t, s in zip(m["teams"], m["scores"]) if s)
    out = f"{first}**{m['result']}**. That was the {_line(m, today, team, home)}." + (f"\n\n{scores}." if scores else "") + (f" Player of the match: {m['best']}." if m["best"] else "")
    if late:
        out += f"\n\nA later match, the {_line(late[-1], today, team, home)}, has no result on Wikipedia yet."
    return out + (f"\n\nNext: the {_line(to_come[0], today, team, home)}." if to_come else ""), m


async def answer(q: dict, transport=None, today: dt.date | None = None, home: str = "", kept: dict | None = None) -> tuple[str, str, dict] | None:
    """(what to say, the page it is from, the match), or None if Wikipedia does not make it clear. kept: the pages of the last minutes."""
    today, kept = today or dt.date.today(), {} if kept is None else kept
    for k in [k for k, (at, _) in kept.items() if time.time() - at > KEEP]:
        kept.pop(k)
    async with httpx.AsyncClient(timeout=6, transport=transport, headers=WHO) as c:
        async def pages(titles: list[str], **p) -> dict[str, str]:
            global _shut
            key = "|".join(titles)
            if key in kept:
                return kept[key][1]
            if time.time() < _shut and not transport:
                raise httpx.HTTPError("asked for a pause")
            r = await c.get(URL, params={"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "format": "json", "formatversion": 2, "titles": "|".join(titles), **p})
            if r.status_code in (403, 429, 503):
                wait = r.headers.get("retry-after", "")
                _shut = time.time() + min(max(int(wait) if wait.isdigit() else 60, 30), 3600)
            r.raise_for_status()
            got = {x["title"]: x["revisions"][0]["slots"]["main"]["content"] for x in r.json()["query"]["pages"] if x.get("revisions")}
            kept[key] = (time.time(), got)
            return got
        head = "".join((await pages([_PAGE[q["team"]]], rvsection=0)).values())
        recent = []
        for f in re.finditer(r"most[_ ]recent[_ ](test|odi|t20i)\s*=(.*)", head, re.I):
            days, vs = _days(f[2]), re.search(r"\{\{cr\|([A-Z0-9]+)", f[2])
            if days and vs:
                recent.append((days[1], {"test": "Test", "odi": "ODI", "t20i": "T20I"}[f[1].lower()], _BY.get(vs[1].lower(), "")))
        if not recent:
            return None
        aim = max((r for r in recent if (not q["form"] or r[1] == q["form"]) and (not q["other"] or r[2] == q["other"])), default=None)
        others = [q["other"]] if q["other"] else list(dict.fromkeys(r[2] for r in sorted(recent, reverse=True) if r[2]))
        if not others or q["do"] == "last" and not q["other"] and not (aim and aim[2]):
            return None
        titles = [t for o in others for t in _tours(q["team"], o, today, 1 if not q["other"] or aim else 3)]
        found = await pages(titles[:50])
    rows = [m for page, text in found.items() for m in matches(page, text)]
    said, one = say(q, rows, today, home)
    if not said:
        return None
    if q["do"] == "last" and aim:  # the team's own page knows a later match than the pages about the tours: then this is not the last one
        played = max(m["to"] for m in rows if m["result"] and q["team"] in m["teams"] and (not q["form"] or m["form"] == q["form"]) and (not q["other"] or q["other"] in m["teams"]))
        if played < aim[0] < today - dt.timedelta(days=1):
            return None
    if q["other"] and not aim:
        said += "\n\nThis is from the pages about tours. A match between the two in a World Cup or another tournament is not counted here."
    return said, "https://en.wikipedia.org/wiki/" + one["page"].replace(" ", "_"), {**{k: v for k, v in one.items() if k not in ("from", "to")}, "on": f"{one['from']:%A} {one['from'].day} {one['from']:%B} {one['from'].year}"}
