"""Weak spots found by chatting about everything: reminders that did not move, two facts in one note, Telugu that got English, travel sites that let nobody in."""
import datetime as dt

import httpx
import pytest

from errand import facts, flights, here, loops, shoplist, totals, tubename, versus, weather
from errand.agent.mixed import typed
from errand.agent.tools import CHANGED, apart, for_the_browser, meal, price_in_shops, recommends, tidied, without_offers

NOW = dt.datetime(2026, 12, 26, 1, 20)
MONTHLY, DAILY = {"every": 30 * 86400, "at": "09:00", "day": "m1"}, {"every": 86400, "at": "08:00", "day": None}


@pytest.mark.parametrize("text,at,day", [("change it to 2nd", "09:00", "m2"), ("make it the 5th", "09:00", "m5"), ("make it 8 pm", "20:00", "m1"), ("no, change the time to 7:30 am", "07:30", "m1"), ("make it the 5th at 8 pm", "20:00", "m5"), ("make it monday", "09:00", "monday")])
def test_a_part_of_a_reminder_changes(text, at, day):
    x = loops.partly(text, MONTHLY)
    assert (x["at"], x["day"]) == (at, day) and loops.changes(x)


@pytest.mark.parametrize("text", ["make it shorter", "change it to telugu", "make it 5", "change it to the 1st", "what if it is the 2nd", "make it a poem about the 2nd"])
def test_what_changes_no_reminder(text):
    assert loops.partly(text, MONTHLY) is None and loops.partly("change it to 2nd", DAILY) is None and loops.partly("make it 8 pm", {"every": 0, "at": None, "day": None}) is None


async def test_the_reminder_really_moves(core, script):
    chat = core.send(None, "remind me to pay rent on 1st of every month")
    await core.turns[chat]
    core.send(chat, "change it to 2nd")
    await core.turns[chat]
    assert core.db.one("SELECT day FROM loops")["day"] == "m2" and "on the 2nd" in core.messages(chat)[-1]["content"] and core.db.one("SELECT COUNT(*) n FROM loops")["n"] == 1


@pytest.mark.parametrize("fact,parts", [("My name is arjun and i am vegetarian", ["My name is arjun", "I am vegetarian"]), ("I like tea and coffee", ["I like tea and coffee"]), ("I live in Pune, i work at a bank and my dog is called Bruno", ["I live in Pune", "I work at a bank", "My dog is called Bruno"]), ("Remember the milk and i am late", ["Remember the milk and i am late"])])
def test_two_facts_are_two_notes(fact, parts):
    assert apart(fact) == parts


def test_one_fact_goes_without_the_other(core):
    core._keep_fact(core.db.run("INSERT INTO chats(title,created,updated) VALUES('x',1,1)"), "My name is arjun and i am vegetarian")
    assert {r["text"] for r in core.db.all("SELECT text FROM memories")} == {"My name is arjun", "I am vegetarian"}


@pytest.mark.parametrize("text,before,lang", [("naku oka joke cheppu", [], "Telugu"), ("inkoti", ["naku oka joke cheppu"], "Telugu"), ("mujhe ek kahani sunao", [], "Hindi"), ("aur ek", ["mujhe ek joke sunao"], "Hindi"), ("what is a joke", [], ""), ("ok thanks", ["naku oka joke cheppu"], ""), ("what does naku oka mean, translate it", [], ""), ("the main thing is a kal bench", [], "")])
def test_the_language_behind_english_letters(text, before, lang):
    assert typed(text, before) == lang


@pytest.mark.parametrize("text,yes", [("suggest a dinner for tonight", True), ("what should i cook with egg and tomato", True), ("what can i eat for breakfast", True), ("best dinner places near me", False), ("suggest a dinner in Goa", False), ("order dinner from swiggy", False)])
def test_what_to_cook_is_for_the_head(text, yes):
    assert meal(text) == yes and not (yes and recommends(text))


@pytest.mark.parametrize("text,out", [("bst fone undr 15k", "best phone under 15k"), ("remaind me tmrw at 6", "remind me tomorrow at 6")])
def test_more_slips(text, out):
    assert tidied(text) == out


