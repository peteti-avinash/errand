"""The sums and checks that code does for the model."""
import datetime as dt

import pytest

from errand.agent.checks import ASKS_TIME, agrees, clock, facts, measured, minutes, misses_the_price, numbers, rank, rank_prices, simple_price_question, span, stale, totals, wants_longest

row = lambda n, a="", b="", s="": {"name": n, "leaves": a, "arrives": b, "stated": s}


def test_numbers_keep_dates_apart():
    assert numbers("January 2, 2027") == {"2", "2027"}
    assert "22027" not in numbers("on 1, 2 and 2, 2027")
    assert {"1234567", "1234.5", "1234"} <= numbers("12,34,567 and 1,234.50")
    assert numbers("1\u202f684\u202f000") == {"1684000"}


@pytest.mark.parametrize("text,n", [("2 h 40 min", 160), ("2h40m", 160), ("1 hour 5 minutes", 65), ("95 min", 95), ("02:40", 160), ("1.5 hours", 90), ("9h 05", 545), ("1 day 2 hours", 1560), ("Non-stop", None), ("", None)])
def test_minutes(text, n):
    assert minutes(text) == n


@pytest.mark.parametrize("text,n", [("06:10", 370), ("9.45 pm", 1305), ("12:05 am", 5), ("7 pm", 1140), ("02:35 +1", 155), ("25:10", None), ("Fare", None)])
def test_clock(text, n):
    assert clock(text) == n


def test_rank_works_out_clock_times_over_midnight():
    page = "Rajdhani 06:10 10:40 Shatabdi 11:00 15:20 Island 21:15 05:50 Slow 08:00 09:30 +1"
    got = rank([row("Rajdhani", "06:10", "10:40"), row("Shatabdi", "11:00", "15:20"), row("Island", "21:15", "05:50"), row("Slow", "08:00", "09:30 +1")], page)
    assert got == [("Shatabdi", 260), ("Rajdhani", 270), ("Island", 515), ("Slow", 1530)]
    assert span(260) == "4 h 20 min" and span(45) == "45 min" and span(120) == "2 h"


def test_printed_times_beat_clocks_and_invented_rows_are_dropped():
    page = "SkyBlue 2 02:10 08:20 10 h 40 min Desert Air 81 10:00 14:55 9 h 25 min"
    got = rank([row("SkyBlue 2", "02:10", "08:20", "10 h 40 min"), row("Desert Air 81", "10:00", "14:55", "9 h 25 min"), row("Ghost Air", "10:00", "14:55", "1 h")], page)
    assert got == [("Desert Air 81", 565), ("SkyBlue 2", 640)]
    assert rank([row("SkyBlue 2", "02:10", "08:20", "3 h")], page) == [("SkyBlue 2", 370)]  # a duration the page doesn't print is ignored


def test_agrees_looks_at_what_is_named_first():
    r = [("Shatabdi", 260), ("Rajdhani Express", 270)]
    assert agrees("Shatabdi, 4 h 20 min. The Rajdhani Express needs longer.", r, False)
    assert not agrees("The Rajdhani Express is the fastest.", r, False) and agrees("The Rajdhani Express is the slowest.", r, True)
    assert not agrees("I could not find it.", r, False)


@pytest.mark.parametrize("q,yes", [("Which train takes the least time?", 1), ("fastest flight to Delhi", 1), ("How long does the night bus take?", 1), ("the shortest flight from A to B", 1), ("Which bus takes the longest?", 1),
                                   ("cheapest train to Pune", 0), ("What is the longest river in India?", 0), ("Which exhibition runs the longest?", 0)])
def test_when_times_are_worked_out(q, yes):
    assert bool(ASKS_TIME.search(q)) == bool(yes)
    assert wants_longest("the slowest bus") and not wants_longest("the quickest bus")


Y = dt.date.today().year


