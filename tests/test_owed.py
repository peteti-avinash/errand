"""Who owes whom, and things decided by chance."""
import asyncio
import re

import pytest

from errand import chance, owed
from errand.models.base import Reply


@pytest.mark.parametrize("text,who,n", [("ravi owes me 500", "Ravi", 500), ("Ravi owes me 500 for lunch", "Ravi", 500), ("i lent 2000 to ravi", "Ravi", 2000), ("i lent ravi 2k", "Ravi", 2000), ("i borrowed 1000 from suresh", "Suresh", -1000), ("suresh lent me 300", "Suresh", -300), ("i owe sita ₹250", "Sita", -250),
                                        ("i owe 250 to sita", "Sita", -250), ("ravi ko 500 udhar diya", "Ravi", 500), ("suresh daggara 1000 appu teesukunna", "Suresh", -1000), ("ravi kumar owes me 40", "Ravi Kumar", 40), ("ravi paid me back 200", "Ravi", -200), ("i paid suresh 500", "Suresh", 500)])
def test_a_debt(text, who, n):
    q = owed.read(text)
    assert (q["who"], q["n"]) == (who, n)


@pytest.mark.parametrize("text", ["who owes money to india", "the bank owes me an apology", "i paid 5000 rent", "i paid 500 to fix my bike", "netflix lent me hope", "i paid my electricity bill 1450", "split 40000 between needs and savings", "she owes me 500", "ravi paid 500 for lunch", "split this text into 3 parts",
                                  "how much does iphone 17 cost", "undo", "what do i owe the government in tax", "should i lend ravi 500?"])
def test_no_debt(text):
    assert owed.read(text) is None


def test_the_record(core):
    o = owed.Owed(core.db)
    do = lambda t, last=False: o.do(owed.read(t, last))
    assert "Nothing is written down yet" in do("who owes me money")
    assert "Ravi owes you **₹500**." in do("ravi owes me 500 for lunch") and "**₹800**" in do("RAVI owes me 300")
    assert "Ravi owes you **₹600**." in do("ravi paid me back 200") and "You owe Suresh **₹1,000**." in do("i borrowed 1000 from suresh")
    got = do("who owes me money")
    assert "Owed to you: ₹600" in got and "You owe: ₹1,000" in got and "| Ravi | ₹600 |" in got
    assert "Taken back. Ravi owes you **₹600**." in do("ravi owes me 5 for tea") + do("undo", True)
    assert "2" in do("how much does ravi owe me") and "+₹500, lunch" in do("how much does ravi owe me") and "nothing about Gopi" in do("how much does gopi owe me")
    assert "Settled: ₹600" in do("ravi paid me back") and not o.knows("Ravi") and o.knows("suresh")
    assert "even" in do("i paid suresh 1000") and "Nobody owes you" in do("who owes me money")


def test_a_shared_bill(core):
    o = owed.Owed(core.db)
    do = lambda t, last=False: o.do(owed.read(t, last))
    assert do("split 1200 between 3 people") == "**₹400** each (₹1,200 for 3)." and not o.left()
    q = owed.read("split 1500 among me ravi and sita")
    assert "Who paid?" in o.do(q) and not o.left()
    assert "Ravi owes you **₹500**." in do("i paid", q) and o.left() == {("Ravi", "INR"): 500, ("Sita", "INR"): 500}
    assert "Taken back" in do("undo", True) and not o.left()
    assert "You owe Ravi **₹300**." in do("split 900 between me, ravi and sita. ravi paid") and o.left() == {("Ravi", "INR"): -300}
    assert owed.read("thanks", q) is None and owed.read("i paid") is None


@pytest.mark.parametrize("text,do", [("flip a coin", "coin"), ("heads or tails?", "coin"), ("roll 2 dice", "dice"), ("roll a d20", "dice"), ("pick a random number between 1 and 50", "number"), ("pick a random name from ravi, sita and gopi", "pick"), ("shuffle ravi, sita, gopi", "shuffle"), ("make 2 teams from a, b, c, d, e", "teams"),
                                     ("generate a strong password", "password"), ("give me a 6 digit pin", "pin"), ("a password that is easy to remember", "words")])
