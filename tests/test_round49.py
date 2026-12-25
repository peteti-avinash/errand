"""Gold and silver rates, what the cinemas show, who paid already, and an offer that was the question itself."""
import datetime as dt

import pytest

from errand import cinema, metals, shares
from errand.agent import loop as L
from errand.agent.loop import Finished, Run
from errand.agent.tools import would_look


@pytest.mark.parametrize("text,metal,city,grams", [("what is the gold rate today in hyderabad", "gold", "hyderabad", 0), ("22k gold price in bengaluru", "gold", "bangalore", 0), ("how much is 10 grams of gold in chennai", "gold", "chennai", 10),
                                                   ("silver price today", "silver", "pune", 0), ("price of silver per kg", "silver", "pune", 1000)])
def test_what_metal_costs(text, metal, city, grams):
    assert metals.read(text, "Pune") == {"metal": metal, "city": city, "grams": grams}


@pytest.mark.parametrize("text", ["will gold price fall", "gold chain price", "gold rate in dubai", "why is gold rate rising", "gold rate yesterday", "tell me when gold price is under 10000", "gold medal price", "is gold a good investment", "price of a goldfish"])
def test_other_questions_about_metal(text):
    assert metals.read(text, "Pune") is None


@pytest.mark.parametrize("asked,text,whole", [(["gold rate in pune"], "and silver", "silver rate today in pune"), (["gold rate in pune", "and silver"], "in mumbai", "silver rate today in mumbai"), (["gold rate in pune"], "10 grams", "gold rate today in pune for 10 grams"),
                                              (["gold rate in pune"], "thanks", ""), (["gold rate in pune"], "is it going up", ""), (["how are you"], "and silver", "")])
def test_the_next_metal(asked, text, whole):
    assert metals.again(text, asked) == whole and (not whole or metals.read(whole))


async def run(core, words):
    await core.browser.start()
    return Run(core, None, words, words, clean=False, words=words)


@pytest.mark.parametrize("words,has", [("gold rate in pune", ["Gold in Pune", "₹11,665", "₹1,16,650", "₹28 a gram more"]), ("silver rate in pune", ["Silver in Pune", "₹165", "₹1,65,000", "₹5 a gram more"]), ("8 grams gold price in pune", ["8 grams: ₹93,320"])])
async def test_rates_come_from_the_page(core, monkeypatch, words, has):
    monkeypatch.setattr(metals, "URL", "http://rates.test/%s-rates/%s")
    r = await run(core, words)
    with pytest.raises(Finished) as e:
        await r.by_metal(metals.read(words))
    assert all(x in e.value.text for x in has), e.value.text


async def test_no_page_no_price(core):
    r = await run(core, "gold rate in pune")
    assert await r.by_metal(metals.read("gold rate in pune")) is None  # the site is not there: the ordinary way goes on


@pytest.mark.parametrize("text,do,film,city,area", [("movies running in hyderabad this week", "films", "", "hyderabad", ""), ("movies playing near me", "films", "", "pune", ""), ("movies in theatres in vizag", "films", "", "vizag", ""), ("showtimes near kukatpally", "times", "", "pune", "kukatpally"),
                                                    ("showtimes for dada in hyderabad", "times", "dada", "hyderabad", ""), ("show timings of king near kukatpally hyderabad", "times", "king", "hyderabad", "kukatpally")])
def test_what_is_on(text, do, film, city, area):
    assert cinema.read(text, "Pune") == {"do": do, "film": film, "city": city, "area": area}


@pytest.mark.parametrize("text", ["telugu movies running this week", "new movies this week", "movies on netflix", "timings of charminar", "book 2 tickets for king in pune", "who is in the movie king", "is the train running in pune"])
def test_what_is_not_about_a_cinema(text):
    assert cinema.read(text, "Pune") is None


@pytest.mark.parametrize("text,whole", [("showtimes near kukatpally", "showtimes near kukatpally in hyderabad"), ("and in vizag", "movies running in vizag"), ("dune", "showtimes for Dune: Part Three in hyderabad"), ("something funny", ""), ("thanks", "")])
def test_the_next_film(text, whole):
    assert cinema.again(text, ["movies running in hyderabad"], ["Dune: Part Three", "King"]) == whole


def test_the_area_stays():
    assert cinema.again("king", ["movies running in hyderabad", "showtimes near kukatpally"], ["King"]) == "showtimes for King near kukatpally in hyderabad"


def test_days_of_a_programme():
    d = dt.date(2026, 12, 26)
    assert cinema.date("26 DEC", d) == "today, Saturday, 26 December" and cinema.date("27 DEC", d).startswith("tomorrow, ") and cinema.date("2 JAN", d) == "Saturday, 2 January" and cinema.date("", d) == ""


@pytest.mark.parametrize("words,has,no", [("movies running in pune", ["Running in Pune now", "1. **The Long Road**: Drama, Family, UA16+", "3. **Quiet Night**: A"], ["Later One"]), ("showtimes for moon in pune", ["**Moon: Part Two** (2h 10m) in Pune", "Lotus Cinemas, Lakeside, Pune**: 10:05, 19:30", "Star Multiplex, Old Port**: 12:15, 21:00"], []),
                                          ("showtimes near lakeside in pune", ["In Lakeside, Pune", "The Long Road: 10:05, 19:30", "Moon: Part Two"], ["Old Port"]), ("showtimes near nowhere in pune", ["No cinema on District has Nowhere"], []),
                                          ("showtimes for quiet night in pune", ["shows no times for it"], []), ("showtimes for zebra in pune", ["do not see “zebra”", "The Long Road"], [])])
async def test_the_cinemas_of_a_city(core, monkeypatch, words, has, no):
    monkeypatch.setattr(cinema, "URL", "http://films.test/movies/")
    r = await run(core, words)
    with pytest.raises(Finished) as e:
        await r.by_cinema(cinema.read(words))
    assert all(x in e.value.text for x in has) and not any(x in e.value.text for x in no), e.value.text
    assert all("-in-pune-" in x["url"] for x in r.links)


async def test_a_city_is_asked_for(core):
    r = await run(core, "showtimes for king")
    with pytest.raises(Finished, match="In which city"):
        await r.by_cinema(cinema.read("showtimes for king"))


EQUAL = {"n": 2450.0, "cur": "", "rows": [["3 people", 3, 1.0, None]]}


def test_somebody_paid_already():
    q = shares.read("ravi paid 1000 already", EQUAL)
    said = shares.answer(q, "INR")
    assert "**₹816.67** each" in said and "**₹183.33** back" in said and "The other 2" in said
    said = shares.answer(shares.read("and sita paid 500", q), "INR")
    assert "₹316.67** more" in said and "₹950 is still open" in said
    assert shares.read("ravi paid 5000", EQUAL) is None and shares.read("ravi paid 1000 already") is None and shares.read("ravi paid the bill yesterday", EQUAL) is None


@pytest.mark.parametrize("reply,asked,yes", [("I don't know where it will be shown. I can look it up if you like.", "where can i watch it", True), ("I don't have that information. Would you like me to look it up for you?", "who is the umpire", True),
                                             ("I don't know your name yet. I can look it up if you like.", "what is my name", False), ("It is in Pune. Would you like me to look up the way?", "where is the match", False)])
def test_an_offer_that_was_the_question(reply, asked, yes):
    assert would_look(reply, asked) == yes
