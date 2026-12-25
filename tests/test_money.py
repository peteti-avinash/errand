"""Exchange rates, and everyday orders in Hindi and Telugu written in English letters."""
import asyncio

import httpx
import pytest

from errand import money
from errand.agent.tools import tidied
from errand.core import Core


@pytest.mark.parametrize("text,want", [("convert 100 usd to inr", (100, "USD", "INR")), ("usd to inr", (1, "USD", "INR")), ("how much is 50 euros in rupees", (50, "EUR", "INR")), ("$500 to inr", (500, "USD", "INR")), ("2 lakh rupees in dollars", (200000, "INR", "USD")),
    ("dollar rate today", (1, "USD", "INR")), ("1000 yen to rupees?", (1000, "JPY", "INR")), ("rs 500 in dollars", (500, "INR", "USD")), ("usd 100 to inr", (100, "USD", "INR")), ("how much is a dollar in rupees", (1, "USD", "INR")), ("usd inr", (1, "USD", "INR")), ("100 dollar kitna rupees", (100, "USD", "INR")), ("100 dollar mein kitne rupees hote hain", (100, "USD", "INR")),
    ("the big", None), ("10 pounds in kg", None), ("100 dollars", None), ("price of iphone in usd", None), ("usd to usd", None), ("how to earn dollars in india", None), ("gold rate today", None)])
def test_which_currencies(text, want):
    q = money.read(text)
    assert (q and (q["n"], q["from"], q["to"])) == want


def test_amounts_as_they_are_written():
    assert money.written(1234567.5, "INR") == "₹12,34,567.50" and money.written(1234567, "USD") == "$1,234,567" and money.written(999, "INR") == "₹999" and money.written(.0123, "USD") == "$0.0123" and money.written(12, "AED") == "12 AED"


@pytest.fixture
async def c(tmp_path, monkeypatch):
    def rates(r: httpx.Request):
        c.asked.append(dict(r.url.params))
        return httpx.Response(500) if c.down else httpx.Response(200, json={"date": "2026-12-22", "rates": {r.url.params["symbols"]: {"INR": 92.8, "EUR": .85, "USD": .0108}[r.url.params["symbols"]]}})
    c = Core(tmp_path, transport=httpx.MockTransport(rates))
    c.asked, c.down, c.went = [], False, []

    async def browse(chat_id, task, said, **k):
        c.went.append(task)
        c.add_message(chat_id, "assistant", "From the web.")
        return "done"
    monkeypatch.setattr(c, "_browse", browse)
    yield c
    await c.close()


async def _say(c, text, chat=None):
    chat = c.send(chat, text)
    await asyncio.gather(*c.turns.values())
    return chat, c.messages(chat)[-1]["content"]


async def test_the_rate_and_a_question_after_it(c):
    chat, said = await _say(c, "convert 100 usd to inr")
    assert said.startswith("$100 is about **₹9,280**.") and "1 USD = 92.8 INR of 22 December 2026" in said
    _, said = await _say(c, "and in euros?", chat)
    assert said.startswith("$100 is about **€85**.") and c.asked == [{"base": "USD", "symbols": "INR"}, {"base": "USD", "symbols": "EUR"}]  # nothing else about the user goes out
    _, said = await _say(c, "10 aed to inr")
    assert said.startswith("10 AED is about **₹252.69**.") and not c.went


async def test_the_service_is_away(c):
    c.down = True
    _, said = await _say(c, "convert 100 usd to inr")
    assert said == "From the web." and c.went == ["convert 100 usd to inr"]


@pytest.mark.parametrize("text,plain", [("mujhe 15000 ke andar accha phone batao", "best phone under 15000"), ("youtube kholo", "open youtube"), ("youtube pe arijit singh ke gaane chalao", "play arijit singh songs on youtube"), ("sasta laptop dikhao", "best cheap laptop"),
    ("20k lopu manchi phone cheppu", "best phone under 20000"), ("amazon pe shoes search karo", "search amazon for shoes"), ("gaana band karo", "pause it"), ("flipkart open cheyyi", "open flipkart"), ("naku manchi biryani restaurant cheppu", "best biryani restaurant"), ("sabse accha gaana chalao", "play best songs on youtube"), ("manchi movie peru cheppu", "best movie"), ("mera account kholo", "open my account")])
def test_mixed_languages(text, plain):
    assert tidied(text) == plain


@pytest.mark.parametrize("text", ["what do i do", "best phone under 20000", "tell me what to do", "iska matlab batao", "ek kahani sunao", "accha joke sunao", "fan chalao", "ram ko phone lagao", "kuch accha batao", "open the door do", "what is the best thing to do", "top 10 movies"])
def test_what_stays_as_it_is(text):
    assert tidied(text) == text