@pytest.mark.parametrize("text,a,b,day", [("flights from hyderabad to goa next friday", "hyderabad", "goa", "2027-01-01"), ("cheapest flight from mumbai to delhi tomorrow", "mumbai", "delhi", "2026-12-27"), ("price of flight tickets from hyderabad to goa on 5 jan", "hyderabad", "goa", "2027-01-05"), ("hyderabad to goa flights", "hyderabad", "goa", "")])
def test_flights(text, a, b, day):
    q = flights.read(text, NOW.date())
    assert q == {"a": a, "b": b, "day": day} and (day in flights.address(q)) and "google.com/travel/flights" in flights.address(q)


@pytest.mark.parametrize("text", ["is my flight delayed", "book a flight from pune to delhi", "return flights from pune to delhi", "how long is the flight from pune to delhi", "trains from pune to delhi"])
def test_other_questions_about_flights(text):
    assert flights.read(text, NOW.date()) is None


@pytest.mark.parametrize("text,q", [("hotels in goa under 3000 for 2 nights", {"place": "goa", "max": 3000, "nights": 2, "day": ""}), ("find a hotel in vizag from 5 jan for 3 nights", {"place": "vizag", "max": 0, "nights": 3, "day": "2027-01-05"}), ("cheap hotels in ooty under 2k", {"place": "ooty", "max": 2000, "nights": 0, "day": ""}),
                                    ("best hotels in goa", None), ("hotels near me under 2000", None), ("book a hotel in goa tomorrow", None), ("room temperature in pune today", None)])
def test_hotels(text, q):
    assert flights.stay(text, NOW.timestamp()) == q


def test_the_search_for_rooms_is_filled_in():
    q = flights.stay("find a hotel in vizag from 5 jan for 3 nights under 3000", NOW.timestamp())
    url = flights.rooms(q)
    assert "ss=Vizag" in url and "checkin=2027-01-05&checkout=2027-01-08" in url and "INR-min-3000" in url and flights.called_stay(q) == "Vizag, up to 3,000 a night, from Tuesday 5 January, 3 nights"


async def test_a_travel_site_that_lets_nobody_in(core, monkeypatch):
    from errand.agent.loop import Finished, Run
    monkeypatch.setattr(flights, "address", lambda q, cur="INR": "http://news.test/")
    monkeypatch.setattr(flights, "rooms", lambda q, cur="INR": "http://news.test/")
    await core.browser.start()
    run = Run(core, None, "x", "x", clean=False, words="x")
    with pytest.raises(Finished, match="The search is filled in"):
        await run.by_flight(flights.read("flights from pune to goa tomorrow"))
    with pytest.raises(Finished, match="The search is filled in"):
        await run.by_hotel(flights.stay("hotels in goa under 3000"))
    assert run.links[0]["url"] == "http://news.test/"


@pytest.mark.parametrize("text,name", [("is the youtube name quietquill taken", "quietquill"), ("is @mkbhd taken on youtube", "mkbhd"), ("is quietquill available as a youtube name", "quietquill"), ("is the youtube channel name Quiet Quill available", "QuietQuill"), ("is sholay available on youtube", ""), ("is youtube down", "")])
def test_which_youtube_name(text, name):
    assert tubename.read(text) == name


async def test_is_the_youtube_name_free():
    site = httpx.MockTransport(lambda r: httpx.Response(200, text="<title>Quiet Quill - YouTube</title>") if r.url.path == "/@quietquill" else httpx.Response(200, text="<title>YouTube</title>") if r.url.path == "/@odd" else httpx.Response(404))
    assert "is taken" in await tubename.answer("quietquill", site) and "“Quiet Quill”" in await tubename.answer("quietquill", site)
    assert "looks free" in await tubename.answer("nobodyhasit", site) and await tubename.answer("odd", site) == ""


def test_what_is_left_follows_the_total():
    table = "| Item | Budget |\n|---|---|\n| Food | ₹3,000 |\n| Cake | ₹900 |\n| Decorations | ₹1,200 |\n| Plates | ₹400 |\n| Games | ₹250 |\n| Gifts | ₹900 |\n| Misc | ₹350 |\n| **Total** | **₹6,950** |\n\n**Leftover:** ₹3,050 (buffer)"
    out = totals.right(table, "a party for 15 people with 10000 budget")
    assert "₹7,000" in out and "**Leftover:** ₹3,000" in out
    assert "₹3,000 (buffer)" in totals.right(table.replace("6,950", "7,000").replace("3,050", "3,000"), "10000")


