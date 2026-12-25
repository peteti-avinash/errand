"""One price in several shops, and moving about in a video."""
import asyncio

import pytest

from errand.agent import loop as L
from errand.agent.loop import Finished, Run
from errand.agent.tools import as_time, for_the_browser, price_in_shops, same_thing, seek_wish, storage


@pytest.mark.parametrize("text,thing,shops", [("compare the price of sony wh-1000xm5 on amazon and flipkart", "sony wh-1000xm5", ["amazon", "flipkart"]), ("is iphone 17 cheaper on flipkart or amazon?", "iphone 17", ["flipkart", "amazon"]),
    ("which is cheaper amazon or flipkart for boat airdopes 141", "boat airdopes 141", ["amazon", "flipkart"]), ("price of ps5 on amazon vs flipkart", "ps5", ["amazon", "flipkart"]), ("order iphone 17 from amazon or flipkart whichever is cheaper", "iphone 17", ["amazon", "flipkart"]), ("what's the price of samsung s26 on amazon and flipkart", "samsung s26", ["amazon", "flipkart"])])
def test_what_is_compared(text, thing, shops):
    assert price_in_shops(text) == (thing, shops) and for_the_browser(text)


def test_what_is_no_comparison_of_prices(monkeypatch):
    for t in ("compare amazon and flipkart", "compare amazon and flipkart share price", "cheapest flight to goa", "price of ps5 on amazon", "open amazon and compare the price of iphone 17 with flipkart and tell me", "compare iphone 17 and samsung s26 price on amazon and flipkart", "compare the prices of these two", "is it cheaper on flipkart or amazon"):
        assert price_in_shops(t) is None, t


def test_the_same_product():
    assert same_thing("Sony WH1000XM5 Wireless Headphones", "sony wh-1000xm5") and same_thing("Apple iPhone 17 (Black, 256 GB)", "iphone 17") and same_thing("Case for iPhone 17", "iphone 17 case")
    assert not any(same_thing(n, t) for n, t in (("Case for Sony WH-1000XM5", "sony wh-1000xm5"), ("Sony WH-1000XM4", "sony wh-1000xm5"), ("Sony WH1000XM5 (Renewed)", "sony wh-1000xm5"), ("Apple iPhone 17 Pro Max", "iphone 17"), ("Apple iPhone 17e 256 GB", "iphone 17"), ("Apple iPhone 17 512 GB: 15.93 cm", "iphone 15"), ("Apple iPhone 16 with A17 chip", "iphone 17")))
    assert same_thing("PlayStation5 Console", "ps5") and same_thing("Sony PS5 Slim", "playstation 5") and same_thing("Samsung 138 cm (55 inch) TV", "samsung tv 55 inch")


async def _compare(core, monkeypatch, where, thing="sony wh-1000xm5"):
    monkeypatch.setattr(L, "results_at", lambda shop, words: f"http://bazaar.test/{where[shop]}" if shop in where else "")
    await core.browser.start()
    q = "compare the price of sony wh-1000xm5 on amazon and flipkart"
    run = Run(core, None, q, q, clean=False, words=q)
    try:
        await run.compare_shops(thing, ["amazon", "flipkart"])
    except Finished as e:
        return run, e.text
    return run, ""


async def test_the_cheaper_shop(core, monkeypatch):
    run, said = await _compare(core, monkeypatch, {"amazon": "shop-a", "flipkart": "shop-b"})
    assert "is cheaper by ₹2,000.**" in said and "1. **Sony WH-1000XM5 Headphones** on bazaar.test (₹24,990)" in said and "(₹26,990)" in said and [x["url"].rsplit("test", 1)[1] for x in run.links] == ["/shop-b/0", "/shop-a/1"]


async def test_only_one_shop_has_it(core, monkeypatch):
    _, said = await _compare(core, monkeypatch, {"amazon": "shop-c", "flipkart": "shop-b"})
    assert said.startswith("I found it only on bazaar.test.") and "Not found on Amazon." in said
    run, said = await _compare(core, monkeypatch, {"amazon": "shop-c"})
    assert not said and "did not see it" in run.history[-1]  # then the usual way


@pytest.mark.parametrize("text,wish", [("skip to 10 minutes", ("to", 600)), ("go to 10:30", ("to", 630)), ("jump to 1:02:03", ("to", 3723)), ("skip 30 seconds", ("by", 30)), ("go back 10 seconds", ("by", -10)), ("rewind 1 minute", ("by", -60)),
    ("play from 5 minutes", ("to", 300)), ("play at 1.5x", ("speed", 1.5)), ("normal speed", ("speed", 1)), ("slower", ("faster", -.25)), ("restart the video", ("to", 0)), ("skip to 1 hour 5 minutes", ("to", 3900)),
    ("go 10 minutes back", ("by", -600)), ("10 seconds ahead", ("by", 10)), ("rewind", ("by", -10)), ("fast forward", ("by", 10)), ("play it again", ("to", 0)), ("3 times speed", ("speed", 3)), ("3 times", None),
    ("go back", None), ("go to amazon", None), ("skip", None), ("play 5 songs", None), ("go to 5 minutes crafts", None), ("play at 50x", None)])
