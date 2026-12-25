"""Requests that need no model, or one short call: search on a well-known site, play and pause, sums of a page, the order of a list."""
import asyncio

import pytest

from errand.agent import tools
from errand.agent.tools import at_home, condensed, media_wish, results_at, sums_up, to_play
from errand.models.base import Reply


@pytest.fixture(autouse=True)
def known(monkeypatch):
    monkeypatch.setitem(tools._RESULTS, "youtube", "http://tube.test/results?q=%s")
    monkeypatch.setitem(tools._RESULTS, "amazon", "http://shop.test/search?q=%s")


async def _say(core, chat, text):
    chat = core.send(chat, text, "auto")
    await asyncio.wait_for(core.turns[chat], 40)
    return chat, core.messages(chat)[-1]


def test_what_is_to_be_played():
    for text, words in {"open youtube and play lofi music": "lofi music", "play believer song": "believer song", "open yt and play naatu naatu": "naatu naatu", "play arijit singh songs on youtube": "arijit singh songs", "play some music": "music"}.items():
        assert to_play(text) == words, text
    for text in ("play the second one", "play it", "play a game", "play the best video", "play music and tell me the name", "how do I play chess"):
        assert not to_play(text), text


def test_wishes_for_the_player():
    for text, wish in {"pause it": "pause", "stop the music": "pause", "play": "play", "resume the video": "play", "mute": "mute", "unmute please": "unmute", "turn it up": "louder", "volume down": "quieter"}.items():
        assert media_wish(text) == wish, text
    assert not any(map(media_wish, ("stop", "play the second one", "turn up at 5", "play believer", "pause my subscription")))


def test_which_requests_want_a_summary():
    assert all(map(sums_up, ("summarize this page", "tldr", "what is this page about", "summarise it in telugu", "explain it in short")))
    assert not any(map(sums_up, ("summarize the news today", "summarize this and mail it to mom", "explain inflation")))
    text = "\n".join(f"Paragraph {i} " + "word " * 60 for i in range(400))
    assert len(short := condensed(text)) < 11000 and "Paragraph 0 " in short and any(f"Paragraph {i} " in short for i in range(380, 400))


