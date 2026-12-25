"""Match questions, answered from Wikipedia's pages about teams and tours."""
import datetime as dt
from urllib.parse import parse_qs

import httpx
import pytest

from errand import cricket

DAY = dt.date(2026, 12, 24)
TEAM = "| most_recent_test      = v {{cr|NZ}} at [[Hagley Oval]]; 27 November – 1 December 2026\n| most_recent_odi       = v {{cr|SL}} at [[Narendra Modi Stadium]], [[Ahmedabad]]; 19 December 2026\n| most_recent_t20i      = v {{cr|SL}} at [[Niranjan Shah Stadium]], [[Rajkot]]; 22 December 2026\n"
RUNS = "| motm = [[Axar Patel]] (Ind)\n| runs1 = [[Abhishek Sharma]] 48 (19)"
GAME = "===%s===\n{{Single-innings cricket match\n| date = %s\n| time = 19:00\n| team1 = {{cr-rt|IND}}\n| team2 = {{cr|SL}}\n| score1 = %s\n| score2 = %s\n| result = %s\n| venue = [[Niranjan Shah Stadium]], [[Rajkot]]\n| motm = %s\n| notes = \n}}\n\n"
TOUR = GAME % ("3rd ODI", "19 December 2026", "250 (49 overs)", "251/7 (48 overs)", "Sri Lanka won by 3 wickets", "[[Kusal Mendis]] (SL)") + GAME % ("1st T20I", "22 December 2026", "168/8 (20 overs)", "169/5 (16.3 overs)", "India won by 5 wickets<ref>{{cite web|url=http://x.test}}</ref>", "[[Axar Patel]] (Ind)") + GAME % ("2nd T20I", "24 December 2026", "", "", "", "") + GAME % ("3rd T20I", "27 December 2026", "", "", "", "")
TOUR = TOUR.replace("| motm = [[Axar Patel]] (Ind)", RUNS)
PAGES = {"India national cricket team": TEAM, "Sri Lankan cricket team in India in 2026–27": TOUR}


class World:
    def __init__(self, pages=PAGES):
        self.pages, self.seen = pages, []

    def __call__(self, r):
        titles = parse_qs(r.url.query.decode())["titles"][0].split("|")
        self.seen.append(titles)
        return httpx.Response(200, json={"query": {"pages": [{"title": t, "revisions": [{"slots": {"main": {"content": self.pages[t]}}}]} if t in self.pages else {"title": t, "missing": True} for t in titles]}})


async def ask(text, last=None, world=None, **k):
    q = cricket.read(text, last)
    return await cricket.answer(q, httpx.MockTransport(world or World()), DAY, **k) if q else None


async def test_the_last_match_and_the_next():
    said, page, match = await ask("who won the last india match", home="in")
    last = {"match": match}
    assert cricket.more("who was the best player", last).startswith("**Axar Patel** was the player of the match.") and cricket.more("man of the match?", last) and cricket.more("where was it played", last) == "At **Niranjan Shah Stadium, Rajkot**."
    assert "- India: Abhishek Sharma 48 (19)" in cricket.more("who was the top scorer", last) and "does not say who took" in cricket.more("who took the most wickets", last) and "- India: 168/8 (20 overs)" in cricket.more("what was the score", last)
    assert cricket.more("who is the best player in the world", last) == "" == cricket.more("write a poem", last) == cricket.more("who was the best player", None)
    assert said.startswith("**India won by 5 wickets**. That was the 1st T20I against Sri Lanka, Tuesday 22 December 2026") and "Player of the match: Axar Patel." in said and "ref" not in said
    assert "Next: the 2nd T20I against Sri Lanka, today, Thursday 24 December, at 19:00," in said and page.endswith("Sri_Lankan_cricket_team_in_India_in_2026–27")
    assert "at 19:00 local time" in (await ask("when is the next india match"))[0]
    assert "**Sri Lanka won by 3 wickets**" in (await ask("who won the last india odi"))[0] and "Wikipedia has no India result for yesterday. The last one it has: **India won" in (await ask("did india win yesterday"))[0]


async def test_a_second_question_asks_wikipedia_for_nothing():
    world, kept = World(), {}
    await ask("who won the last india match", world=world, kept=kept)
    n = len(world.seen)
    said, *_ = await ask("when is the next one", cricket.read("who won the last india match"), world=world, kept=kept)
    assert said.startswith("The next India match is the **2nd T20I") and len(world.seen) == n == 2


async def test_unclear_things_are_left_to_the_browser():
    later = TEAM.replace("{{cr|SL}} at [[Niranjan Shah Stadium]], [[Rajkot]]; 22 December", "{{cr|SL}} at [[Pune]]; 22 December").replace("19 December 2026", "19 December 2026")
    assert await ask("who won the last india match", world=World({"India national cricket team": later})) is None  # no page about the tour
    assert await ask("who won the last india match", world=World({**PAGES, "Sri Lankan cricket team in India in 2026–27": GAME % ("1st ODI", "13 December 2026", "1", "2", "India won", "")})) is None  # the team's page knows of a later match
    with pytest.raises(httpx.HTTPStatusError):
        await cricket.answer(cricket.read("who won the last india match"), httpx.MockTransport(lambda r: httpx.Response(429, headers={"retry-after": "45"})), DAY)
    cricket._shut = 0.0


@pytest.mark.parametrize("text", ["who won the last match", "india movie result", "who won the 2011 world cup", "did england win the football match", "who won the india women match", "book tickets for the next india match", "who will win the next india match", "when is the next match of my son", "india election result", "how is the weather in india today", "who won the war between india and pakistan", "what is the score of my test", "remind me when the next india match is on"])
def test_other_questions(text):
    assert cricket.read(text) is None


@pytest.mark.parametrize("text,do,team,other,form", [("ind vs aus last odi result", "last", "India", "Australia", "ODI"), ("did pakistan win the last test?", "last", "Pakistan", "", "Test"), ("when does india play next", "next", "India", "", ""), ("latest west indies cricket match score", "last", "West Indies", "", ""), ("who won yesterday's india match", "last", "India", "", ""), ("when is sri lanka's next t20", "next", "Sri Lanka", "", "T20I")])
def test_what_is_asked(text, do, team, other, form):
    q = cricket.read(text)
    assert (q["do"], q["team"], q["other"], q["form"]) == (do, team, other, form)


def test_days_of_a_match():
    assert cricket._days("27 November – 1 December 2026") == (dt.date(2026, 11, 27), dt.date(2026, 12, 1)) and cricket._days("17–21 December 2026")[0].day == 17
    assert cricket._days("30 December 2026 – 3 January 2027")[0] == dt.date(2026, 12, 30) and cricket._days("{{Start date|2026|12|24|df=y}}")[1] == DAY and cricket._days("soon") is None