@pytest.mark.parametrize("q,a,old", [
    ("What is the population of Bengaluru?", "8,443,675 in the 2011 census, 10.45 million in 2016.", 2016), ("What is the population of Bengaluru?", f"14 million in {Y}.", None),
    ("Who is the chief executive of Northwind?", "Karl Brandt, says a page from 2021.", 2021), ("Which dam on the Kaveri was built in 1934?", "Mettur, in 1934.", None),
    ("In which year was the bakery founded?", "In 1935.", None), ("How many people died in the largest flood?", "2000 people in 1998", None), ("What does a tent cost?", "It costs ₹2,012.", None), ("What does a tent cost?", "It costs 2012 rupees in all.", 2012),
    ("Tell me about the comet", "Seen in 1997.", None)])
def test_old_figures(q, a, old):
    assert stale(q, a) == old


@pytest.mark.parametrize("q,yes", [("Which is the cheapest book in the Travel category and what does it cost?", True), ("What is the most expensive phone on phones.test?", True),
    ("The cheapest hotel with free cancellation", False), ("Cheapest direct flight to Delhi", False), ("Cheapest phone that has 6 GB", False), ("Which phone has the biggest battery?", False)])
def test_price_alone_decides(q, yes):
    assert simple_price_question(q) is yes


def test_prices():
    page = "Bottle A £1,449.50 Bottle B £449 Bottle C £99 was £120"
    got = rank_prices([{"name": "Bottle A", "price": "£1,449.50"}, {"name": "Bottle B", "price": "£449"}, {"name": "Bottle C", "price": "£99"}, {"name": "Bottle D", "price": "£5"}, {"name": "Bottle B", "price": "£44"}], page)
    assert [(n, v) for n, v, _ in got] == [("Bottle C", 99.0), ("Bottle B", 449.0), ("Bottle A", 1449.5)]
    assert misses_the_price("Take Bottle B for £449.", got, False) and not misses_the_price("Bottle C, £99.", got, False) and not misses_the_price("Bottle A is dearest", got, True)
    assert not misses_the_price("Bottle C at £99 is cheaper than Bottle B.", got, False) and not misses_the_price("I found nothing.", got, False)


LIST = ["Python in 1 Hour Mosh 1:00:06 21M views 5 years ago", "Full Course 2:02:59 8.4m 1 yr ago", "Telugu course 9:12:00 950K views 3 weeks ago", "Sponsored thing"]


@pytest.mark.parametrize("q,i,says", [("play the most viewed video", 0, "the most viewed of the 3 I could compare (21M views)"), ("play the newest one", 2, "the newest"), ("open the longest video", 2, "9:12:00"), ("play the shortest", 0, "the shortest")])
def test_superlatives_are_compared_by_code(q, i, says):
    got = measured(q, LIST)
    assert got[0] == i and says in got[1]


def test_facts_of_an_item():
    assert measured("play the best video", LIST) is None and measured("the cheapest one", LIST) is None
    f = facts("Steel bottle ₹1,449.50 4.7 stars 2.5 lakh ratings")
    assert (f["price"][0], f["rating"][0], f["views"][0]) == (1449.5, 4.7, 250000)
    assert facts("2 hours, 2 minutes")["length"][0] == 122 and "length" not in facts("posted 5 hours ago")


def test_the_right_parts_of_a_long_page_are_read():
    from errand.agent.tools import passages
    text = "\n".join(["Bengaluru is a city."] + [f"Filler line {i} about parks and roads." for i in range(900)] + ["Population", "8,443,675 (2011)"] + ["More filler."] * 300)
    got = passages(text, "what is its population?")
    assert "8,443,675 (2011)" in got and got.startswith("Bengaluru is a city.") and len(got) < 7200


def test_a_price_and_its_tax_may_be_added():
    page = "Palm Court ₹3,200 + ₹384 taxes\nHarbour View ₹3,400 + ₹170 taxes and fees\nRated by 1,204 guests"
    assert {"3570", "3584"} <= totals(page) and not {"3230", "4604", "6600"} & totals(page)
    assert "24.98" in totals("$19.99, delivery $4.99") and not totals("page 12 of 400")