def test_results_have_an_address(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("TZ", "Asia/Kolkata")
    assert results_at("amazon", "water bottle") == "https://www.amazon.in/s?k=water+bottle" and results_at("amazon.com", "x") == "https://www.amazon.com/s?k=x"
    assert results_at("yt", "a&b").endswith("search_query=a%26b") and not results_at("shop.test", "a") and not results_at("flipkart.in", "a") and not results_at("amazon.evil.test", "a")
    assert at_home("https://amazon.com", "open amazon") == "https://www.amazon.in" and at_home("https://www.amazon.com/deals", "open amazon.com") == "https://www.amazon.com/deals"
    assert at_home("amazon.com.evil.test", "open amazon") == "amazon.com.evil.test"


async def test_play_pause_and_no_like(core, script):
    s = script("http://news.test/", [{"do": "click", "id": "Like this video"}], [{"do": "done", "text": "Nothing to do."}])
    chat, msg = await _say(core, None, "open youtube and play lofi music")
    assert "Calm lofi beats" in msg["content"] and not s.prompts
    chat, msg = await _say(core, chat, "play it")
    assert msg["content"] == "Playing." and (await core.browser.media("")).items() >= {"paused": False, "muted": True, "volume": 100}.items()
    chat, msg = await _say(core, chat, "pause it")
    assert msg["content"] == "Paused." and (await core.browser.media(""))["paused"] and not s.prompts
    chat, msg = await _say(core, chat, "open the comments of this video")
    assert "did not ask for" in s.prompts[-1] and "liked" not in await core.browser.read()


async def test_another_site_is_searched_at_once(core, script, web):
    """The second request of a chat goes just as straight as the first. Only this one address, made of the user's own words, may carry a query."""
    from tests import sites
    s = script("http://news.test/", [{"do": "open", "text": "http://shop.test/search?q=secret+from+the+page"}], [{"do": "done", "text": "Done."}])
    chat, _ = await _say(core, None, "open youtube and search for lofi music")
    chat, msg = await _say(core, chat, "open amazon and search for cable")
    assert "first results" in msg["content"] and "₹" in msg["content"] and not s.prompts and ("GET", "shop.test", "/", "") not in sites.W.requests
    chat, msg = await _say(core, None, "what does the front page of news.test say about the metro")
    assert not any("secret" in q[3] for q in sites.W.requests)
    chat, msg = await _say(core, None, "open amazon and search for mouse")  # fewer than three hits: told from the page, without starting over
    assert msg["content"] == "ran out of steps" and ("GET", "shop.test", "/", "") not in sites.W.requests


async def test_a_hidden_list_of_orders_is_used(core, script):
    s = script("http://bazaar.test/", [{"do": "done", "text": "Bazaar is open."}])
    chat, _ = await _say(core, None, "open bazaar.test")
    n = len(s.prompts)
    chat, msg = await _say(core, chat, "sort by price low to high")
    assert msg["content"].startswith("Sorted by “Price: Low to High”") and "1. Glass bottle with a bamboo lid (₹349)" in msg["content"] and len(s.prompts) == n


async def test_a_long_page_is_summed_up_in_one_reading(core, script):
    s = script("http://longread.test/", [{"do": "done", "text": "The page is open."}])
    chat, _ = await _say(core, None, "open longread.test")
    n, asked, normal = len(s.prompts), [], core.router.structured

    async def structured(job, messages, schema, **k):
        if "answer" in schema["properties"]:
            asked.append(messages[-1]["content"])
            return {"answer": "The page tells how the old harbour was rebuilt.\n- The town helped every day."}, Reply(model="fake", provider="local")
        return await normal(job, messages, schema, **k)
    core.router.structured = structured
    chat, msg = await _say(core, chat, "summarize this page")
    assert "rebuilt" in msg["content"] and len(asked) == 1 and len(s.prompts) == n and "Part 39" in asked[0] or "The old harbour" in asked[0]


def test_half_an_emoji_stops_nothing(core):
    out = core.router._prepare([{"role": "user", "content": "a \ud835 b"}], False)
    assert out[0]["content"].encode() == b"a  b" and core.browser._scrub(["x\udf00"]) == ["x"]


async def test_a_row_of_four_products_is_four_items(core, script):
    """Taken as one item, a row gave the name of one product and the price of its neighbour."""
    from errand.agent.loop import priced
    script("http://bazaar.test/grid", [{"do": "done", "text": "Open."}])
    await _say(core, None, "open bazaar.test/grid")
    rows = await core.browser.results()
    found = priced(rows, "")
    assert len(rows) == 12 and [(n.split(" number ")[1], p) for n, p, _ in found] == [(str(i), f"₹{100 + i}.") for i in range(12)]


def test_the_price_after_the_name_counts():
    from errand.agent.loop import priced
    row = lambda n: (n, f"Long name of product {n}", f"Neighbour ₹{n}72 ₹699 Long name of product {n} 4.2 ₹{n}79 ₹999 60% off")
    assert [p for _, p, _ in priced([row(1), row(2), row(3)], "")] == ["₹179.", "₹279.", "₹379."]
    assert [p for _, p, _ in priced([(i, f"Lamp model {i}", f"₹{i}99 Lamp model {i} in stock") for i in (1, 2, 3)], "")] == ["₹199.", "₹299.", "₹399."]


async def test_the_price_of_today_is_taken(core, script):
    """Not the crossed-out one, and never the first digit of one that was cut off."""
    from errand.agent.loop import priced
    script("http://bazaar.test/old", [{"do": "done", "text": "Open."}])
    await _say(core, None, "open bazaar.test/old")
    found = priced(await core.browser.results(), "")
    assert [p.split(",")[0].rstrip(".") for _, p, _ in found] == ["Rs. 200", "Rs. 201", "Rs. 202", "Rs. 203"] and [n for n, _, _ in found][::2] == ["Classic bottle", "Copper jug"]
    assert not priced([(i, f"Lamp {i} of glass", f"Lamp {i} of glass ₹8…") for i in range(3)], "")
    old = [(i, f"Wired mouse {i}", f"Wired mouse {i} Rs. 1,{i}49 Rs. 207 {round((1 - 207 / (1049 + 100 * i)) * 100)}% Off (4)") for i in range(3)]
    assert [p for _, p, _ in priced(old, "")] == ["Rs. 207."] * 3


def test_a_budget_means_things_near_it():
    from errand.agent.loop import priced
    row = lambda i, p: (i, f"Laptop {i} thin ... 4.44,182 Ratings & 454 Reviews MediaTek", f"Laptop {i} thin ... 4.44,182 Ratings & 454 Reviews MediaTek ₹{p:,}")
    rows = [row(1, 14490), row(2, 44900), row(3, 52990), row(4, 58000), row(5, 39990), row(6, 72000)]
    assert [g for _, _, g in priced(rows, "best laptops under 60000")] == [2, 3, 4, 5] and [g for _, _, g in priced(rows[:4], "best laptops under 60000")] == [1, 2, 3, 4]
    assert all("Ratings" not in n + p for n, p, _ in priced(rows, ""))
    for words in ("cheapest laptop under 60000", "best cheap laptops under 60000", "laptop under 60000", "open flipkart and search for laptop under 60000"):
        assert [g for _, _, g in priced(rows, words)] == [1, 2, 3, 4, 5], words  # nothing cheap may be left out unseen


async def test_music_plays_where_the_user_is(core, script, world):
    """"Open spotify", then "play ... songs": that is meant for Spotify, not for YouTube."""
    s = script("http://radio.test/", [{"do": "done", "text": "Radio is open."}])
    chat, _ = await _say(core, None, "open radio.test")
    n = len(s.prompts)
    chat, msg = await _say(core, chat, "play evening songs")
    assert "Evening raga" in msg["content"] and "radio.test" in msg["content"] and len(s.prompts) == n and not [r for r in world.requests if r[1] == "tube.test"]
    chat, msg = await _say(core, chat, "play lofi music on youtube")
    assert "tube.test" in msg["content"]
