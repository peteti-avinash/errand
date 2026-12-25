"""What people really type after an answer: "only hp", "what about dell", "open the second one", "tell me more about the first". All of these went wrong on real websites on 22 December 2026."""
import json
import time

import asyncio
from urllib.parse import urlsplit

import pytest

from errand.agent.loop import Finished, Run, first_sentence, in_the_news, once_each, priced, short_name
from errand.agent.tools import alike, another_matter, chosen, compares, lines_of, looks_up, made_up, new_prices, of_no_use, near_home, off_topic, outdated, recommends, refines, searched_for, wish
from errand.models.base import Reply

NAMES = ["HP 15-fc1004AU", "Lenovo V14 Laptop", "ASUS ExpertBook P1", "Acer Aspire 3", "DELL PRO 14", "Lenovo IdeaPad Slim 3"]


@pytest.mark.parametrize("text,line", [("tell me more about the first one", 1), ("open the second", 2), ("open the hp one", 1), ("open the lenovo one", 0), ("what is the price of the dell", 5), ("number 3 please", 3), ("show me the last one", 6), ("buy the acer", 4),
                                       ("is the asus good for gaming", 3), ("details of 4th one", 4), ("thanks", 0), ("open youtube", 0), ("which one is best", 0), ("open the first website for laptops", 0), ("what is the first law of motion", 0), ("open flipkart and search for dell laptops", 0)])
def test_which_line_of_the_answer_is_meant(text, line):
    assert chosen(text, NAMES) == line


@pytest.mark.parametrize("before,text,yes", [("best laptops under 60000", "only hp", True), ("best laptops under 60000", "what about dell", True), ("best restaurants in hyderabad", "which one is good for biryani", True), ("distance from hyderabad to goa", "by train", True),
                                             ("best laptops under 60000", "in hindi", False), ("best laptops under 60000", "just kidding", False), ("best laptops under 60000", "play the second one", False), ("best laptops under 60000", "no thanks", False),
                                             ("best laptops under 60000", "in short", False), ("write a poem", "only four lines", False)])
def test_a_wish_that_is_added_to_a_search(before, text, yes):
    assert refines(before, text) == yes


def test_shopping_and_places_are_looked_up_and_not_remembered():
    for t in ("best laptops under 60000", "best restaurants in hyderabad", "suggest a good movie", "which phone is best under 20000", "good hotels near charminar"):
        assert recommends(t), t
    for t in ("best way to learn python", "suggest names for my dog", "play best songs", "buy the best laptop", "find the best website for laptops", "write a poem about the best places"):
        assert not recommends(t), t
    for t in ("price of iphone 17 in india", "iphone 17 price", "ipl score", "who won the last ipl"):
        assert looks_up(t), t
    assert another_matter("best laptops under 60000", "price of iphone 17 in india") and of_no_use("best laptops under 60000") and not of_no_use("open the first one") and not of_no_use("only hp")


def test_prices_come_from_the_shop_and_fit_the_budget():
    rows = [(1, "Sponsored HP 15-fc1004AU (AK6C7PA) Laptop (15.6 Inch | 8 GB | Windows 11", "HP 4.2 ₹53,990 ₹66,999 19% off"), (2, "Dell 15 laptop", "₹1,999/month ₹64,000"), (3, "Acer One 14 Laptop", "₹2,000 off ₹31,990"), (4, "Lenovo Slim 3", "₹45,000"), (5, "Laptop bag", "₹900")]
    assert priced(rows, "best laptops under 60k") == [("HP 15-fc1004AU", "₹53,990, AK6C7PA, Laptop, 15.6 Inch, 8 GB, Windows 11.", 1), ("Acer One 14 Laptop", "₹31,990.", 3), ("Lenovo Slim 3", "₹45,000.", 4)]
    assert short_name("Lenovo V14 Laptop, Intel Core i5-13420H, 8GB RAM")[0] == "Lenovo V14 Laptop" and first_sentence("What is it: A legendary place.") == "A legendary place."


def test_made_up_answers_are_noticed():
    assert made_up("Here are HP laptops. I read flipkart.com and hp.com.", "only hp") and new_prices("A ₹55,990, B Rs. 53,990, C ₹57,990", "best laptops under 60000") == 3 and new_prices("It costs ₹55,990.", "₹55,990") == 0
    assert [x["name"] for x in lines_of("- **Paradise**: good\n- **Shah Ghouse:** better\n\nI read a.com.")] == ["Paradise", "Shah Ghouse"] and not lines_of("One **bold** word.")


