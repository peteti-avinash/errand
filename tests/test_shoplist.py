"""Lists of things to buy, straight from the shops' own lists, and the messages that change them. The cases are the user's own chat of 25 December 2026, which ended with motorcycles."""
import asyncio

import pytest

from errand import buys, shoplist
from errand.agent import loop as L
from errand.agent.loop import Finished, Run
from errand.agent.tools import liked

STRIX = "check for best laptop on rog strix on the best price acc to specs list top 10"


@pytest.mark.parametrize("text,want", [
    ("Find the three best-rated laptop stands under ₹2,000 and compare them", ("laptop stands", 3, 2000, "rating")), (STRIX, ("rog strix laptop", 10, 0, "value")), ("cheapest 5 mechanical keyboards on amazon", ("mechanical keyboards", 5, 0, "price")),
    ("which laptop is best for gaming under 80k", ("gaming laptop", 5, 80000, "")), ("top 5 running shoes for men under 3000", ("running shoes for men", 5, 3000, "")), ("top 10 hp laptops with 16gb ram between 80k and 1.2 lakh", ("hp laptops", 10, 120000, ""))])
def test_what_is_asked_for(text, want):
    x = shoplist.read(text)
    assert (x["thing"], x["n"], x["max"], x["by"]) == want


@pytest.mark.parametrize("text", ["top 10 best under 2lakths", "suggest a good laptop", "best phone under 15000 with good camera", "best bikes under 2 lakh", "top 10 movies", "best hotel under 3000 in goa", "my laptop is slow", "how much ram does a laptop need", "open the best laptop", "top 10 laptop brands",
                                  "write a list of top 10 laptops", "compare the price of iphone 17 on amazon and flipkart", "tell me when laptops drop under 50000", "laptop repair near me best"])
def test_what_is_no_list_to_buy(text):
    assert shoplist.read(text) is None


def test_a_message_that_changes_the_list():
    had = shoplist.read(STRIX)
    now = lambda t: (r := shoplist.read(t, had)) and (shoplist.called(r), r["n"], r["shops"])
    assert now("top 10 best under 2lakths") == ("ROG Strix laptops under ₹2,00,000", 10, []) and now("from amazon and flipkart") == ("ROG Strix laptops", 10, ["amazon", "flipkart"])
    assert now("only 32gb ram")[0] == "ROG Strix laptops with 32gb ram" and now("what about dell")[0] == "Dell laptops" and now("top 5")[1] == 5 and now("show me best phones under 20000")[0] == "phones under ₹20,000"
    assert shoplist.read("cheapest first", had)["by"] == "price"
    for t in ("which one will you choose", "thanks", "what is the capital of france", "best movies", "is it good for gaming", "open the second one", "top 10 bikes under 2 lakh", "latest news"):
        assert shoplist.read(t, had) is None, t


def test_after_something_else_the_list_is_forgotten():
    m = lambda *ts: [{"role": "user", "content": t, "meta": {}} for t in ts]
    assert shoplist.so_far(m(STRIX, "from amazon and flipkart"))["thing"] == "rog strix laptop" and shoplist.so_far(m(STRIX, "latest news")) is None and shoplist.so_far([]) is None
    assert shoplist.vague("top 10 best under 2 lakhs") and not shoplist.vague("top 10 best phones under 2 lakhs") and not shoplist.vague("top 10 movies")


def test_what_is_inside():
    s = shoplist.specs
    assert s("ASUS ROG Strix G16 AMD Ryzen 9 16 Core 8940HX - (16 GB/1 TB SSD/Windows 11 Home/8 GB Graphics/NVIDIA GeForce RTX 5060") == {"gpu": "RTX 5060", "cpu": "Ryzen 9 8940HX", "ram": 16, "ssd": "1 TB"}
    assert s("HP Omen 16, Intel Core Ultra 7 255H, 8GB RTX 5050, 24GB DDR5(Upgradeable) 1TB SSD") == {"gpu": "RTX 5050", "cpu": "Ultra 7 255H", "ram": 24, "ssd": "1 TB"}
    assert s("HP Victus Intel Core i5 14th Gen 14450HX - (24 GB/512 GB SSD/RTX 4050")["cpu"] == "i5-14450HX"
    assert liked("GOBOULT Z40 4.1(5,18,866) ₹1,099") == (4.1, 518866) and liked("TRIGGR 4(1,07,486) ₹1,499") == (4.0, 107486) and liked("Core 5(210) laptop") == (0.0, 0)


