"""Facts from Wikidata: read by the program, and left to the browser when they are not clear."""
import asyncio
import datetime as dt
import time

import httpx
import pytest

from errand import facts
from errand.core import Core

DAY = dt.date(2026, 12, 24)


@pytest.mark.parametrize("text,kind,x", [("what is the population of canberra", "population", "canberra"), ("how many people live in india?", "population", "india"), ("Hyderabad's population", "population", "Hyderabad"), ("area of telangana", "area", "telangana"), ("how tall is the Eiffel Tower", "height", "Eiffel Tower"), ("height of mount everest", "height", "mount everest"),
                                         ("how long is the godavari river", "length", "godavari river"), ("how old is virat kohli", "age", "virat kohli"), ("when was APJ Abdul Kalam born", "born", "APJ Abdul Kalam"), ("when did steve jobs die", "died", "steve jobs"), ("who is the president of india", "state", "india"), ("who's the current prime minister of the uk", "govern", "uk"), ("cm of telangana", "govern", "telangana")])
def test_read(text, kind, x):
    q = facts.read(text)
    assert q and (q["kind"], q["x"]) == (kind, x)


@pytest.mark.parametrize("text", ["how old is my mom", "how old are you", "how old is he", "how big is it", "how tall am i", "how long is the movie", "population of my village", "area of a circle", "how old is the universe", "who is the president of our club", "how big is the iphone 17 screen", "average height of indian men", "how long is a football match", "population of india vs china", "why is the population of india so high", "how old is ravi and what is his job", "how tall is the tallest building in a city", "write about the population of india"])
def test_something_else(text):
    assert facts.read(text) is None


def test_going_on():
    last = {"kind": "population", "x": "canberra", "job": ""}
    assert facts.read("and its area?", last)["kind"] == "area" and facts.read("what about sydney", last) == {"kind": "population", "x": "sydney", "job": ""}
    office = {"kind": "govern", "x": "india", "job": "prime minister", "who": "Dev Nair"}
    assert facts.read("how old is he", office) == {"kind": "age", "x": "Dev Nair", "job": ""} and facts.read("when was she born", office)["kind"] == "born" and facts.read("how tall is he", {"kind": "age", "x": "virat kohli", "job": ""})["x"] == "virat kohli"
    assert "who" not in facts.read("and nepal", office) and facts.read("how old is he", last) is None
    assert facts.read("and its area?") is None and facts.read("what about sydney") is None and facts.read("thanks", last) is None and facts.read("and why is that", last) is None


def claim(v, rank="normal", **at):
    return {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {"value": v}}, "qualifiers": {p: [{"datavalue": {"value": {"time": t}}}] for p, t in at.items()}}


amount = lambda n, unit="1": {"amount": f"+{n}", "unit": unit if unit == "1" else "http://www.wikidata.org/entity/" + unit}
day = lambda t: {"time": f"+{t}T00:00:00Z"}
item = lambda i, name, links, what="", **c: {"id": i, "labels": {"en": {"value": name}}, "descriptions": {"en": {"value": what}}, "sitelinks": {str(n): {} for n in range(links)}, "claims": c}
WORLD = {e["id"]: e for e in [
    item("Q1", "Canberra", 200, "capital city of Australia", P1082=[claim(amount(381488), "preferred", P585="+2014-00-00T00:00:00Z"), claim(amount(473855), P585="+2024-06-00T00:00:00Z")], P2046=[claim(amount(814.2, "Q712226"))]),
    item("Q2", "Canberra", 15, "electoral division", P2046=[claim(amount(312, "Q712226"))]),
    item("Q3", "Hyderabad", 150, "city in India", P1082=[claim(amount(6809970), P585="+2023-00-00T00:00:00Z")]), item("Q4", "Hyderabad", 110, "city in Pakistan", P1082=[claim(amount(1921275), P585="+2023-00-00T00:00:00Z")]),
    item("Q5", "Oldtown", 90, "town", P1082=[claim(amount(1000), P585="+2011-00-00T00:00:00Z")]),
    item("Q6", "Mount Everest", 190, "mountain", P2044=[claim(amount(8844, "Q11573"), P585="+2005-00-00T00:00:00Z"), claim(amount(8848.86, "Q11573"), "preferred")]),
    item("Q7", "Virat Kohli", 80, "cricketer", P569=[claim(day("1988-11-05"))], P2048=[claim(amount(175, "Q174728"))]), item("Q8", "Ravi", 3, "a person", P569=[claim(day("1990-01-01"))]),
    item("Q9", "India", 330, "country", P35=[claim({"id": "Q20"}, P580="+2022-07-25T00:00:00Z"), claim({"id": "Q21"}, P580="+2017-07-25T00:00:00Z", P582="+2022-07-25T00:00:00Z")], P6=[claim({"id": "Q21"}, "preferred", P580="+2014-05-26T00:00:00Z")]),
    item("Q10", "Usland", 300, "country", P35=[claim({"id": "Q20"})], P6=[claim({"id": "Q20"})]), item("Q11", "Twoland", 300, "country", P35=[claim({"id": "Q20"}), claim({"id": "Q21"})]),
    item("Q12", "Steve Jobs", 200, "businessman", P569=[claim(day("1955-02-24"))], P570=[claim(day("2011-10-05"))]),
    item("Q20", "Asha Rao", 50), item("Q21", "Dev Nair", 50)]}