def _model(core, script, numbers=(1, 2, 3, 4), joined="best steel bottles under 500", more="It is a steel bottle that keeps water cold for a whole day and costs 449."):
    s = script("http://shop.test/", [{"do": "done", "text": "The normal way."}])
    normal, asked = core.router.structured, []

    async def structured(job, messages, schema, **k):
        rep, sys = Reply(model="fake", provider="local"), messages[0]["content"]
        if "request" in schema["properties"]:
            asked.append("join")
            return {"request": joined}, rep
        if "numbers" in schema["properties"]:
            asked.append("choose")
            return {"numbers": list(numbers)}, rep
        if "answer" in schema["properties"] and "one thing from the list" in sys:
            asked.append("more")
            return {"answer": more}, rep
        return await normal(job, messages, schema, **k)
    core.router.structured = structured
    return s, asked


async def _say(core, chat, text):
    import asyncio
    chat = core.send(chat, text, "auto")
    await asyncio.wait_for(core.turns[chat], 40)
    return chat, core.messages(chat)[-1]


def _answered(core, links):
    """A chat whose last answer was a list with these addresses."""
    import time
    chat = core.db.run("INSERT INTO chats(title,created,updated) VALUES('x',?,?)", time.time(), time.time())
    run = core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,?,?,?)", chat, "best steel bottles", "done", time.time())
    core.add_message(chat, "user", "best steel bottles")
    core.add_message(chat, "assistant", "\n".join(f"- **{x['name']}**: good (shop.test)" for x in links), run=run, status="done", links=links)
    return chat


async def test_open_the_second_one_opens_its_page(core, script):
    s, asked = _model(core, script)
    chat = _answered(core, [{"name": "Glass jar", "url": "http://wiki.test/"}, {"name": "Steel bottle", "url": "http://shop.test/"}])
    chat, msg = await _say(core, chat, "open the second one")
    assert msg["meta"]["status"] == "done" and "is open on shop.test" in msg["content"] and "shop.test" in core.browser.place() and not s.prompts and not asked


async def test_tell_me_more_reads_the_page_of_that_line(core, script):
    s, asked = _model(core, script, more="This is what the page says about the bottle, in a few short sentences for the user.")
    chat = _answered(core, [{"name": "Glass jar", "url": "http://wiki.test/"}, {"name": "Steel bottle", "url": "http://shop.test/"}])
    chat, msg = await _say(core, chat, "tell me more about the second one")
    assert msg["content"].startswith("This is what the page says") and msg["content"].endswith("(shop.test)") and asked == ["more"] and not s.prompts


async def test_only_steel_is_a_new_search_and_not_a_guess(core, script, web):
    s, asked = _model(core, script)

    async def call(job, messages, **k):
        raise AssertionError("the chat model must not answer this from memory")
    core.router.call = call
    chat = _answered(core, [{"name": "Glass jar", "url": "http://wiki.test/"}, {"name": "Steel bottle", "url": "http://shop.test/"}])
    chat, msg = await _say(core, chat, "only steel ones under 500")
    steps = [json.loads(r["data"]).get("what") or "" for r in core.db.all("SELECT data FROM steps ORDER BY id")]
    assert asked[0] == "join" and any("best steel bottles" in w for w in steps) and msg["meta"].get("run")


async def test_an_address_on_the_home_network_in_a_list_is_not_opened(core, script):
    """The addresses in a list come from web pages. They go through the same rules as any link."""
    s, asked = _model(core, script)
    chat = _answered(core, [{"name": "Glass jar", "url": "http://wiki.test/"}, {"name": "Router", "url": "http://192.168.1.1/admin"}])
    chat, msg = await _say(core, chat, "open the second one")
    assert "192.168" not in core.browser.place() and "is open on 192" not in msg["content"]


async def _on(core, chat_text, url, script, *turns):
    """A chat in which this page is open."""
    s = script(url, *turns)
    chat, msg = await _say(core, None, chat_text)
    return s, chat, msg


async def test_sorting_is_one_press(core, script, web):
    s, chat, msg = await _on(core, "open shop.test/search?q=", "http://shop.test/search?q=", script)
    n = len(s.prompts)
    chat, msg = await _say(core, chat, "sort by price low to high")
    assert msg["content"].startswith("Sorted by “Price: low to high” on shop.test.") and "1. " in msg["content"] and "sort=price" in core.browser.place() and len(s.prompts) == n
    names = [x["name"] for x in msg["meta"]["links"]]
    chat, msg = await _say(core, chat, "open the second one")
    assert names[1][:12].casefold() in msg["content"].casefold() and len(s.prompts) == n
    before = core.browser.place()
    chat, msg = await _say(core, chat, "go back")
    assert "sort=price" in core.browser.place() and before != core.browser.place() and "went back" in msg["content"]


def test_nothing_found_is_noticed_in_any_words():
    from errand.agent.loop import not_here
    for t in ("NOT HERE", "The text does not show the price of the mouse.", "The page doesn't mention a phone number.", "The price is not listed on the page.", ""):
        assert not_here(t), t
    for t in ("It costs ₹500.", "The text says that it costs ₹500.", "Pets are not allowed in the park."):
        assert not not_here(t), t