async def _list(core, monkeypatch, q, where, had=None, meanwhile=()):
    monkeypatch.setattr(L, "results_at", lambda shop, words: f"http://bazaar.test/{where[shop]}?q=x" if shop in where else "")
    monkeypatch.setattr(L, "home", lambda: "in")
    await core.browser.start()
    run = Run(core, None, q, q, clean=False, words=q)
    run.shop_ask = shoplist.read(q, had)
    run.unread, run.heard = list(meanwhile), list(meanwhile)
    try:
        await run.by_shoplist()
    except Finished as e:
        return run, e.text
    return run, ""


BOTH = {"flipkart": "laps-f", "amazon": "laps-a"}


async def test_ten_rog_strix_laptops(core, monkeypatch):
    run, said = await _list(core, monkeypatch, STRIX, BOTH)
    assert "Victus" not in said and "LOQ" not in said and "backpack" not in said and "Flipkart's Choice" not in said and "Add to Compare" not in said
    assert "You asked for 10" in said and said.count("RTX 5070 Ti / 16 GB") == 1 and "the same on bazaar.test" not in said  # in both shops, but one line
    assert run.shop_told["thing"] == "rog strix laptop" and run.usage["calls"] == 0


async def test_then_under_two_lakh(core, monkeypatch):
    run, said = await _list(core, monkeypatch, "top 10 best under 2lakths", BOTH, had=shoplist.read(STRIX))
    assert said.startswith("The only one is the **ASUS ROG Strix G16") and "₹1,99,999" in said
    assert "Just over" in said and "Other laptops" in said, said
    near, others = said.split("**Just over your limit**")[1].split("**Other laptops under ₹2,00,000")
    assert "G17" in near and "₹2,07,990" in near and "Omen" in others and "Victus" in others and "₹2," not in others.replace("₹2,00,000", "")
    pick = buys.again("which one would you choose?", run.bought)[0]
    assert "If it has to be one of the ROG Strix laptops, take the **ASUS ROG Strix G16" in pick


async def test_said_while_the_list_is_made(core, monkeypatch):
    run, said = await _list(core, monkeypatch, STRIX, BOTH, meanwhile=("from amazon and flipkart", "top 10 best under 2lakths"))
    assert said.startswith("The only one is the **ASUS ROG Strix G16") and not run.unread and not run.heard


async def test_earbuds_that_do_not_say_so(core, monkeypatch):
    _, said = await _list(core, monkeypatch, "suggest 5 good earbuds under 2000 from flipkart", {"flipkart": "small-f"})
    rows = [line for line in said.split("\n") if line.startswith("| ") and line[2].isdigit()]
    assert "GOBOULT Z40" in rows[0] and "PTron" in rows[1] and "Wukong" in rows[2] and "smartwatch" not in said and "airpods" not in said


async def test_a_question_without_a_thing_is_asked_back(core):
    chat = core.send(None, "top 10 best under 2 lakhs")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert m["content"].startswith("The best of what?") and "Top 10 laptops under 2 lakhs" in m["meta"]["tries"]


async def test_the_chat_passes_it_on(core, monkeypatch):
    ran = []

    async def browse(chat, task, said, *a, **k):
        ran.append((k.get("shop") or {}).get("thing"))
        core.add_message(chat, "assistant", "a list", **({"shop": k["shop"]} if k.get("shop") else {}))
        return "done"
    monkeypatch.setattr(core, "_browse", browse)

    async def ask(chat, text):
        chat = core.send(chat, text)
        await asyncio.wait_for(core.turns[chat], 20)
        return chat
    chat = await ask(None, STRIX)
    await ask(chat, "top 10 best under 2lakths")
    assert ran == ["rog strix laptop"] * 2
    await ask(chat, "latest news")
    await ask(chat, "top 5")
    assert ran[2:3] == [None] and "rog strix laptop" not in ran[2:]  # the news is what was talked about last