PHONES = "Phones compared Phone Price Battery Nova 5 ₹18,999 5,000 mAh Pixelite 3 ₹24,999 6,500 mAh Moto Zed ₹15,499 6,000 mAh Galaxy Lite ₹19,499 5,500 mAh"
ROWS = [{"name": n, "price": p, "figure": f} for n, p, f in (("Nova 5", "₹18,999", "5,000 mAh"), ("Pixelite 3", "₹24,999", "6,500 mAh"), ("Moto Zed", "₹15,499", "6,000 mAh"), ("Galaxy Lite", "₹19,499", "5,500 mAh"))]


def test_any_figure_is_compared_by_the_code():
    from errand.agent.checks import misses_the_price, rank_figures, simple_figure_question, wants_least
    q = "Which phone under ₹20,000 on phones.test has the biggest battery?"
    assert simple_figure_question(q) and [n for n, *_ in rank_figures(ROWS, PHONES, q)] == ["Nova 5", "Galaxy Lite", "Moto Zed"]
    assert rank_figures(ROWS, PHONES, "which phone has the biggest battery")[-1][0] == "Pixelite 3" and rank_figures(ROWS, PHONES, "phone above 16k with the biggest battery")[0][0] == "Nova 5"
    assert misses_the_price("The Nova 5 has 5,000 mAh.", rank_figures(ROWS, PHONES, q), True) and not misses_the_price("The Moto Zed.", rank_figures(ROWS, PHONES, q), True)
    assert rank_figures([{"name": "Aaa", "price": "", "figure": "4 GB"}, {"name": "Bbb", "price": "", "figure": "900 MB"}], "Aaa 4 GB Bbb 900 MB", "most memory") == []  # different units
    assert rank_figures([{"name": "Aaa", "price": "", "figure": "1.2M views"}, {"name": "Bbb", "price": "", "figure": "900K views"}], "Aaa 1.2M views Bbb 900K views", "most views")[-1][0] == "Aaa"
    assert rank_figures([{"name": "Made up", "price": "", "figure": "9,999 mAh"}], PHONES, "biggest battery") == []
    assert wants_least("the lightest laptop") and not wants_least("the biggest")


@pytest.mark.parametrize("q,yes", [("which hotel has the highest rating", True), ("which city has the largest population", True), ("the best-rated mouse under 500", True), ("which phone with 8 GB has the biggest battery", False), ("the cheapest cable", False),
                                   ("which flight takes the least time", False), ("the largest dog that is good with children", False), ("open youtube", False)])
def test_when_one_figure_decides(q, yes):
    from errand.agent.checks import simple_figure_question
    assert simple_figure_question(q) == yes


async def test_a_wrong_biggest_is_sent_back(core, script, play):
    s = script("http://phones.test/phones", [{"do": "done", "text": "The Nova 5 has the biggest battery."}], [{"do": "done", "text": "The Moto Zed, with 6,000 mAh."}])
    normal = core.router.structured

    async def structured(job, messages, schema, **k):
        from errand.models.base import Reply
        if "rows" in schema["properties"]:
            return {"rows": [{"name": r["name"], "price": r["price"], "figure": r["figure"]} for r in ROWS]}, Reply(model="fake", provider="local")
        return await normal(job, messages, schema, **k)
    core.router.structured = structured
    msg, _ = await play("Which phone under ₹20,000 on phones.test has the biggest battery?")
    assert msg["content"] == "The Moto Zed, with 6,000 mAh." and "highest is Moto Zed with 6,000 mAh" in s.prompts[1]


async def test_two_equal_winners_are_both_right(core, script, play):
    rows = [{**r, "figure": "6,000 mAh"} if r["name"] == "Galaxy Lite" else r for r in ROWS]
    from errand.agent.checks import misses_the_price, rank_figures
    ranked = rank_figures(rows, PHONES.replace("5,500", "6,000"), "Which phone under ₹20,000 has the biggest battery?")
    assert not misses_the_price("The Galaxy Lite", ranked, True) and not misses_the_price("The Moto Zed", ranked, True)