async def test_an_answer_that_is_none_is_sent_back(core, script, play):
    s = script("http://shop.test/", [{"do": "done", "text": "Provide the shortest flight details"}], [{"do": "done", "text": "The shop sells steel bottles."}])
    msg, _ = await play("What does shop.test sell?")
    assert msg["content"] == "The shop sells steel bottles." and "is not the answer itself" in s.prompts[-1]


def test_a_story_told_from_the_headline_alone_is_not_believed():
    from errand.agent.loop import grounded, in_their_words
    row = "Digit on MSN 4h Google Antigravity is now available on Android and iOS as native app: Features, availability and more Google has brought its agentic coding tool Antigravity to phones, so developers can start and follow tasks away from their desk."
    made = "Google has released a native app called Google Antigravity for Android and iOS devices. This new application allows users to experience simulated anti-gravity effects directly on their smartphones."
    true = "Google has brought its agentic coding tool Antigravity to Android and iOS as a native app, so developers can follow tasks away from their desk."
    assert grounded(made, row) < 0.7 <= grounded(true, row)
    title = "Google Antigravity is now available on Android and iOS as native app: Features, availability and more"
    assert in_their_words(title, row) == title + ". Google has brought its agentic coding tool Antigravity to phones, so developers can start and follow tasks away from their desk."
    assert in_their_words("Google Antigravity is now availab…", "x") == "Google Antigravity is now…"


async def test_a_headline_with_block_in_it_does_not_ask(core, script, web, monkeypatch):
    """"US moves to block ..." is a story to read. The rule for deleting and blocking is about buttons, not about search results."""
    from errand.agent import tools
    monkeypatch.setattr(tools, "NEWS_AT", "http://search.test/?q=%s")
    web[0].extra_results = [(f"http://{h}/", f"{t} | Daily Test", f"What happened with the metro today, told in one full sentence for story {t}.") for h, t in (("wiki.test", "City moves to block metro cars"), ("shop.test", "Delete your account, says minister"), ("table.test", "Dinner"), ("forum.test", "Washer"))]
    script("http://wiki.test/", [{"do": "done", "text": "Not needed."}])
    normal, asked, q = core.router.structured, [], __import__("asyncio").Queue()
    core.clients.add(q)

    async def structured(job, messages, schema, **k):
        rep = Reply(model="fake", provider="local")
        if "numbers" in schema["properties"]:
            return {"numbers": [2, 3, 4]}, rep
        if "stories" in schema["properties"]:
            return {"stories": [{"number": 2, "text": "Spaceships from another galaxy landed yesterday beside some wonderful mountains."}, {"number": 3, "text": "What happened with the metro today, told in one full sentence."}]}, rep
        return await normal(job, messages, schema, **k)
    core.router.structured = structured
    chat, msg = await _say(core, None, "latest news on the metro")
    kinds = [e["type"] for e in iter(lambda: q.get_nowait() if q.qsize() else None, None)]
    assert "approval" not in kinds and len(msg["meta"]["sites"]) >= 3 and "Spaceships" not in msg["content"] and msg["content"].startswith("1. City moves to block metro cars")


async def test_the_best_one_is_named_with_a_reason_that_stands_in_its_line(core, script, web):
    """A list of six is no advice. The pick gets a reason, but only one that its own line on the website gives."""
    from errand.agent.loop import short_name, tidy_name
    assert [tidy_name(x) for x in ("#Variant_Porta Pro", "Headphone-Zone-Moondrop-Old-Fashioned", "3. Goa", "HP-15", "GRAND HOTEL.")] == ["Porta Pro", "Headphone Zone Moondrop Old Fashioned", "Goa", "HP-15", "Grand Hotel"]
    assert short_name("Dell 15 Laptop, 16 GB, 512 GB SSD, HDM…")[1] == "16 GB, 512 GB SSD" and first_sentence("It can please nearly everyone who travels among us. In Oslo, " + "look at this and that, " * 20) == "It can please nearly everyone who travels among us."
    names = [("Steel One", 449), ("Steel Two", 399), ("Steel Three", 379), ("Steel Four", 299)]

    async def say(why):
        script("http://shop.test/", [{"do": "done", "text": "The normal way."}])
        normal = core.router.structured

        async def structured(job, messages, schema, **k):
            if "numbers" in schema["properties"]:
                return {"numbers": [2, 1, 2, 3], "why": why}, Reply(model="fake", provider="local")
            return await normal(job, messages, schema, **k)
        core.router.structured = structured
        run = Run(core, None, "best steel bottles", "best steel bottles", clean=True, words="best steel bottles")
        await core.open_browser()
        core.run = core.browser.guard = run

        async def read(*a, **k):
            run.named = [("shop.test", n, f"₹{c}, keeps water cold for a whole day.", f"http://shop.test/{c}") for n, c in names] + [("news.test", "STEEL ONE", "The same.", ""), ("news.test", "Tin", "Rusts.", "")]
            return [("shop.test", "http://shop.test/", "x", "text")]
        run.read_results = read
        with pytest.raises(Finished) as e:
            await run.quick_facts()
        core.run = core.browser.guard = None
        return e.value.text, run
    text, run = await say("It keeps water cold for a whole day and costs ₹399.")
    assert text.startswith("My pick is **Steel Two**. It keeps water cold for a whole day and costs ₹399.\n\n1. **Steel Two**: ₹399") and text.count("**Steel") == 4
    assert run.links[0] == {"name": "Steel Two", "url": "http://shop.test/399"} and run.sources == [{"site": "shop.test", "url": "http://shop.test/"}]
    for made_up in ("Experts celebrate its outstanding titanium craftsmanship everywhere.", "It keeps water cold for a whole day and costs ₹199.", ""):
        assert (await say(made_up))[0].startswith("1. **Steel Two**")