@pytest.mark.parametrize("text,name", [("best laptop for college under 60000", "laptops for college under ₹60,000"), ("best laptops for students under 60000", "laptops for studies under ₹60,000"), ("suggest a good student laptop under 50k", "laptops for studies under ₹50,000"),
                                       ("which laptop is best for programming under 80k", "laptops for programming under ₹80,000"), ("good hp laptop for office work under 70k", "HP laptops for office work under ₹70,000")])
def test_a_laptop_for_every_day(text, name):
    """This went to old blogs, with the prices of last year."""
    x = shoplist.read(text)
    assert shoplist.called(x) == name and x["by"] == "everyday"
    assert shoplist.read("cheapest first", x)["by"] == "price" and shoplist.called(shoplist.read("under 45000", x)) == name.split(" under")[0] + " under ₹45,000"
    assert shoplist.read(shoplist.whole(x))["use"] == x["use"]


def test_what_counts_every_day():
    e = lambda **s: shoplist.everyday(s)
    assert e(cpu="i5-1335U", ram=16, ssd="512 GB") > e(cpu="i5-1135G7", ram=16, ssd="512 GB") > e(cpu="Ryzen 5 3500U", ram=8, ssd="256 GB")
    assert e(cpu="i5-1135G7", ram=16) > e(cpu="Ryzen 5 7520U", ram=16) and e(cpu="Ryzen 5 7535HS", ram=16) > e(cpu="Ryzen 5 7520U", ram=16)
    assert e(cpu="i5-1335U", ram=16, ssd="512 GB") == e(cpu="i5-1335U", ram=16, ssd="512 GB", gpu="RTX 3050") > e(cpu="i5", ram=16, ssd="512 GB")


async def test_a_laptop_for_college_from_the_shops(core, monkeypatch):
    run, said = await _list(core, monkeypatch, "best laptop for college under 100000", BOTH)
    rows = [line for line in said.split("\n") if line.startswith("| ") and line[2].isdigit()]
    assert said.startswith("For college I would take the **HP 15 (i5-1335U)** at ₹62,990") and len(rows) >= 4 and "Aspire Lite" in rows[3] and "how heavy" in said
    again = shoplist.sorted_again(run.shop_told, run.bought["rows"], "")
    assert again.startswith("What I would take for college first, the same list") and again.index("HP 15") < again.index("Aspire Lite")
    assert "take the **HP 15" in buys.again("which one would you choose?", run.bought)[0]


def test_a_used_one_is_not_shown_as_a_new_one():
    x = shoplist.read("best laptop for college under 60000")
    assert not shoplist.fits("DELL Latitude ( Renewed ) 5420 Intel Core i7 11th Gen (16 GB/256 GB SSD", "", "", x) and shoplist.fits("DELL 15 Intel Core i5 1334U (16 GB/512 GB SSD", "", "", x)


@pytest.mark.parametrize("text,name,by", [("laptops for video editing under 1 lakh", "laptops for video editing under ₹1,00,000", "specs"), ("best phone for my mother under 15000 with good battery", "phones under ₹15,000", "battery"), ("laptops under 60000 from flipkart", "laptops under ₹60,000", ""),
                                          ("laptop for my son for college under 50000", "laptops for college under ₹50,000", "everyday"), ("best earbuds with good battery life under 2000", "earbuds under ₹2,000", "battery")])
def test_for_whom_and_for_what(text, name, by):
    """These were answered from memory, with phones of four years ago, and with the question which country this is."""
    x = shoplist.read(text)
    assert shoplist.called(x) == name and x["by"] == by


@pytest.mark.parametrize("text", ["phones under 10000 are bad", "my laptop cost me under 50000", "laptop prices under 60000 rose", "best video for laptop repair"])
def test_no_wish(text):
    assert shoplist.read(text) is None


