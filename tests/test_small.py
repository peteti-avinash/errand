"""Small sums and counts with one right answer."""
import asyncio

import pytest

from errand import small


@pytest.mark.parametrize("text,want", [("square root of 144", "**12**"), ("sqrt 2", "about **1.414214**"), ("cube root of 27", "**3**"), ("12 squared", "**144**"), ("square of 15", "**225**"), ("factorial of 10", "**3,628,800**"), ("5!", "**120**"), ("100 factorial", "158 digits"), ("is 97 prime", "**Yes**"), ("is 91 a prime number", "7 × 13"), ("is 1 prime", "No"),
                                       ("factors of 60", "2² × 3 × 5"), ("lcm of 12 and 18", "**36**"), ("hcf of 24, 36 and 60", "**12**"), ("2026 in roman numerals", "**MMXXVI**"), ("MMXXVI in numbers", "**2,026**"), ("convert 101 binary to decimal", "**5**"), ("45 in binary", "**101101**"), ("255 to hex", "**FF**"), ("hex 1F in decimal", "**31**"),
                                       ("count the words in this: I am here. You are there!", "**6 words**"), ("count the letters in: Hyderabad", "**9 letters**")])
def test_right(text, want):
    assert want in small.answer(text)


@pytest.mark.parametrize("text", ["is this a prime video show", "root canal", "amazon prime", "is 5 a lot", "factors of production", "mix in numbers", "how many words in the english language", "how many letters in the alphabet", "2026", "why is 7 a prime number", "how many words is that", "IIII in numbers", "square"])
def test_something_else(text):
    assert not small.answer(text)


def test_there_and_back():
    assert all(small._from_roman(small.roman(n)) == n for n in range(1, 4000))
    for n in (2, 12, 97, 360, 999_999_000_001):
        f, v = small._factors(n), 1
        for p, k in f.items():
            v *= p ** k
        assert v == n


async def test_in_the_chat(core):
    chat = core.send(None, "is 97 prime")
    await asyncio.wait_for(core.turns[chat], 20)
    core.send(chat, "how many words is that")
    await asyncio.wait_for(core.turns[chat], 20)
    assert core.messages(chat)[-1]["content"].startswith("**6 words** (27 characters with spaces, 1 sentence)")  # Yes, 97 is a prime number.


@pytest.mark.parametrize("text,want", [("sort these: mango, apple, zebra, cat", "apple, cat, mango, zebra"), ("sort 5, 3, 11, 2 in descending order", "11, 5, 3, 2"), ("arrange in alphabetical order: Ravi, anil, Sita and Balu", "anil, Balu, Ravi, Sita"), ("sort these numbers from largest to smallest: 4 19 7", "19, 7, 4"),
                                       ("sort the list:\n- b\n- a", "1. a\n2. b"), ("sort these: 1,200, 300, 45", "45, 300, 1,200"), ("sort these: b, a, c from z to a", "c, b, a"), ("please sort mango, apple, cat alphabetically", "apple, cat, mango")])
def test_sorted(text, want):
    assert small.answer(text) == want


@pytest.mark.parametrize("text", ["order these: pizza, coke", "sort these by price: tv 5000, phone 300", "sort out my life, please", "arrange a trip, book a hotel, call mom", "sort of like this, i think", "put milk, eggs, bread on my list", "sort my mails"])
def test_not_sorted(text):
    assert not small.answer(text)
