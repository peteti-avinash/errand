"""The best of something within a limit, by what buyers think, and the questions that follow."""
import pytest

from errand import buys
from errand.agent import loop as L
from errand.agent.loop import Finished, Run
from errand.agent.tools import best_under, liked


@pytest.mark.parametrize("text,thing", [("which phone is best under 15000 now", "phone"), ("best mixer grinder under 3000", "mixer grinder"), ("suggest a good gaming laptop under 60k", "gaming laptop"), ("top 5 earbuds under ₹2000 in india", "earbuds"),
                                        ("best hotel under 3000 in goa", ""), ("best phone under 15000 with good camera", ""), ("best car under 10 lakh", ""), ("best phone under 15000 on flipkart", ""), ("top 10 movies under 90 minutes", ""), ("phones under 15000", "")])
def test_what_is_a_shortlist(text, thing):
    assert (best_under(text) or ("",))[0] == thing


def test_what_buyers_think():
    assert [liked(t) for t in ("4.54,010 Ratings & 410 Reviews", "44,495 Ratings & 623 Reviews", "4.32,49,358 Ratings & 21,108 Reviews", "4.0 out of 5 stars (1.2K)", "13,077 ratings")] == [(4.5, 4010), (4.0, 4495), (4.3, 249358), (4.0, 1200), (0.0, 0)]


def test_what_is_asked_next():
    assert [buys.wish(t) for t in ("what about battery", "cheapest one", "which has most ram", "best rated one", "ok which one u will choose", "which should i buy")] == ["battery", "price", "ram", "stars", "choose", "choose"]
    assert not any(map(buys.wish, ("what is ram", "what about camera", "is the battery good for gaming", "thanks", "open the second one")))


async def _shops(core, monkeypatch, where, q="which phone is best under 15000 now"):
    monkeypatch.setattr(L, "results_at", lambda shop, words: f"http://bazaar.test/{where[shop]}" if shop in where else "")
    await core.browser.start()
    run = Run(core, None, q, q, clean=False, words=q)
    try:
        await run.best_buys(*best_under(q))
    except Finished as e:
        return run, e.text
    return run, ""


async def test_the_best_of_two_shops_and_what_follows(core, monkeypatch):
    run, said = await _shops(core, monkeypatch, {"flipkart": "buy-f", "amazon": "buy-a"})
    first = said.split("\n")[2]
    assert "**Nova Two** best among the" in said and first.startswith("1. **Nova Two**: ₹11,999 on bazaar.test") and "4.2 stars from 13,077 buyers" in first
    assert "Royal Ten" not in said and "Tiny Star" not in said  # over the limit, and 12 buyers say nothing
    assert run.links[0]["url"].endswith("/buy-f/0") and "battery" in said and "power" not in said
    text, last = buys.again("what about battery", run.bought)
    assert text.startswith("The biggest battery is in the **Comet Max**: 7,000 mAh.") and "does not show it for Comet Mini" in text
    pick, _ = buys.again("ok which one u will choose", last)
    assert "**Comet Max** at ₹12,499" in pick and "most battery" in pick and "**Nova Two**" in pick
    assert buys.again("which one will you choose", run.bought)[0].startswith("I would take the **Nova Two**") and buys.again("cheapest one", run.bought)[0].startswith("The cheapest is the **Comet Mini**")
    assert buys.again("which one is the most powerful", run.bought) is None  # nothing printed about it: a search has to


async def test_too_few_are_left_to_the_usual_way(core, monkeypatch):
    run, said = await _shops(core, monkeypatch, {"amazon": "shop-c"})
    assert not said and "too few" in run.history[-1]


async def test_in_the_chat(core):
    import asyncio
    x = lambda n, cost, mah: {"name": n, "price": f"₹{cost}", "cost": cost, "stars": 4.0, "many": 900, "score": 4.0, "url": f"http://bazaar.test/{n}", "site": "bazaar.test", "has": "", "fig": {"battery": mah}}
    chat = core.send(None, "hello there")
    await asyncio.wait_for(core.turns[chat], 20)
    core.add_message(chat, "assistant", "list", buys={"rows": [x("One", 9000, 5000), x("Two", 9500, 6000)], "by": ""})
    core.send(chat, "what about battery")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert "**Two**: 6,000 mAh" in m["content"] and m["meta"]["links"][0]["url"].endswith("/Two") and m["meta"]["buys"]["by"] == "battery"