def test_by_chance(text, do):
    assert chance.read(text)["do"] == do


@pytest.mark.parametrize("text", ["choose between iphone and samsung", "pick the best phone from these: a, b", "forgot my password", "change my password", "what is a good password", "password", "how to reset pin", "number of days in may", "pick a laptop from amazon under 50000", "split into two teams", "again", "lucky number 7 meaning"])
def test_not_by_chance(text):
    assert chance.read(text) is None


def test_the_results_are_right():
    for _ in range(300):
        assert 1 <= int(chance.answer({"do": "dice", "n": 1, "sides": 6}).strip("*")) <= 6
        p = chance.password(8)
        assert len(p) == 8 and re.search(r"[a-z]", p) and re.search(r"[A-Z]", p) and re.search(r"\d", p) and re.search(r"[^\w]", p)
    assert len({chance.password(16) for _ in range(200)}) == 200
    seen = {chance.answer({"do": "coin", "n": 1}) for _ in range(60)}
    assert seen == {"**Heads**", "**Tails**"}
    names = ["a", "b", "c", "d", "e"]
    assert sorted(re.findall(r"\b[a-e]\b", chance.answer({"do": "teams", "n": 2, "x": names}))) == names and sorted(re.findall(r"[a-e]", chance.answer({"do": "shuffle", "x": names}))) == names
    assert len(set(re.findall(r"\d+", chance.answer({"do": "number", "n": 6, "a": 1, "b": 6})))) == 6


async def test_a_message_gets_the_sum_from_the_app(core):
    asked = []

    async def call(job, msgs, **kw):
        asked.append(msgs)
        t = "Hi Ravi, could you send the ₹[amount] when you can?"
        await kw["on_text"](t)
        return Reply(text=t, model="m", provider="p")
    core.router.call = call
    owed.Owed(core.db).do(owed.read("ravi owes me 1234 for the trip"))
    chat = core.send(None, "write a polite message to ravi asking for my money back")
    await asyncio.wait_for(core.turns[chat], 20)
    assert core.messages(chat)[-1]["content"] == "Hi Ravi, could you send the ₹1,234 when you can?"
    core.send(chat, "make it a bit friendlier")
    await asyncio.wait_for(core.turns[chat], 20)
    assert "₹1,234" in core.messages(chat)[-1]["content"] and "1,234" not in str(asked) and "1234" not in str(asked)
    assert owed.Owed(core.db).fill("write a birthday message to ravi") == ("", "")


async def test_in_the_chat(core):
    asked = []

    async def call(job, msgs, **kw):
        asked.append(msgs)
        await kw["on_text"]("Fine.")
        return Reply(text="Fine.", model="m", provider="p")
    core.router.call = call

    async def say(text, chat=None):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat, core.messages(chat)[-1]
    chat, m = await say("generate a strong password for my wifi")
    assert m["meta"]["private"] and re.match(r"`\S{16}`", m["content"])
    word = m["content"].split("`")[1]
    _, m = await say("another one", chat)
    assert m["meta"]["private"] and word not in m["content"] and not asked
    _, m = await say("split 1500 among me, ravi and sita", chat)
    _, m = await say("i paid", chat)
    assert "Sita owes you **₹500**" in m["content"] and not asked
    _, m = await say("i paid suresh 700", chat)  # nothing is open with Suresh: this is spending
    assert "Written down: **Suresh** ₹700" in m["content"] and not asked
    _, m = await say("i paid ravi 100", chat)
    assert "Ravi owes you **₹600**" in m["content"] and not asked
    await say("tell me a joke", chat)
    assert asked and all(x.get("private") for x in asked[-1] if word in x["content"] or "Sita" in x["content"])
