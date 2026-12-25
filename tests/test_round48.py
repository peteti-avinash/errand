"""Gifts out of the shops' lists, banks on Saturdays, and the next train."""
import asyncio
import datetime as dt

import pytest

from errand import holidays, rail, shoplist

IDEAS = [{"role": "user", "content": "gift ideas for my sister under 1000", "meta": {}}, {"role": "assistant", "content": "A mug.", "meta": {}}]


@pytest.mark.parametrize("text,shops,limit", [("only from amazon", ["amazon"], 1000), (shoplist.GIFT_TRY, ["amazon", "flipkart"], 1000), ("show me real products", [], 1000), ("amazon under 500", ["amazon"], 500)])
def test_after_the_ideas(text, shops, limit):
    x = shoplist.gift(text, IDEAS)
    assert x["shops"] == shops and x["max"] == limit and x["thing"] == "gift for sister"


@pytest.mark.parametrize("text", ["something funny", "is amazon down", "open amazon and log in", "thanks"])
def test_what_is_no_wish_for_gifts(text):
    assert shoplist.gift(text, IDEAS) is None and shoplist.gift("only from amazon", []) is None


@pytest.mark.parametrize("text,called", [("birthday gift for my dad under 2000 on flipkart", "birthday gifts for your dad under ₹2,000"), ("best gifts for wife on amazon", "gifts for your wife"), ("write a gift card for my mom from amazon", None), ("gift ideas for my sister under 1000", None), ("I bought a gift for my wife on amazon", None)])
def test_a_shop_is_named(text, called):
    x = shoplist.gift(text, [])
    assert (x and shoplist.called(x)) == called


async def test_the_list_of_gifts(core, monkeypatch):
    from errand.agent import loop as L
    from errand.agent.loop import Finished, Run
    monkeypatch.setattr(L, "results_at", lambda shop, words: "http://bazaar.test/gifts?q=x" if shop == "flipkart" else "")
    monkeypatch.setattr(L, "home", lambda: "in")
    await core.browser.start()
    run = Run(core, None, "x", "x", clean=False, words="x")
    run.shop_ask = {**shoplist.gift("gifts for my sister under 1200 from flipkart", []), "n": 4}
    with pytest.raises(Finished) as e:
        await run.by_shoplist()
    said = e.value.text
    assert "Husband" not in said and "Wrapping" not in said and "Steel Water" not in said  # for somebody else, no gift, and no word of a gift
    assert "Candle" in said and "Bracelet" in said and said.count("Mug") <= 4 and "₹150" not in said  # two mugs at most (one is named twice), and no trinket first
    assert run.next_try[0] == "Only from Amazon" and run.usage["calls"] == 0


async def test_the_ideas_come_with_a_button(core, monkeypatch):
    from errand import core as C
    from tests.test_ready import Model
    monkeypatch.setattr(C, "home", lambda: "in")
    Model(core, lambda t: "NOT HERE")
    chat = core.send(None, "gift ideas for my sister under 1000")
    await asyncio.wait_for(core.turns[chat], 40)
    assert core.messages(chat)[-1]["meta"]["tries"] == [shoplist.GIFT_TRY]


ROWS = [{"d": d, "name": n, "public": p, "maybe": False} for d, n, p in (("2026-12-25", "Christmas", True), ("2027-01-14", "Makar Sankranti", False), ("2027-01-26", "Republic Day", True), ("2028-01-26", "Republic Day", True))]
TODAY = dt.date(2026, 12, 25)


@pytest.mark.parametrize("text,start,words", [
    ("is tomorrow a bank holiday", "**Yes**", "fourth Saturday"), ("are banks open tomorrow", "**No**", "fourth Saturday"), ("is the bank open on 2 january", "**Yes**", "open on Saturday, 2 January"), ("will banks be closed on monday", "**No**", "open on Monday"),
    ("is sbi open today", "**No**", "Christmas"), ("do banks work on sunday", "**No**", "Sunday"), ("are banks open on 14 january", "**Yes**", "Makar Sankranti"), ("bank holidays in january", "1 public holiday", "9 January, 23 January"), ("is tomorrow a holiday", "**No**", "not a public holiday")])
def test_banks(text, start, words):
    said = holidays.answer(holidays.read(text, TODAY), ROWS, "in", TODAY)
    assert said.startswith(start) and words in said


def test_banks_go_on_and_other_countries():
    q = holidays.read("and monday", TODAY, holidays.read("is tomorrow a bank holiday", TODAY))
    assert "banks in India are open on Monday" in holidays.answer(q, ROWS, "in", TODAY)
    assert "banks" not in holidays.answer(holidays.read("is tomorrow a bank holiday", TODAY), ROWS, "us", TODAY)


ASKED = ["what time is the next train from hyderabad to vijayawada"]


@pytest.mark.parametrize("text,best,cls", [("which is the fastest", "fast", ""), ("what about sleeper", "", "SL"), ("the last one", "last", "")])
def test_the_town_stays_a_town(text, best, cls):
    """"To vijayawada fastest" was looked for as a town, for a minute and a half."""
    q = rail.read(rail.again(text, ASKED))
    assert (q["a"], q["b"], q["best"], q["cls"]) == ("hyderabad", "vijayawada", best, cls) and rail.read("train from hyderabad to vijayawada fastest")["b"] == "vijayawada"


def test_the_next_train():
    train = lambda no, out, days=(): {"no": no, "name": "EXP", "days": set(days), "kind": "Express", "out": out, "off": "A", "takes": 60, "classes": "", "at": (out + 60) % 1440, "to": "B"}
    rows, q = [train("1", 95, ["Mon"]), train("2", 400), train("3", 1420, ["Fri"])], rail.read(ASKED[0])
    late = rail.soon(q, rows, dt.datetime(2026, 12, 25, 23, 0))
    assert rail.say(late, rows, TODAY).startswith("The next one is **3 EXP**: 23:40 today from A")
    gone = rail.soon(q, rows, dt.datetime(2026, 12, 25, 23, 50))
    assert rail.say(gone, rows, TODAY).startswith("The next one is **2 EXP**: 06:40 tomorrow from A")  # the one at 01:35 runs on Mondays
    assert rail.read("next train from pune to mumbai on sunday")["best"] == ""
