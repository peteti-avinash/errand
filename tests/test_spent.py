"""The spending record: understood, added up and kept by the program."""
import asyncio
import datetime as dt

import pytest

from errand import spent
from errand.models.base import Reply

DAY = dt.date(2026, 12, 24)  # a Thursday


def items(text, last=False):
    q = spent.read(text, last)
    return [(x["x"], x["n"]) for x in q["items"]] if q and q["do"] == "add" else None


@pytest.mark.parametrize("text,want", [
    ("i spent 250 on lunch, 1200 on petrol and 899 on netflix this week", [("Lunch", 250), ("Petrol", 1200), ("Netflix", 899)]), ("spent 250 on lunch yesterday", [("Lunch", 250)]), ("paid 5000 rent", [("Rent", 5000)]),
    ("i paid my electricity bill 1,450", [("Electricity bill", 1450)]), ("bought milk and eggs for 60", [("Milk and eggs", 60)]), ("I spent 60 on milk and eggs", [("Milk and eggs", 60)]), ("petrol pe 500 kharch kiya", [("Petrol", 500)]),
    ("petrol ki 500 kharchu ayyindi", [("Petrol", 500)]), ("add expense 250 lunch", [("Lunch", 250)]), ("add 300 for auto to my expenses", [("Auto", 300)]), ("i spent ₹1.5k on shoes on monday", [("Shoes", 1500)]), ("bought shoes 1500 rs", [("Shoes", 1500)]),
    ("I spent 1,20,000 on a laptop", [("Laptop", 120000)]), ("i spent 500", [("Other", 500)]), ("today i paid 40 rs for tea", [("Tea", 40)])])
def test_a_note(text, want):
    assert items(text) == want


@pytest.mark.parametrize("text", ["i spent 3 hours on homework", "i spent 2 days in goa", "i bought a phone for 15000 is it good", "i paid 500 to a scammer, what should i do", "plan a monthly budget for 40000 salary", "make a budget of 40000", "i bought a car for 5 lakh in 2019",
                                  "how much did india spend on defence", "i bought 3 apples", "bought 100 shares of tcs", "how much money do i need for goa", "i spent 200 because i was hungry", "i paid 100 more than the price", "spent 5 kg", "paid", "undo", "make it 350", "and 40 for tea", "chart it",
                                  "should i have paid 500 for this?", "i spent 5000 on a course but it was useless", "https://x.test/spent 250 on lunch"])
def test_not_a_note(text):
    assert spent.read(text) is None


@pytest.mark.parametrize("text,do,when", [("how much did i spend this month", "total", "this month"), ("how much did i spend on food last week", "total", "last week"), ("what did i spend in november", "total", "in november"), ("show my expenses", "show", ""), ("my expenses this month", "show", "this month"),
                                          ("where did my money go", "show", ""), ("chart my spending", "show", ""), ("ee nela entha kharchu ayyindi", "show", ""), ("is mahine kitna kharch hua", "show", ""), ("aaj kitna kharch kiya", "show", "today")])
def test_a_question(text, do, when):
    q = spent.read(text)
    assert (q["do"], q["when"]) == (do, when)


def test_days_and_spans():
    w = lambda s: spent.when(s, DAY)
    assert w("spent 5 on tea") == DAY and w("spent 5 on tea yesterday") == dt.date(2026, 12, 23) and w("spent 5 on monday") == dt.date(2026, 12, 21) and w("spent 5 on last thursday") == dt.date(2026, 12, 17) and w("spent 5 on 20 december") == dt.date(2026, 12, 20)
    sp = lambda p: spent.span(p, DAY)[:2]
    assert sp("") == (dt.date(2026, 12, 1), DAY) and sp("last month") == (dt.date(2026, 11, 1), dt.date(2026, 11, 30)) and sp("last week") == (dt.date(2026, 12, 14), dt.date(2026, 12, 20)) and sp("this week") == (dt.date(2026, 12, 21), DAY)
    assert sp("in november") == (dt.date(2026, 11, 1), dt.date(2026, 11, 30)) and sp("in january 2025") == (dt.date(2025, 1, 1), dt.date(2025, 1, 31)) and spent.span("last month", dt.date(2027, 1, 5))[0] == dt.date(2026, 12, 1)


def test_added_up(core):
    s = spent.Spent(core.db, "in", DAY)
    do = lambda t, last=True: s.do(spent.read(t, last))
    assert "not told me any" in do("show my expenses")
    got = do("i spent 250 on lunch, 1200 on petrol and 899 on netflix")
    assert "Together **₹2,349**" in got and "This month so far: **₹2,349**" in got
    assert "Written down for 22 December 2026: **Tea** ₹100." in do("spent 100 on tea on tuesday")
    assert "**₹7,551** of your ₹10,000 budget is left for December" in do("set my budget to 10000 a month")
    assert "**₹100** on tea" in do("how much did i spend on tea") and "nothing about shoes" in do("how much did i spend on shoes")
    assert "**₹350** on food" in do("how much did i spend on food")
    got = do("show my expenses")
    assert "| Travel | ₹1,200 | 49% |" in got and "| Food | ₹350 | 14% |" in got and "- 24 December 2026: Netflix, ₹899" in got
    assert "**Petrol**" in do("which one was the biggest")
    assert "**₹9,000** over" in do("i spent 16551 on a phone")
    assert "**Phone** ₹551" in do("no it was 551") and "**₹7,000** of your" in do("how much is left in my budget")
    assert "Removed: **Phone**" in do("undo") and "Removed: **Petrol**" in do("remove petrol from my expenses") and "no “shoes”" in do("remove shoes from my expenses")
    assert "nothing in your spending record last week" in do("my expenses last week")
    assert "**Game** $20" in do("i spent $20 on a game") and "**₹1,249** and **$20**" in do("how much did i spend this month")
    assert "It had 4 entries" in do("clear my expenses") and "empty already" in do("clear my expenses") and "no budget" in do("remove my budget")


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
    chat, m = await say("i spent 250 on lunch and 1200 on petrol")
    assert "₹1,450" in m["content"] and not asked
    _, m = await say("chart it", chat)
    assert m["meta"]["chart"] == "bar" and "| Travel | ₹1,200 |" in m["content"] and not asked
    _, m = await say("no wait remove the lunch", chat)
    assert "Removed: **Lunch**" in m["content"] and not asked
    _, m = await say("make it an excel file", chat)
    assert m["meta"]["file"]["name"].startswith("Spending in ") and "| Petrol | Travel | ₹1,200 |" in m["content"] and not asked
    assert spent.read("remove the old videos", True) == {"do": "drop", "x": "old videos", "sure": False} and not spent.Spent(core.db).has("old videos")  # that is about something else
    _, m = await say("how much did i spend this month")  # in a new chat
    assert m["content"].startswith("You spent **₹1,200** this month") and not asked
    core.db.run("UPDATE messages SET meta='{}' WHERE id=?", m["id"])
    core.db.run("INSERT INTO attachments(name,kind,path,text,created,chat_id) VALUES('bank.csv','text','/x','a',1,?)", m["chat_id"])
    await say("how much did i spend this month", m["chat_id"])  # there is a file in this chat: that is meant
    assert asked and asked.clear() is None
    await say("tell me a joke", chat)
    assert asked and not [m for m in asked[-1] if ("1,200" in m["content"] or "petrol" in m["content"].lower()) and not m.get("private")]  # the router leaves these out for a model elsewhere
