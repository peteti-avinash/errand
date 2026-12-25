"""What the app does by itself, without asking the model for every step: searching a named site, looking up everyday facts, sliders, lists of suggestions."""
import pytest

from errand.agent.tools import looks_up, open_search, tidied

from tests.test_logins import _run
from tests.test_review import _id, _page


@pytest.mark.parametrize("text,words,more,site", [
    ("open amazon.in nd serch for wireless mouse under 500", "wireless mouse under 500", "", "amazon.in"), ("open youtube and search for lofi", "lofi", "", "youtube"), ("search youtube for cats and play the first one", "cats", "play the first one", "youtube"),
    ("search for red shoes on flipkart", "red shoes", "", "flipkart"), ("open wikipedia then search hampi and tell me about it", "hampi", "tell me about it", "wikipedia"), ("search for hotels in goa", "", "", ""), ("search for lofi", "", "", ""),
    ("open the door and search for keys?", "", "", "")])
def test_open_a_site_and_search_it(text, words, more, site):
    assert open_search(tidied(text)) == (words, more, site)


@pytest.mark.parametrize("text", ["whats the distance from hyderabad to goa by road", "find the train timings from hyderabad to vijayawada tomorow morning", "how far is the moon from earth", "gold price today", "sbi customer care number",
                                  "how long does it take to fly to london", "petrol price in hyderabad", "dollar to inr", "closing time of charminar", "address of the passport office in pune"])
def test_facts_are_looked_up(text):
    assert looks_up(text)


@pytest.mark.parametrize("text", ["distance formula", "my phone number is 98", "whats your phone number", "explain train timings to a child", "write a story about train times", "distance between two points formula", "how are you", "book a ticket and tell me the fare from a to b",
                                  "calculate the distance between 2 and 9", "how long is a football match"])
def test_not_a_fact_to_look_up(text):
    assert not looks_up(text)


async def test_a_named_shop_is_searched_by_the_app(core, script):
    s = script("http://shop.test/", [{"do": "done", "text": "Not needed."}])
    _, msg, _ = await _run(core, "open shop.test and search for cable")
    assert core.browser.place().startswith("http://shop.test/search?q=cable") and not s.prompts and msg["meta"]["status"] == "done"


async def test_search_and_open_one_in_a_single_message(core, script):
    s = script("http://shop.test/", [{"do": "done", "text": "Not needed."}])
    _, msg, _ = await _run(core, "open shop.test, search for cable and open the second one")
    assert "number 2 in the list on shop.test" in msg["content"] and "/p/" in core.browser.place() and not s.prompts


async def test_another_site_is_named_while_one_is_open(core, script):
    script("http://wiki.test/", [{"do": "done", "text": "Wiki is open."}])
    chat, *_ = await _run(core, "read something on wiki.test")
    s = script("http://shop.test/", [{"do": "done", "text": "Not needed."}])
    core.send(chat, "open shop.test and search for cable")
    await core.turns[chat]
    assert core.browser.place().startswith("http://shop.test/search?q=cable") and not s.prompts


async def test_a_fact_comes_from_the_search_results(core, web, script):
    web[0].extra_results = [("http://wiki.test/road", "Hyderabad to Goa distance by road", "The distance from Hyderabad to Goa by road is 672 km.")]
    s = script("http://wiki.test/", [{"do": "done", "text": "Not needed."}])
    normal, asked = core.router.structured, []

    async def structured(job, messages, schema, **k):
        from errand.models.base import Reply
        if "The question:" in messages[-1]["content"]:
            asked.append(messages[-1]["content"])
            return {"answer": "About 672 km."}, Reply(model="fake", provider="local")
        return await normal(job, messages, schema, **k)
    core.router.structured = structured
    _, msg, _ = await _run(core, "whats the distance from hyderabad to goa by road")
    assert msg["content"] == "About 672 km." and "672 km" in asked[0] and not s.prompts


# ---- sliders
STEPS = "<input type=range min=0 max=9 value=9 aria-label='Maximum price' id=s><p id=o></p><script>const P=[0,100,200,300,400,500,750,1000,5000,9000],s=document.getElementById('s');const f=()=>{s.setAttribute('aria-valuetext','₹'+P[s.value].toLocaleString());document.getElementById('o').textContent='up to '+P[s.value]};s.oninput=f;f()</script>"
OWN = """<div role=slider tabindex=0 aria-label=Nights aria-valuemin=1 aria-valuemax=30 aria-valuenow=3 style="width:200px;height:20px;background:#ccc"></div>
<script>document.querySelector('[role=slider]').onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1}[e.key]||0,s=e.target;s.setAttribute('aria-valuenow',+s.getAttribute('aria-valuenow')+d)}</script>"""


async def _scripts(page):
    await page.evaluate("document.querySelectorAll('script').forEach(o=>{const n=document.createElement('script');n.textContent=o.textContent;o.replaceWith(n)})")


async def test_a_plain_slider(core):
    b, page = await _page(core, "<input type=range min=0 max=100000 step=1 value=90000 aria-label='Price' oninput=\"document.title=this.value\">")
    s = await b.snapshot()
    assert 'slider "Price" value="90000" (set it with type)' in s.text
    assert await b.slide(_id(s, "slider"), "₹12,500") is None and await page.title() == "12500"