def test_a_review_keeps_the_price_and_the_reason():
    from errand.agent.loop import explained, first_sentence
    rows = [("HP 15 (9D3N4PA)", "₹54,990.", 3), ("MSI Modern 15", "₹51,990, B13M-289IN.", 0), ("Dell 15", "₹1, fine", 0)]
    heads = [("12 Best Laptops", "Our guide to the best laptops of the year."), ("HP 15 (9D3N4PA)", "⚡ Ryzen 5 7520U — 4 cores for everyday work 🔋 HP Fast Charge fills half in 45 minutes."), ("MSI Modern 15 (B13M-289IN)", "Sixteen gigabytes of memory keep many tabs open.")]
    a, b, c = explained(rows, heads)
    assert a == ("HP 15 (9D3N4PA)", "₹54,990. Ryzen 5 7520U — 4 cores for everyday work HP Fast Charge fills half in 45 minutes.", 3) and "Sixteen" in b[1] and c == rows[2]
    assert first_sentence(b[1]) == "₹51,990, B13M-289IN. Sixteen gigabytes of memory keep many tabs open."
    rows = [("Lenovo V15 G4 AMN", "₹53,150, 83CQA00WIN.", 0), ("Lenovo V15", "₹58,999, 82TTA07QIH.", 0), ("ASUS Vivobook 15", "₹58,990, X1504MA-BQ907WS.", 0)]
    heads = [("Pick 2: Lenovo V15 G4 AMN", "The V15 G4 balances everything a student needs."), ("Lenovo V15 (82TTA07QIH)", "Ten cores and a battery of nearly nine hours."), ("ASUS Vivobook 15 (X1504VAP-IN005WS)", "Handles documents and video classes comfortably.")]
    a, b, c = explained(rows, heads)
    assert "balances" in a[1] and "Ten cores" in b[1] and c == rows[2]  # the other Vivobook is another laptop


async def test_the_same_shop_again(core, monkeypatch):
    """"Search amazon for a mouse", then "only logitech", left the shop for the whole web, and then opened a keyboard."""
    went = []

    async def browse(chat_id, task, said, **k):
        went.append(task)
        run = core.db.run("INSERT INTO runs(chat_id,task,status,started) VALUES(?,?,'done',1)", chat_id, task)
        core.add_message(chat_id, "assistant", "1. **Mouse A** (300)\n2. **Mouse B** (400)", run=run, status="done", links=[{"name": "Mouse A", "url": "http://shop.test/a"}, {"name": "Mouse B", "url": "http://shop.test/b"}])
        return "done"
    monkeypatch.setattr(core, "_browse", browse)

    async def structured(job, messages, schema, **k):
        return {"request": "logitech wireless mouse under 500"}, Reply(model="fake", provider="local")
    monkeypatch.setattr(core.router, "structured", structured)
    chat = None
    for t in ("search amazon for wireless mouse under 500", "only logitech"):
        chat = core.send(chat, t)
        await core.turns[chat]
    assert went == ["search amazon for wireless mouse under 500", "search amazon for logitech wireless mouse under 500"]


async def test_what_is_sold_with_it_is_not_the_list(core):
    b = core.browser
    await b.start()
    await b.open("http://bazaar.test/product")
    await b.settle()
    assert await b.results() == []
    await b.open("http://bazaar.test/product2")
    await b.settle()
    assert [t for _, t, _ in await b.results()] == ["Quiet mouse in green", "Quiet mouse in white", "Quiet mouse in grey"]


@pytest.mark.parametrize("text,yes", [("compare iphone 17 and samsung s26", 1), ("iphone 17 vs pixel 11", 1), ("which is better rtx 5060 or rtx 4070", 1), ("difference between ps5 and xbox", 1),
    ("compare python and java", 0), ("difference between 5 and 7", 0), ("is it better to sleep 8 hours", 0), ("compare class 10 and class 12", 0), ("compare them", 0), ("which is better tea or coffee", 0)])