def test_where_to_go_in_a_video(text, wish):
    assert seek_wish(text) == wish


async def test_the_player_moves(core):
    b = core.browser
    await b.start()
    await b.open("http://shop.test/")
    # a silent sound of 100 seconds, made here
    await b.tab.page.evaluate("""() => { const n = 800000, d = new DataView(new ArrayBuffer(44 + n)), w = (o, s) => [...s].forEach((c, i) => d.setUint8(o + i, c.charCodeAt(0)));
        w(0, 'RIFF'); d.setUint32(4, 36 + n, true); w(8, 'WAVEfmt '); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true); d.setUint32(24, 8000, true); d.setUint32(28, 8000, true); d.setUint16(32, 1, true); d.setUint16(34, 8, true); w(36, 'data'); d.setUint32(40, n, true);
        const a = document.createElement('audio'); a.controls = true; a.src = URL.createObjectURL(new Blob([d], { type: 'audio/wav' })); document.body.prepend(a); return new Promise(r => a.onloadedmetadata = r) }""")

    async def say(words):
        run = Run(core, None, words, words, clean=False, words=words)
        await run.look_again()
        with pytest.raises(Finished) as e:
            await run.quick_media()
        await asyncio.sleep(0.1)
        return e.value.text
    assert await say("skip to 50 seconds") == "Now at 0:50 of 1:40." and await say("go back 20 seconds") == "Now at 0:30 of 1:40." and await say("skip to 10 minutes") == "It is only 1:40 long."
    assert await say("play at 1.5x") == "Playing at 1.5× speed." and await say("faster") == "Playing at 1.75× speed." and await say("restart") == "Now at 0:00 of 1:40."
    await b.tab.page.evaluate("document.body.insertAdjacentHTML('beforeend', `<button aria-label='Next page'>x</button><button aria-label='Next song' onclick=\"document.title='Second song - YouTube'\">n</button>`)")
    assert await say("next song") == "Now playing **Second song**."
    await b.tab.page.evaluate("document.body.classList.add('ad-showing')")
    assert "advert" in await say("skip 10 seconds")


def test_times_as_a_player_shows_them():
    assert (as_time(62), as_time(3723), as_time(5)) == ("1:02", "1:02:03", "0:05")


async def test_only_the_same_size_is_compared(core, monkeypatch):
    """A phone with 256 GB was "cheaper by 30,890" than one with 512 GB."""
    _, said = await _compare(core, monkeypatch, {"amazon": "phone-a", "flipkart": "phone-b"}, "iphone 17")
    assert "is cheaper by ₹1,900.**" in said and "(₹89,100)" in said and "(₹91,000)" in said
    _, said = await _compare(core, monkeypatch, {"amazon": "phone-c", "flipkart": "shop-a"}, "iphone 17")
    assert said.startswith("I found it only on")
    # one shop starts with 512 GB and the other with 256: it searches once more, with the size
    monkeypatch.setattr(L, "results_at", lambda shop, words: "http://bazaar.test/" + ("phone-c" if shop == "amazon" else "phone-b" if "512" in words else "phone-d"))
    run = Run(core, None, "x", "x", clean=False, words="x")
    with pytest.raises(Finished) as e:
        await run.compare_shops("iphone 17", ["amazon", "flipkart"])
    assert "is cheaper by ₹10,890.**" in e.value.text and "(₹1,09,100)" in e.value.text or "is cheaper by ₹10,890.**" in e.value.text and "(₹109,100)" in e.value.text
    assert storage("8 GB RAM | 256 GB ROM") == "256 GB" and storage("1 TB, 16 GB") == "1 TB" and storage("Headphones") == "" and storage("8 GB RAM") == ""


async def test_buying_is_not_done_by_comparing(core, monkeypatch):
    monkeypatch.setattr(L, "results_at", lambda shop, words: f"http://bazaar.test/{'shop-a' if shop == 'amazon' else 'shop-b'}")
    await core.browser.start()
    q = "order sony wh-1000xm5 from amazon or flipkart whichever is cheaper"
    run = Run(core, None, q, q, clean=False, words=q)
    with pytest.raises(Finished) as e:
        await run.compare_shops(*price_in_shops(q))
    assert "Nothing is ordered yet." in e.value.text and "is cheaper by ₹2,000.**" in e.value.text


@pytest.mark.parametrize("text", ["play arijit singh songs on youtube", "play some lofi music", "play lofi on spotify", "play believer song"])
def test_playing_needs_the_browser(text):
    assert for_the_browser(text)


def test_what_is_no_order_to_play():
    assert not any(for_the_browser(t) for t in ("play a game with me", "how do i play chess", "what role does music play in films", "play the second one"))