def world(req: httpx.Request) -> httpx.Response:
    p = req.url.params
    world.seen.append(str(req.url))
    if req.url.host != "www.wikidata.org":
        return httpx.Response(404)
    if p["action"] == "wbsearchentities":
        return httpx.Response(200, json={"search": [{"id": i, "label": e["labels"]["en"]["value"]} for i, e in WORLD.items() if e["labels"]["en"]["value"].lower().startswith(p["search"].lower())]})
    return httpx.Response(200, json={"entities": {i: WORLD[i] for i in p["ids"].split("|")}})


async def say(text, last=None):
    world.seen = []
    got = await facts.answer(facts.read(text, last), httpx.MockTransport(world), "in", DAY)
    return got[0] if got else None


async def test_answers():
    assert "**473,855** people (June 2024)" in await say("population of canberra") and len(world.seen) == 2
    assert "**814 km²**" in await say("area of canberra")
    assert "**8,849 metres**" in await say("height of mount everest")  # the preferred measure, not the last one
    assert await say("how old is virat kohli") == "**Virat Kohli** is **38 years old**, born on 5 November 1988." and "born **on 5 November 1988** and is 38" in await say("when was virat kohli born")
    assert "**1.75 metres** tall (5 feet 9 inches)" in await say("how tall is virat kohli")
    assert await say("who is the president of india") == "The president of India is **Asha Rao**, since 25 July 2022."
    assert "**Dev Nair**" in await say("pm of india")
    assert "at the age of **56**" in await say("how old was steve jobs") and "**5 October 2011**" in await say("when did steve jobs die")


async def test_what_is_not_clear_is_left_to_the_browser():
    for text in ("population of hyderabad", "population of oldtown", "how old is ravi", "prime minister of usland", "president of twoland", "population of nowhere"):
        assert await say(text) is None, text


async def test_a_pause_is_kept(monkeypatch):
    monkeypatch.setattr(facts, "_shut", 0.0)
    with pytest.raises(httpx.HTTPStatusError):
        await facts.answer(facts.read("population of canberra"), httpx.MockTransport(lambda r: httpx.Response(429, headers={"retry-after": "45"})))
    assert 40 < facts._shut - time.time() < 50
    with pytest.raises(httpx.HTTPError, match="pause"):  # nothing is sent
        await facts.answer(facts.read("population of canberra"))


async def test_nothing_is_asked_for_twice(monkeypatch):
    world.seen, kept, net = [], {}, httpx.MockTransport(world)
    ask = lambda text, last=None: facts.answer(facts.read(text, last), net, "in", DAY, kept)
    said = await ask("who is the president of india")
    n = len(world.seen)
    assert n == 3 and said[2] == {"who": "Asha Rao", "id": "Q20"}
    await ask("pm of india")
    assert len(world.seen) == n + 1  # only the name of the other one
    q = facts.read("how old is she", {"kind": "state", "x": "india", "job": "president", **said[2]})
    assert q["id"] == "Q20" and await facts.answer(q, net, "in", DAY, kept) is None and len(world.seen) == n + 1
    monkeypatch.setattr(facts.time, "time", lambda at=time.time(): at + 7 * 3600)
    await ask("pm of india")
    assert len(world.seen) == n + 4


async def test_in_the_chat(tmp_path):
    world.seen = []
    c = Core(tmp_path, transport=httpx.MockTransport(world))
    try:
        chat = c.send(None, "what is the population of canberra")
        await asyncio.wait_for(c.turns[chat], 20)
        c.send(chat, "and its area")
        await asyncio.wait_for(c.turns[chat], 20)
        a, b = [m for m in c.messages(chat) if m["role"] == "assistant"]
        assert "473,855" in a["content"] and a["meta"]["source"]["url"].endswith("/Q1") and "ikidata" not in a["content"] and "814 km²" in b["content"]
        assert all("wikidata.org" in u and "what" not in u for u in world.seen)
    finally:
        await c.close() if hasattr(c, "close") else None