def test_new_things_are_compared_from_the_web(text, yes):
    assert compares(text) == bool(yes)


async def test_an_answer_from_an_old_memory_is_looked_up(core, monkeypatch):
    went = []

    async def browse(chat_id, task, said, **k):
        went.append(task)
        core.add_message(chat_id, "assistant", "Looked up.")
        return "done"
    monkeypatch.setattr(core, "_browse", browse)

    async def call(job, messages, **k):
        await k["on_text"]("The Fold 9 hasn't been released yet.")
        return Reply(text="The Fold 9 hasn't been released yet.", model="m", provider="local")
    monkeypatch.setattr(core.router, "call", call)
    for text, looked in (("tell me about the galaxy fold phone", 1), ("write a tweet about a phone", 0)):
        went.clear()
        chat = core.send(None, text)
        await core.turns[chat]
        assert len(went) == looked, text


@pytest.mark.parametrize("said,words", [(["search amazon for a mouse", "only logitech", "open the cheapest one"], {"logitech"}), (["only logitech", "search flipkart for shoes"], set()), (["best laptops", "only hp", "sort by price"], {"hp"}),
    (["x", "logitech only"], {"logitech"}), (["x", "only the red ones"], {"red"}), (["x", "only under 400"], set()), (["x", "only 4 stars"], set()), (["x", "just kidding"], set()), (["x", "only in short"], set())])
def test_a_wish_stays_until_the_next_search(said, words):
    assert wish(said) == words


def test_near_me_is_near_the_home_the_user_told():
    assert near_home("good biryani restaurants near me", "Pune") == "good biryani restaurants in Pune" and near_home("petrol pump nearby", "Pune") == "petrol pump in Pune"
    assert near_home("good biryani near me", "") == "good biryani near me" and near_home("hotels near charminar", "Pune") == "hotels near charminar"


async def test_only_one_maker(core):
    """The list of the shop had other makers in it, and "the cheapest one" was one of those."""
    b = core.browser
    await b.start()
    for must, words, told, opened in (({"logitech"}, "mouse under 500", ["1. Logitech M90 mouse with a wire (₹449)"], "/i/3"), ({"logitech"}, "mouse under 300", ["nothing with “logitech” within your limit", "1. Logitech M90 mouse with a wire (₹449)", "2. Logitech M196"], "/i/3"),
                                      ({"apple"}, "mouse under 500", ["None of the first results", "1. Zebra Quiet mouse Z1 (₹249)"], "/i/2"), (set(), "mouse under 500", ["1. Zebra Quiet mouse Z1 (₹249)", "2. Zebra Loud mouse Z2 (₹199)"], "/i/2")):
        await b.open("http://bazaar.test/makers")
        await b.settle()
        run = Run(core, None, words, words, clean=False, words=words)
        run.must = must
        await run.look_again()
        with pytest.raises(Finished) as e:
            await run.say_results(words, "The first results:")
        assert all(t in e.value.text for t in told), e.value.text
        assert not must & {"logitech"} or "Zebra" not in e.value.text
        run = Run(core, None, "open the cheapest one", "open the cheapest one", clean=False, words="open the cheapest one")
        run.must = must
        await run.look_again()
        with pytest.raises(Finished):
            await run.quick()
        assert b.tab.page.url.endswith(opened), (must, b.tab.page.url)


def test_items_of_another_kind_and_hits_about_nothing():
    rows = lambda *names: [(i, n, n) for i, n in enumerate(names)]
    names = lambda r: [n for _, n, _ in r]
    assert names(alike(rows("A wireless mouse", "B wireless mouse", "C mouse with a wire", "D wireless mouse"), "wireless mouse under 500")) == ["A wireless mouse", "B wireless mouse", "D wireless mouse"]
    assert len(alike(rows("A mouse", "B wireless mouse", "C mouse", "D mouse"), "wireless mouse")) == 4  # most do not say it: then it means nothing
    odd = ["Google", "GOOD Definition & Meaning", "GOOD | English meaning"]
    assert off_topic(rows(*odd, "Best biryani in Pune"), "good biryani restaurants in Pune") and not off_topic(rows(*odd, "Best biryani in Pune", "Biryani restaurants near Pune station"), "good biryani restaurants in Pune")
    q = "who won the last india vs australia odi"
    assert off_topic(rows("South Korean won to dollar", "KRW last price", "Won - Wikipedia"), q) and off_topic(rows("India - Wikipedia", "Last updated: India map", "Know India"), q) and not off_topic(rows("Australia beat India in 3rd ODI", "India v Australia ODI scorecard", "x"), q)
    assert not off_topic(rows("Weather in Hyderabad", "Hyderabad weather today"), "weahter hydrabad") and not off_topic(rows("a", "b"), "ఈరోజు వాతావరణం")  # a slip of the finger, another alphabet
    assert searched_for("https://www.amazon.in/s?k=logitech+mouse&ref=x") == "logitech mouse" and searched_for("https://a.com/") == ""
    assert looks_up("train from pune to mumbai tomorrow morning") and looks_up("flights from pune to delhi") and not looks_up("book a train from pune to mumbai") and not looks_up("my train from pune is late")
    assert outdated("I checked, but I couldn't find live train schedules on the railway website right now.", "train to mumbai") and not outdated("I've checked the grammar. It is fine.", "is this sentence fine")


