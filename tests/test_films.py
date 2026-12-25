"""New films from Wikipedia's dated lists. The page here is a small copy of how those lists are built."""
import asyncio
import datetime as dt

import httpx
import pytest

from errand import films
from errand.core import Core

DAY = dt.date(2026, 12, 24)  # a Thursday


@pytest.mark.parametrize("text, langs, a, b", [
    ("movies releasing this week in telugu", ["Telugu"], "2026-12-21", "2026-12-27"), ("telugu movies releasing next week", ["Telugu"], "2026-12-28", "2027-01-03"), ("upcoming hindi movies", ["Hindi"], "2026-12-24", "2027-01-23"), ("which films are releasing on friday", ["Telugu", "Hindi"], "2026-12-25", "2026-12-25"),
    ("hollywood movies in january", ["American"], "2027-01-01", "2027-01-31"), ("tamil movies releasing on 25 december", ["Tamil"], "2026-12-25", "2026-12-25"), ("bollywood films this month", ["Hindi"], "2026-12-01", "2026-12-31"), ("new telugu movies", ["Telugu"], "2026-12-11", "2026-12-30"),
])
def test_what_is_asked(text, langs, a, b):
    q = films.read(text, None, "in", DAY)
    assert (q["langs"], q["a"], q["b"]) == (langs, a, b)


@pytest.mark.parametrize("text", ["new movies on netflix this week", "prabhas upcoming movies", "best telugu movies", "telugu movies download", "latest movie of ram charan", "i saw a film on friday", "what movies did i watch this month", "good movie for tonight", "when is dada releasing", "film festival in january", "this week"])
def test_what_is_something_else(text):
    assert films.read(text, None, "in", DAY) is None


def test_what_follows():
    q = films.read("movies releasing this week in telugu", None, "in", DAY)
    assert films.read("and hindi", q, "in", DAY) == {**q, "langs": ["Hindi"]} and films.read("next week", q, "in", DAY)["langs"] == ["Telugu"] and films.read("and in tamil next month", q, "in", DAY)["a"] == "2027-01-01"
    assert films.read("thanks", q, "in", DAY) is None and films.read("which one is good", q, "in", DAY) is None


HEAD = "<table class=wikitable><tr><th colspan=2>Opening</th><th>Title</th><th>{}</th><th>{}</th><th>Ref.</th></tr>"
LIST = "<table><tr><th>Rank</th><th>Title</th></tr><tr><td>1</td><td>Peddi</td></tr></table>" + HEAD.format("Director", "Cast") + """
<tr><td rowspan=4><b>D<br>E<br>C</b></td><td rowspan=2><b>18</b></td><td><i>Mohabbat</i></td><td>Saleem Malik</td><td>Santosh, Shreyasi Sen</td><td><sup>[1]</sup></td></tr>
<tr><td><i>Tholi Prema Katha</i></td><td>Sai Laxman Allu</td><td>Satvik Varma</td><td></td></tr>
<tr><td><b>24</b></td><td><i><a href=x>Dada</a></i><sup>[2]</sup></td><td>Gopichand Malineni</td><td><ul><li>Nandamuri Balakrishna</li><li>Manchu Manoj</li><li>Kajal Aggarwal</li><li>A Fourth</li></ul></td><td></td></tr>
<tr><td><b>25</b></td><td><i>Reality</i></td><td>Kiran Abbavaram</td><td>Kiran Abbavaram</td><td></td></tr></table>"""
WEST = HEAD.format("Production company", "Cast and crew") + "<tr><td rowspan=2>D E C E M B E R</td><td>23</td><td>Birds &amp; Co</td><td>Sony</td><td>John Rice (director); Thurop Van Orman (screenplay); Jason Sudeikis, Josh Gad</td><td></td></tr><tr><td>TBA</td><td>Nothing yet</td><td>X</td><td>Y</td><td></td></tr></table>"


def test_the_list():
    rows = films.films(LIST, 2026)
    assert [(f["day"], f["title"]) for f in rows] == [("2026-12-18", "Mohabbat"), ("2026-12-18", "Tholi Prema Katha"), ("2026-12-24", "Dada"), ("2026-12-25", "Reality")]
    assert rows[2]["by"] == "Gopichand Malineni" and rows[2]["cast"] == "Nandamuri Balakrishna, Manchu Manoj, Kajal Aggarwal"
    assert films.films(WEST, 2026) == [{"day": "2026-12-23", "title": "Birds & Co", "by": "John Rice", "cast": "Jason Sudeikis, Josh Gad"}]


def service(asked: list):
    def f(r: httpx.Request) -> httpx.Response:
        asked.append(r.url.params["page"])
        return httpx.Response(200, json={"parse": {"text": LIST}} if r.url.params["page"] == "List of Telugu films of 2026" else {"error": {"code": "missingtitle"}})
    return httpx.MockTransport(f)


async def test_the_answer():
    asked, kept = [], {}
    say = lambda t, q=None: films.answer(films.read(t, q, "in", DAY), service(asked), kept, DAY)
    said, url = await say("movies releasing this week in telugu")
    assert said.startswith("Telugu films this week (Mon 21 Dec to Sun 27 Dec):\n\n- Thu 24 Dec: **Dada**, with Nandamuri Balakrishna, Manchu Manoj, Kajal Aggarwal (director: Gopichand Malineni)\n- Fri 25 Dec: **Reality**") and url.endswith("List_of_Telugu_films_of_2026")
    assert "Wikipedia lists no Telugu film next week (Mon 28 Dec to Sun 3 Jan)." in (await say("telugu movies releasing next week"))[0] and asked == ["List of Telugu films of 2026", "List of Telugu films of 2027"]  # each page once
    assert await say("upcoming tamil movies") is None


async def test_in_a_chat_without_a_model(tmp_path, monkeypatch):
    core, asked = Core(tmp_path), []
    core.transport = service(asked)

    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call
    chat = core.send(None, "telugu movies in december 2026")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert "**Dada**" in m["content"] and m["meta"]["source"]["name"] == "Wikipedia"
    await core.close()
