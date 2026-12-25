"""Totals under a table, the day of a month without its name, and things that come back every month."""
import datetime as dt
import time

import pytest

from errand import holidays, loops, once, totals

HEAD = "| Item | Amount |\n|---|---|\n"
SAID = "rent 8000, food 6000, bus 900\nadd savings 5000"
NOW = dt.datetime(2026, 12, 24, 13, 30).timestamp()


def table(total, rows=("Rent | 8000", "Food | 6000", "Bus | 900", "Savings | 5000"), after=""):
    return HEAD + "\n".join(f"| {r} |" for r in (*rows, f"**Total** | {total}")) + after


def test_a_wrong_total_is_corrected():
    assert "| **Total** | **19900** |" in totals.right(table("**20500**"), SAID)
    said = totals.right(table("₹20,500", after="\n\nSo you spend ₹20,500 a month, or 20500 rupees. Rent is 8,000."), SAID)
    assert "| ₹19,900 |" in said and "spend ₹19,900 a month, or 19900 rupees. Rent is 8,000." in said
    assert "2,50,000" in totals.right(table("₹2,40,000", ("A | ₹1,50,000", "B | ₹1,00,000")), "") and "250,000" in totals.right(table("$240,000", ("A | $150,000", "B | $100,000")), "")
    assert "| 30.75 |" in totals.right(table("30.70", ("A | 10.50", "B | 20.25")), "")


@pytest.mark.parametrize("text", [table("19900"), table("**19,900**"), table("60000", ("Rent | 8000", "Discount | 500", "Food | 100")), table("1428", ("UP | 241", "Bihar | 131", "MP | 87")),  # the rest of India is not in the table
                                  table("100%", ("A | 60%", "B | 41%")), table("9 kg", ("A | 4 kg", "B | 4 kg")), table("5", ("Only | 4",)), "The total is 5.", table("7", ("A | x", "B | 3"))])
def test_other_totals_stay(text):
    assert totals.right(text, "how many people live in the states") == text


@pytest.mark.parametrize("text,at,task", [("remind me to pay the electricity bill on 28th at 10am", "28 Dec 10:00", "remind me to pay the electricity bill"), ("remind me to call mom on 3rd at 5pm", "03 Jan 17:00", "remind me to call mom"), ("remind me to submit the form by 30th", "30 Dec 09:00", "remind me to submit the form"),
                                          ("remind me 28th 10am dentist", "28 Dec 10:00", "remind me dentist"), ("remind me on Monday the 28th at 9 to call", "28 Dec 09:00", "remind me to call"), ("remind me on 28 at 10am to call", "28 Dec 10:00", "remind me to call"), ("remind me on 5th of next month to pay", "05 Jan 09:00", "remind me to pay"),
                                          ("remind me to read the 5th chapter tomorrow at 9am", "25 Dec 09:00", "remind me to read the 5th chapter"), ("remind me to meet him on the 2nd floor at 5pm", "24 Dec 17:00", "remind me to meet him on the 2nd floor"), ("remind me tomorrow at 9 that my exam is on the 5th", "25 Dec 09:00", "remind me my exam is on the 5th")])
def test_a_day_without_its_month(text, at, task):
    r = once.read(text, NOW)
    assert (dt.datetime.fromtimestamp(r["next"]).strftime("%d %b %H:%M"), r["task"]) == (at, task)


def test_a_31st_waits_for_a_month_that_has_one_and_a_past_time_is_said():
    assert dt.datetime.fromtimestamp(once.read("remind me on the 31st to pay", dt.datetime(2027, 2, 3, 9).timestamp())["next"]).strftime("%d %b") == "31 Mar"
    assert once.read("remind me on 24th at 10am to call", NOW) == {"late": True}


@pytest.mark.parametrize("text,words,first,then", [("remind me to pay rent on the 5th of every month", "every month on the 5th at 09:00", "05 Jan", "05 Feb"), ("remind me every month on the 1st and 15th at 8am to pay salaries", "every month on the 1st and the 15th at 08:00", "01 Jan", "15 Jan"),
                                                   ("check my bill on the last day of every month", "every month on the last day at 09:00", "31 Dec", "31 Jan"), ("remind me on 30 of every month to save", "every month on the 30th at 09:00", "30 Dec", "30 Jan")])
def test_every_month_means_a_date(text, words, first, then):
    r = loops.read(text)
    one = loops.following(r, NOW)
    day = lambda t: time.strftime("%d %b", time.localtime(t))
    assert loops.in_words(r) == words and (day(one), day(loops.following({**r, "last": one}, one))) == (first, then) and "month" not in r["task"] and "th" not in r["task"].split()[-1]


def test_a_short_month_ends_earlier():
    r = loops.read("remind me on the 30th of every month to save")
    assert time.strftime("%d %b", time.localtime(loops.following(r, dt.datetime(2027, 2, 2).timestamp()))) == "28 Feb"
    assert loops.read("remind me every month to pay rent")["day"] == f"m{time.localtime().tm_mday}" and loops.read("remind me every monday to run")["day"] == "monday"


def test_from_one_day_to_a_festival():
    until = {"do": "until", "x": "holi", "y": 0}
    assert holidays.read("how many days from today to holi") == until and holidays.read("and from today to holi", None, {"do": "until", "x": "", "y": 0}) == until and holidays.read("and until holi", None, {"do": "until", "x": "", "y": 0}) == until
    assert holidays.read("and until holi") is None