def test_the_umbrella_is_about_the_same_place():
    last = weather.read("what is the weather this weekend in hyderabad")
    assert weather.read("should i carry an umbrella", last) == {"place": "hyderabad", "when": "this weekend"} and weather.read("is it cold in delhi", last)["place"] == "delhi" and weather.read("should i carry an umbrella")["place"] == ""


def test_a_document_goes_before_program_files(tmp_path):
    for f in ("src/resume.go", "src/resume_test.py", "_gocache/resume.pdf", "Documents/My resume.pdf"):
        (tmp_path / f).parent.mkdir(exist_ok=True)
        (tmp_path / f).write_text("x")
    assert [f["name"] for f in here.find(tmp_path, {"x": ["resume"]})] == ["My resume.pdf"]
    (tmp_path / "Documents/My resume.pdf").unlink()
    assert {f["name"] for f in here.find(tmp_path, {"x": ["resume"]})} == {"resume.go", "resume_test.py"}


@pytest.mark.parametrize("text,thing", [("samsung s26 price", "samsung s26"), ("price of iphone 17", "iphone 17"), ("how much does redmi note 15 cost", "redmi note 15"), ("sony wh-1000xm5 price in india", "sony wh-1000xm5"), ("samsung share price", None), ("second hand iphone 13 price", None), ("petrol price today", None), ("price of samsung s26 vs iphone 17", None)])
def test_the_price_of_one_product(monkeypatch, text, thing):
    monkeypatch.setattr("errand.agent.tools.home", lambda: "in")
    got = price_in_shops(text)
    assert (got and got[0]) == thing


def test_earbuds_need_not_say_that_they_have_no_wire():
    x = shoplist.read("best wireless earbuds under 2000 on flipkart")
    assert shoplist.fits("boAt Airdopes 219", "boAt Airdopes 219, 40 Hours Battery 4.1(52,168) ₹1,159", "http://a.test/boat-airdopes-219/p/1", x)
    assert not shoplist.fits("boAt Bassheads 100", "boAt Bassheads 100 Wired Headset 4.1(9,000) ₹399", "http://a.test/boat-bassheads-100-wired/p/1", x)


async def test_a_busy_wikipedia_is_no_crash():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"error": {"code": "ratelimited"}}))) as c:
        assert await versus.look_up(c, "phone that nobody kept") is None


def test_the_fact_reader_takes_the_whole_question():
    assert facts.read("What is the population of Canberra?")["x"].casefold() == "canberra"


@pytest.mark.parametrize("text,yes", [("cancel my netflix subscription", True), ("turn off my amazon prime auto renewal", True), ("how do i cancel my netflix subscription", False), ("cancel my appointment", False), ("stop the timer", False)])
def test_ending_a_subscription_is_an_errand(text, yes):
    assert for_the_browser(text) == yes


@pytest.mark.parametrize("text,yes", [("explain gst in simple words", True), ("what is the gst on phones", True), ("gst rates", True), ("my gst number is lost", False)])
def test_what_changed_since_the_model_learned(text, yes):
    assert any(rx.search(text) for rx, _ in CHANGED) == yes


def test_a_quiz_leaves_out_the_offer():
    assert without_offers("Bonjour, merci.\n\nSay them out loud.\nShall I make a 6-week plan? And shall I look up courses?") == "Bonjour, merci.\n\nSay them out loud."
    assert without_offers("Shall I compare thee\nto a summer's day") == "Shall I compare thee\nto a summer's day"


@pytest.mark.parametrize("text,yes", [("**Shimla**: Neither website gives prices for the listed items, so no cost figures could decide which is cheapest.", True), ("**Goa**: rooms cost ₹900 there; neither page gives the price of food.", False), ("**Goa**: it is the closest one to the sea.", False)])
def test_a_winner_without_a_reason_is_none(text, yes):
    from errand.agent.loop import undecided
    assert undecided(text) == yes


def test_names_in_a_list_of_places():
    from errand.agent.loop import a_sentence, bare_name
    assert a_sentence("Whether the plan is to celebrate Christmas with family, enjoy a romantic holiday, explore") and not a_sentence("When Harry Met Sally") and not a_sentence("Shimla and Manali in Himachal for winter wonderland")
    assert bare_name("Goa for Christmas celebrations by the beach") == "Goa" and bare_name("Best for families") == "Best for families" and bare_name("Shillong") == "Shillong"