async def test_a_search_engine_that_found_nothing_about_it(core, monkeypatch):
    """Bing listed Google and two dictionaries for "good biryani restaurants", and all three were read."""
    b = core.browser
    await b.start()
    run = Run(core, None, "good biryani restaurants in Pune", "good biryani restaurants in Pune", clean=False, words="good biryani restaurants in Pune")
    went = []

    async def open_(url):
        went.append(url)
        lists["now"] = lists["next"] if "/news/" not in url else lists["news"]
        run.snap.url = url

    async def nothing(*a, **k):
        return None
    lists = {}

    async def listed():
        return lists["now"]
    await b.open("http://shop.test/")
    await run.look_again()
    monkeypatch.setattr(run.snap, "url", "https://www.bing.com/search?q=good+biryani+restaurants+in+Pune")
    monkeypatch.setattr(b, "open", open_)
    monkeypatch.setattr(run, "listed", listed)
    monkeypatch.setattr(run, "look_again", nothing)
    monkeypatch.setattr(run, "person_check", nothing)
    lists["now"] = [(i, n, n) for i, n in enumerate(("Best biryani in Pune", "Biryani restaurants near Pune", "GOOD Definition", "Pune biryani guide"))]
    await run.sense("x")
    assert not went
    good, lists["now"] = lists["now"], [(i, n, n) for i, n in enumerate(("Google", "GOOD Definition", "GOOD | English meaning", "Good Search"))]
    lists["next"], bad = good, lists["now"]
    await run.sense("x")
    assert len(went) == 1 and "bing.com" not in went[0] and "biryani" in went[0] and not run.lost
    core.walled.clear()
    run.walled.clear()
    monkeypatch.setattr(b, "test_map", None)  # all the real names, but nothing is opened
    lists["now"] = lists["next"] = bad  # every one of them takes it for a robot: "gold price in Hyderabad" gave WhatsApp and YouTube, 20 times
    lists["news"] = good  # no search engine is left: articles about it are better than nothing
    await run.sense("x")
    assert run.in_news and not run.lost and "/news/search?q=good+biryani+restaurants+in+Pune" in went[-1] and len({urlsplit(u).hostname for u in went[1:-1]}) == len(went) - 2 >= 2
    ok, _ = await run.act({"do": "open", "text": "good biryani pune"})
    assert ok and "/news/search?q=good+biryani+pune" in went[-1] and not run.lost  # straight there, not past every closed door again
    core.walled.clear()
    run.walled.clear()
    run.in_news, went[1:] = False, []
    monkeypatch.setattr(run.snap, "url", "https://www.bing.com/search?q=good+biryani+restaurants+in+Pune")
    lists["now"], lists["news"] = bad, []
    await run.sense("x")
    assert run.lost and "do not search again" in run.alert
    ok, why = await run.act({"do": "open", "text": "good biryani pune"})
    assert not ok and "Open a website that you know" in why
    lists["now"] = [(i, "పుణె బిర్యానీ", "పుణె బిర్యానీ") for i in range(5)]  # another alphabet is not nonsense
    run.lost, n = False, len(went)
    await run.sense("x")
    assert not run.lost and len(went) == n


def test_each_pick_once():
    assert once_each("Picks:\n- **Lava Play**: best overall.\n- **Lava  Play**: best for games.\n- **Tecno Pova**: good camera.\n\nThat is all.") == "Picks:\n1. **Lava Play**: best overall.\n2. **Tecno Pova**: good camera.\n\nThat is all."
    assert once_each("One **bold** word.") == "One **bold** word."


def test_short_lines_of_a_shop_reach_the_model():
    """A page of 10,000 characters gave the model 167 of them, and it said that the return policy is not there."""
    from errand.agent.tools import passages
    page = "\n".join(["Home", "Cart"] * 6 + [f"Line {i} of the product" for i in range(400)] + ["10 days Returnable", "Free delivery"] + [f"More {i} below it" for i in range(400)])
    got = passages(page, "what is the return policy")
    assert "10 days Returnable" in got and "Line 399 of the product" in got and 4000 < len(got) <= 7300
    assert "Free delivery" in passages(page, "how long does shipping take")


