"""Unequal shares, and settling up after a trip."""
import re

import pytest

from errand import owed, shares


def say(t):
    q = shares.read(t)
    return shares.answer(q, "INR") if q else None


@pytest.mark.parametrize("text, lines", [
    ("split 2400 between 5 people, ravi pays double", ["Ravi: **₹800**", "4 others: **₹400** each"]), ("split 2400 between ravi, sita and me, ravi pays double", ["Ravi: **₹1,200**", "Sita: **₹600**", "You: **₹600**"]),
    ("divide 1000 between ravi and sita in ratio 2:3", ["Ravi: **₹400**", "Sita: **₹600**"]), ("divide 1000 in the ratio 2:3:5", ["Part 1: **₹200**", "Part 2: **₹300**", "Part 3: **₹500**"]), ("split 5000 between 4 people, ravi pays 2000 and the rest equally", ["Ravi: **₹2,000**", "3 others: **₹1,000** each"]),
    ("split 1200 for 4 people but 2 kids pay half", ["2 kids: **₹200** each", "2 others: **₹400** each"]), ("split 900 between a, b and c, a pays 50%", ["A: **₹450**", "B: **₹225**", "C: **₹225**"]), ("share 600 between 3 people, sita gets 100 rupees", ["Sita: **₹100**", "2 others: **₹250** each"]),
])
def test_shares(text, lines):
    assert [x[2:] for x in say(text).split("\n") if x.startswith("- ")] == lines
    total = sum(float(m[2].replace(",", "")) * int(m[1] or 1) for m in re.finditer(r"- (?:(\d+) )?[^:]*: \*\*₹([\d,.]+)", say(text)))
    assert total == float(re.search(r"Together ₹([\d,.]+)\.", say(text))[1].replace(",", ""))


def test_settling_up():
    assert say("ravi paid 1200, sita paid 600 and i paid 300, split equally") == "Together that is ₹2,100, so **₹700** each for 3.\n\nTo be even:\n\n- You pay Ravi **₹400**\n- Sita pays Ravi **₹100**"
    assert "- You pay Ravi **₹600**" in say("ravi paid 1200, sita paid 600 and i paid nothing. who owes whom") and "- Kiran pays you **₹300**" in say("I spent 900 on food and Kiran spent 300 on petrol, settle up")
    assert "nobody owes" in say("ravi paid 500 and sita paid 500, split equally")


@pytest.mark.parametrize("text", ["split 2400 between 5 people", "ravi paid 1200 and sita paid 600", "split the class into 5 groups", "split 2400 between 5 people, ravi pays double and book a table", "split 1000 between 2 people, ravi pays 1500", "divide 10 by 2", "split 2400 between ravi and sita, kiran pays double", "i spent 900 on food"])
def test_what_is_something_else(text):
    assert shares.read(text) is None


def test_what_if():
    first = shares.read("split 2400 between 5 people, ravi pays double")
    then = lambda t, q=first: (n := shares.read(t, q)) and shares.answer(n, "INR").split("\n\n")[0]
    assert then("what if ravi pays triple") == "- Ravi: **₹1,028.57**\n- 4 others: **₹342.86** each" and then("and sita pays nothing") == "- Ravi: **₹960**\n- Sita: **₹0**\n- 3 others: **₹480** each"
    assert then("what if we are 6") == "- Ravi: **₹685.71**\n- 5 others: **₹342.86** each" and then("ravi pays 1000") == "- Ravi: **₹1,000**\n- 4 others: **₹350** each"
    assert all(then(t) is None for t in ("thanks", "is that fair", "what if ravi pays 5000", "why", "in dollars"))
    named = shares.read("divide 1000 between ravi and sita in ratio 2:3")
    assert then("what if sita pays half", named) == "- Ravi: **₹800**\n- Sita: **₹200**" and then("what if kiran pays double", named) is None
    plain = shares.equal(owed.read("split 2400 between 5 people"))
    assert then("what if ravi pays double", plain) == "- Ravi: **₹800**\n- 4 others: **₹400** each"
    assert shares.equal(True) is None and shares.equal(None) is None
    assert shares.read("and between 4?", plain) is None  # "₹600 each", not "4 others"


def test_one_has_paid_a_part_already():
    """A model said that everyone else pays their share to Ravi, who had paid 500 of a bill of 2,350."""
    say = lambda t: shares.answer(shares.read(t), "INR")
    said = say("split 2350 between 4 people but ravi paid 500 already")
    assert "₹587.50** each" in said and "- Ravi: ₹500 is paid, so **₹87.50** more" in said and "- The other 3: **₹587.50** each" in said and "₹1,850 is still open" in said
    assert "gets **₹800** back" in (all_ := say("split 1200 between me, ravi and sita, ravi paid 1200")) and "paid in full" in all_ and "- You: **₹400**" in all_
    assert shares.read("split 400 between 2 people but ravi paid 500 already") is None