async def test_a_slider_that_shows_other_values(core):
    b, page = await _page(core, STEPS)
    await _scripts(page)
    s = await b.snapshot()
    assert 'value="₹9,000"' in s.text
    assert await b.slide(_id(s, "slider"), "500") is None and "up to 500" in await page.inner_text("#o")
    assert "nearest" in await b.slide(_id(s, "slider"), "700") and "up to 750" in await page.inner_text("#o")


async def test_a_home_made_slider(core):
    b, page = await _page(core, OWN)
    await _scripts(page)
    assert await b.slide(_id(await b.snapshot(), "slider"), "12") is None
    assert await page.get_attribute("[role=slider]", "aria-valuenow") == "12"


# ---- a list of suggestions that covers the next field
LIST = """<style>input{display:block;height:30px;width:300px}#l{position:absolute;top:40px;left:8px;width:300px;background:#fff;height:80px}</style>
<input id=a aria-label=From><input id=b aria-label=To style="margin-top:20px"><div id=l hidden><div id=x style="height:80px;cursor:pointer">HYDERABAD DECCAN - HYB</div></div>
<script>let on=0;const a=document.getElementById('a'),l=document.getElementById('l');a.oninput=()=>{l.hidden=false;on=0};a.onkeydown=e=>{if(e.key==='ArrowDown')on=1;if(e.key==='Tab'&&on)a.value='HYDERABAD DECCAN - HYB'};a.onblur=()=>{l.hidden=true}</script>"""


async def test_suggestions_do_not_block_the_next_field(core, script, monkeypatch):
    from errand.browser.session import Browser
    normal = Browser.open

    async def opened(self, url):
        r = await normal(self, url)
        if "news.test" in url:
            await self.tab.page.set_content(LIST)
            await _scripts(self.tab.page)
        return r
    monkeypatch.setattr(Browser, "open", opened)
    script("http://news.test/", [{"do": "type", "id": "field \"From\"", "text": "hyb"}], [{"do": "type", "id": "field \"To\"", "text": "goa"}], [{"do": "done", "text": "Filled in."}])
    _, msg, _ = await _run(core, "fill in the trip on news.test from hyb to goa")
    page = core.browser.tab.page
    assert msg["content"] == "Filled in." and await page.input_value("#a") == "HYDERABAD DECCAN - HYB" and await page.input_value("#b") == "goa"


# ---- cookie notices
@pytest.mark.parametrize("html,gone", [
    ("<p>We and 214 partners use cookies.</p><button onclick=\"document.title='no'\">Reject all</button><button>Accept all</button>", True), ("<p>This site uses cookies.</p><button>Accept</button><button onclick=\"document.title='no'\">Only necessary</button>", True),
    ("<p>Ravi invites you to a group.</p><button>Accept</button><button onclick=\"document.title='no'\">Decline</button><a href=/c>Cookies</a>", False), ("<p>We use cookies.</p><button>Accept all</button>", False)])
async def test_cookies_are_rejected_and_nothing_else(core, script, monkeypatch, html, gone):
    from errand.browser.session import Browser
    normal = Browser.open

    async def opened(self, url):
        r = await normal(self, url)
        await self.tab.page.set_content("<title>yes</title>" + html)
        return r
    monkeypatch.setattr(Browser, "open", opened)
    script("http://news.test/", [{"do": "done", "text": "Read."}])
    await _run(core, "look at the news on news.test")
    assert await core.browser.tab.page.title() == ("no" if gone else "yes")


# ---- follow-up questions and search engines
@pytest.mark.parametrize("text,whole", [("and to bangalore?", "whats the distance from hyderabad to bangalore by road"), ("from pune", "whats the distance from pune to goa by road"), ("thanks", ""), ("how about by train", ""), ("and explain that in detail", ""), ("in hindi", "")])
def test_the_same_question_about_another_place(text, whole):
    from errand.agent.tools import next_fact
    assert next_fact("whats the distance from hyderabad to goa by road", text) == whole


async def test_a_search_engine_that_wants_a_check_is_left_alone_for_hours(core, script, tmp_path):
    import time
    from errand.agent import loop
    script("http://news.test/", [{"do": "done", "text": "ok"}])
    await _run(core, "look at news.test")
    run = loop.Run(core, 1, "x", "x", True)
    first, second, third = run.engines()[:3]
    core.walled = {loop.site_of(first): time.time() - 3600}
    assert run.engine() == second
    core.walled = {loop.site_of(u): time.time() - i * 60 for i, u in enumerate(run.engines())}
    assert run.engine() == run.engines()[-1]  # all of them: the one whose check was longest ago
    core.walled = {loop.site_of(first): time.time() - 7 * 3600}
    assert run.engine() == first


@pytest.mark.parametrize("text,yes", [("open youtube", True), ("open amazon.in", True), ("search youtube for arijit singh songs and play the best one", True), ("plz opn yt", True), ("go to github and find react", True), ("how do i open youtube on tv", False),
                                      ("open a new business plan for me", False), ("open question: what is time", False), ("write about youtube", False), ("is youtube free", False)])
def test_clearly_for_the_browser(text, yes):
    from errand.agent.tools import for_the_browser
    assert for_the_browser(tidied(text)) == yes


async def test_no_model_decides_about_a_named_site(core, script):
    s = script("http://shop.test/", [{"do": "done", "text": "Not needed."}])
    calls, normal = [], core.router.call

    async def call(job, *a, **k):
        calls.append(job)
        return await normal(job, *a, **k)
    core.router.call = call
    chat = core.send(None, "search for cable on shop.test")
    await core.turns[chat]
    assert "/search?q=cable" in core.browser.place() and "chat" not in calls and not s.prompts