async def test_a_shop_that_does_not_say_it(core, model_says_not_here):
    run = Run(core, None, "what is the return policy", "what is the return policy", clean=False, words="what is the return policy")
    await core.browser.start()
    await core.browser.open("http://bazaar.test/product")
    await run.look_again()
    with pytest.raises(Finished) as e:
        await run.quick_answer()
    assert "does not say it" in e.value.text
    run = Run(core, None, "what is the battery life", "what is the battery life", clean=False, words="what is the battery life")
    await run.look_again()
    await run.quick_answer()
    assert run.about  # then the web is asked, with the name of the thing


@pytest.fixture
def model_says_not_here(monkeypatch):
    async def think(self, *a, **k):
        return {"answer": "NOT HERE"}
    monkeypatch.setattr(Run, "think", think)


def test_which_of_the_list():
    from errand.agent.tools import among
    assert all(among(t) for t in ("which one has the best battery", "and which of them is the lightest?", "which one is good for gaming", "which of these has 5g"))
    assert not any(among(t) for t in ("which one", "which phone is best", "which one do you mean", "only hp", "open the second one"))


async def test_one_of_the_list_is_chosen_from_its_pages(core, monkeypatch):
    asked, went = [], []

    async def think(self, msgs, *a, **k):
        asked.append(msgs[-1]["content"])
        return {"answer": answers.pop(0)}

    async def act(self, a):
        went.append(a["text"])
        return (not await self.b.open(a["text"] if a["text"].startswith("http") else "http://bazaar.test/product")), "Opened it"
    monkeypatch.setattr(Run, "think", think)
    monkeypatch.setattr(Run, "act", act)
    await core.browser.start()
    links = [{"name": "Blue mouse", "url": "http://bazaar.test/product"}, {"name": "Red mouse", "url": "http://bazaar.test/product2"}]

    async def run(q):
        r = Run(core, None, q, q, clean=False, words=q)
        r.among = {"links": links, "first": "best mouse"}
        with pytest.raises(Finished) as e:
            await r.choose_among()
        return r, e.value.text
    monkeypatch.setattr(core.browser, "read", lambda *a: asyncio.sleep(0, "The battery lasts 30 hours. " * 60))
    answers = ["**Red mouse** has a battery of 30 hours."]
    r, said = await run("which one has the best battery")
    assert said == "**Red mouse** has a battery of 30 hours." and r.links == links and "about Blue mouse:" in asked[0] and "about Red mouse:" in asked[0] and went == [x["url"] for x in links]
    for wrong in ("NOT HERE", "**Green mouse** has the best battery.", "**Red mouse** lasts 73521 hours."):  # nothing there, not in the list, or a figure that no page has
        answers, went[:] = [wrong, "NOT HERE"], []
        r, said = await run("which one has the best battery")
        assert "found nothing that decides it" in said and r.links == links and went[2:] == ["Blue mouse battery", "Red mouse battery"]
    answers = ["**Red mouse** is the best for painting."] * 2  # a guess: no page says a word about it
    assert "found nothing that decides it" in (await run("which one is good for painting"))[1]


def test_what_a_page_has_to_speak_about():
    from errand.agent.tools import wanted_in
    assert wanted_in("which one has the best battery") == {"batter"} and "weigh" in wanted_in("which one is the lightest") and not wanted_in("which of these would you recommend")


def test_headings_are_no_picks():
    from errand.agent.loop import HEADING
    assert all(HEADING.match(t) for t in ("Why Should It You Buy", "The quick picks", "Final verdict", "How we tested them", "FAQs", "Buying guide"))
    assert not any(HEADING.match(t) for t in ("Acer Aspire Lite", "The Flour Works", "Which Wich", "HP 15", "Quick Bites Cafe", "Is It Cake"))


def test_open_it_means_the_one_that_was_picked():
    """After "the Lenovo has the best battery", "open it" went to a Dell for 77,900."""
    names = ["Acer Aspire Lite", "Lenovo V15 G4 Ryzen 5 7520U", "Lenovo 14"]
    assert chosen("open it", names, "**Lenovo V15 G4 Ryzen 5 7520U** has a 41-watt battery.") == 2
    assert chosen("tell me more about that one", names, "My pick is **Lenovo 14**. It is light.\n\n1. **Acer Aspire Lite**: good") == 3
    assert chosen("open it", names, "The first results on amazon.in:\n1. **Acer Aspire Lite**\n2. **Lenovo 14**") == 0  # nothing was picked
    assert chosen("open it", names, "**amazon.in is cheaper by ₹200.**\n1. **Lenovo 14** on amazon.in") == 0 and chosen("open it", names) == 0