def test_a_big_battery_first():
    row = lambda name, mah, stars, many: {"name": name, "title": name, "cost": 12000, "price": "₹12,000", "site": "a.test", "url": "http://a.test/", "stars": stars, "many": many, "spec": {}, "inside": "", "has": "", "fig": {"battery": mah} if mah else {}}
    rows = shoplist.ranked([row("A", 5000, 4.5, 9000), row("B", 7000, 4.1, 9000), row("C", 0, 4.6, 9000), row("D", 7000, 4.4, 9000)], "battery")
    assert [r["name"] for r in rows] == ["D", "B", "A", "C"]
    said = shoplist.written(shoplist.read("best phone under 15000 with good battery"), "battery", rows, [], [], 4, "a.test")
    assert said.startswith("A big battery and good ratings: the **D** at ₹12,000, with 7,000 mAh.")


def test_one_phone_in_two_colours_is_one_line():
    row = lambda has, cost, many: {"name": "Lava N2 Lite", "title": "Lava N2 Lite", "cost": cost, "price": "₹1", "site": "a.test", "stars": 3.8, "many": many, "spec": {}, "inside": "", "has": has}
    assert len(shoplist.merged([row("Nilgiri Blue, 3 GB RAM", 9299, 484), row("Kolar Gold, 3 GB RAM", 9299, 484), row("Kolar Gold, 4 GB RAM", 9999, 484)])) == 2


def test_editing_videos_needs_a_graphics_chip():
    assert shoplist.words(shoplist.read("laptops for video editing under 1 lakh")) == "gaming laptops" and shoplist.words(shoplist.read("hp laptop for autocad under 1 lakh")) == "hp gaming laptop" and shoplist.words(shoplist.read("best laptop for college under 60000")) == "laptop"


async def test_a_battery_that_the_shops_do_not_print(core, monkeypatch):
    """Only the weakest phones had the figure, and came first because of it."""
    run, said = await _list(core, monkeypatch, "suggest 5 earbuds with good battery under 2000 from flipkart", {"flipkart": "small-f"})
    assert "GOBOULT Z40" in said.split("\n")[0] and "only for a few of them" in said and run.next_try[0] == "Which one has the best battery?"


@pytest.mark.parametrize("one,many", [("phone", "phones"), ("tv", "tvs"), ("tablet", "tablets"), ("monitor", "monitors"), ("mic", "mics")])
def test_one_or_many_is_the_same_wish(one, many):
    """"Best phone under 15000" lost every Samsung, Realme and Poco, and "phones" did not."""
    name = {"phone": "Samsung Galaxy F07 (Green, 64 GB)", "tv": "Samsung 108 cm (43 inch) Ultra HD 4K", "tablet": "Samsung Galaxy A11+ Wi-Fi", "monitor": "LG 24MR400 IPS 100Hz", "mic": "BOYA BY-M1"}[one]
    assert shoplist.fits(name, name, "", shoplist.read(f"best {one} under 15000")) and shoplist.fits(name, name, "", shoplist.read(f"best {many} under 15000"))
    assert not shoplist.fits("Foldable stand for desk", "Foldable stand for desk", "", shoplist.read("best phone stand under 1000"))


def test_a_phone_with_keys_only_when_it_is_wanted():
    name = "Nokia 105 Single SIM, Keypad Mobile Phone 32 MB RAM"
    fits = lambda q: shoplist.fits(name, name, "", shoplist.read(q))
    assert not fits("best phone under 20000") and fits("best keypad phone under 3000") and fits("best phone under 2000")


@pytest.mark.parametrize("text,thing", [("best camera under 50000", "camera"), ("best mic under 3000", "mic"), ("best phone with good camera under 20000", None), ("phone with the best camera under 20000", None)])
def test_cameras_and_phones_with_one(text, thing):
    x = shoplist.read(text)
    assert (x and x["thing"]) == thing


async def test_a_shop_that_is_too_busy(core, monkeypatch):
    """Amazon said "503, rush hour". Nothing in the answer said that it was missing."""
    run, said = await _list(core, monkeypatch, "top 3 laptops under 130000", {"flipkart": "laps-f", "amazon": "busy"})
    assert "Amazon did not show its list just now" in said and "Victus" in said
    opened = [s for s in core.db.all("SELECT data FROM steps") if "did not show its list" in s["data"]]
    assert len(opened) <= 1