async def test_opening_what_an_article_named(core):
    await core.browser.start()
    await core.browser.open("http://bazaar.test/product")
    for shared, start in ((True, "The article that names **Lenovo 14** is open on bazaar.test."), (False, "**")):
        run = Run(core, None, "open it", "open it", clean=False, words="open it")
        run.line = {"name": "Lenovo 14", "url": "http://bazaar.test/product", "shared": shared}
        await run.look_again()
        with pytest.raises(Finished) as e:
            await run.from_the_answer()
        assert e.value.text.startswith(start)
    assert chosen("open the cheaper one", ["Flipkart", "Amazon"], "**flipkart.com is cheaper by ₹200.**") == 1 and chosen("open the cheaper one", ["Flipkart", "Amazon"], "The same price.") == 0


async def test_a_page_that_loads_for_ever_costs_the_wait_once(core):
    import time
    await core.browser.start()
    await core.browser.open("http://bazaar.test/product")
    await core.browser.tab.page.evaluate("document.body.insertAdjacentHTML('beforeend', '<p>Loading...</p><p id=t></p>'); setInterval(() => { t.textContent = Date.now() }, 50)")
    run = Run(core, None, "x", "x", clean=False, words="x")
    await run.look_again()
    began = time.monotonic()
    for _ in range(3):
        await run.look_again()
    assert "bazaar.test" in run.busy and time.monotonic() - began < 4


async def test_a_search_engine_out_of_order(core, monkeypatch):
    run, went = Run(core, None, "x", "x", clean=False, words="x"), []

    async def opened(url):
        went.append(url)
        return "That page did not open (ERR_HTTP_RESPONSE_CODE_FAILURE)." if "yahoo" in url else None
    await core.browser.start()
    await run.look_again()
    monkeypatch.setattr(core.browser, "open", opened)
    monkeypatch.setattr(core.browser, "test_map", {})
    monkeypatch.setattr(run, "engine", lambda: "https://search.yahoo.com/search?p=%s")
    monkeypatch.setattr(run, "engines", lambda: ["https://search.yahoo.com/search?p=%s", "https://www.bing.com/search?q=%s"])
    ok, _ = await run.act({"do": "open", "text": "best telugu movie"})
    assert ok and len(went) == 2 and "yahoo" in went[0] and went[1].startswith("https://www.bing.com/search?q=best")


def test_a_date_is_no_film():
    from errand.agent.loop import WHEN, titled
    rows = [(1, "Baahubali", "Baahubali 10 Jul 2015 | 2 hrs 39 mins| Telugu Prabhas, Rana"), (2, "Other", "Other 10 Jul 2015 | 2 hrs 39 mins| Nani")]
    assert titled([("10 Jul 2015 | 2 hrs 39 mins", "Nani"), ("10 Jul 2015 | 2 hrs 39 mins", "Prabhas, Rana"), ("5 min read", "x"), ("1917", "A war film")], rows) == [("Other", "Nani"), ("Baahubali", "Prabhas, Rana"), ("1917", "A war film")]
    assert not any(WHEN.match(t) for t in ("2 States", "24 Hours to Live by night", "90 Minutes of Hell", "7 Aum Arivu", "June 1984 and after"))


def test_what_differs_from_town_to_town():
    from errand.agent.tools import for_here
    assert for_here("petrol price today", "Pune") == "petrol price today in Pune" and for_here("petrol price in delhi", "Pune") == "petrol price in delhi"
    assert "Pune" not in for_here("gold price today", "Pune") and "Pune" not in for_here("best phone", "Pune")


async def test_nobody_is_asked_for_a_check_when_every_search_engine_is_shut(core, monkeypatch):
    """It waited 90 seconds for the user in front of DuckDuckGo, while a website could be opened directly."""
    b = core.browser
    await b.start()
    q = "who won the last india vs australia odi"
    run = Run(core, None, q, q, clean=True, words=q)
    await b.open("http://shop.test/")
    await run.look_again()
    monkeypatch.setattr(run.snap, "url", "https://duckduckgo.com/?q=odi")
    monkeypatch.setattr(run.snap, "captcha", "wall")
    asked = []

    async def hand_over(*a, **k):
        asked.append(a)
    monkeypatch.setattr(run, "hand_over", hand_over)
    run.lost = True
    await run.person_check()
    await run.person_check(seen=True)
    assert not asked
    assert (await run.act({"do": "open", "text": "odi winner"}))[0] is False  # and it does not search again


def test_news_of_this_year():
    year = time.strftime("%Y")
    assert in_the_news("who won the last india vs australia odi").endswith(f"odi+{year}") and in_the_news("best phone under 15000").endswith(f"15000+{year}")
    assert in_the_news("world cup 2023 final").endswith("2023+final") and in_the_news("how tall is the eiffel tower").endswith("eiffel+tower")


async def test_a_search_without_the_words_about_searching(core, play, script, world):
    """A model wrote "search the web for Hampi travel guide" into the address, and the engine looked for "web" and "search" as well."""
    script("search the web for quiet hotels", [{"do": "done", "text": "Found."}])
    await play("find a quiet place to sleep, use the browser")
    assert all("web" not in str(r) for r in world.requests if r[1] == "search.test")
