"""Fees and fines: the newest figure, few pages, and nothing that is only popular."""
import pytest

from errand.agent import tools


@pytest.mark.parametrize("text,look", [("what is the fine for not wearing a helmet in hyderabad", True), ("what is the fee for a driving licence in telangana", True), ("how much does a passport cost in india", True),
                                       ("what is a fine dining restaurant", False), ("is it fine to eat eggs daily", False), ("what is a tuition fee", False)])
def test_fees_are_looked_up(text, look):
    assert tools.needs_looking_up(text) is look


@pytest.mark.parametrize("text,search", [("how much does a passport cost in India", "passport India new fees 2026"), ("what is the fine for not wearing a helmet in hyderabad", "helmet hyderabad fine"),
                                         ("how much does a ps5 cost", "ps5 new price 2026"), ("train fare from hyderabad to pune", ""), ("who is the ceo of infosys", "")])
def test_the_search_for_the_newest_figure(text, search):
    assert tools.newest(text, 2026) == search


@pytest.mark.parametrize("answer,old", [("The article from 13 February 2026 lists fees as on May 2022: 1,500", True), ("From July 1, 2026 it is 2,500, up from 1,500 in 2022", False), ("It costs 200.", False)])
def test_old_figures(answer, old):
    assert tools.dated_answer(answer, 2026) is old


def test_popular_stories_are_no_results():
    rows = [(1, "Who is Dustin Beers? 25-year-old Burns police", "x"), (2, "Drive Against No Helmet Riders", "y"), (3, "Helmet rules", "z")]
    links = {1: "https://a.com/1", 2: "https://b.com/2", 3: "https://transport.telangana.gov.in/x"}
    assert [r[0] for r in tools.worth_reading(rows, links, "what is the fine for not wearing a helmet")] == [3, 2]


@pytest.mark.parametrize("text,wide", [("what is the fee for a driving licence in telangana", "driving licence fees 2026"), ("what is the fine for not wearing a helmet in hyderabad", "without helmet fine"), ("how much is a us visa", "us visa fees 2026"), ("how much does a ps5 cost in india", "")])
def test_the_wider_search(text, wide):
    assert tools.wider(text, 2026) == wide


def test_the_place_is_taken_off():
    assert tools.no_place("what is the fee for a driving licence in telangana?") == ("what is the fee for a driving licence", "Telangana") and tools.no_place("how much is a us visa") == ("how much is a us visa", "")


def test_a_paper_s_list_of_articles_is_no_page_to_read():
    rows = [(1, "“driving-licence”", "x"), (2, "Telangana driving licence", "y"), (3, "New roads for driving", "z"), (4, "Driving licence: documents and fees", "w")]
    links = {1: "https://a.com/x", 2: "https://b.com/topic/driving-licence", 3: "https://c.com/1", 4: "https://d.com/2"}
    assert [r[0] for r in tools.worth_reading(rows, links, "what is the fee for a driving licence")] == [4, 3]


@pytest.mark.parametrize("text,yes", [("something funny", True), ("something for kids", True), ("something in hindi", True), ("maybe something less scary", True), ("something else", False), ("something went wrong", False), ("some help please", False), ("in hindi please", False)])
def test_something_else_is_one_more_wish(text, yes):
    assert tools.refines("best movies to watch this weekend on netflix", text, True) is yes and not tools.refines("open gmail", text)


def test_the_currency_is_not_asked(monkeypatch):
    monkeypatch.setattr(tools, "home", lambda: "in")
    assert "in rupees" in tools.system_prompt()
    monkeypatch.setattr(tools, "home", lambda: "com")
    assert "without a currency" not in tools.system_prompt()


@pytest.fixture
def licences(core, web):
    web[0].extra_results = [("http://office.test/licence", "Forty women with a driving licence in Telona", "Driving licence, Telona."), ("http://hall.test/licence", "Driving licence: documents and fees", "What a driving licence costs.")]
    yield
    web[0].extra_results = []


async def _asked(core, answer, text="what is the fee for a driving licence in telona"):
    import asyncio

    from tests.test_ready import Model
    core.db.set("check_answers", False)
    m = Model(core, answer)
    chat = core.send(None, text)
    await asyncio.wait_for(core.turns[chat], 90)
    return m, core.messages(chat)[-1]


async def test_the_general_fee_is_named_as_that(core, licences):
    """Asked about Telangana, the model said NOT HERE to a page with the fee for the whole country."""
    m, a = await _asked(core, lambda t: "It is Rs. 200, and Rs. 400 with a smart card. The page does not state more." if "Form 7" in t and "telona" not in t.split("The question:")[1].split("\n")[0].lower() else "NOT HERE")
    assert a["content"].startswith("It is Rs. 200, and Rs. 400") and "general figure. I found none for Telona itself" in a["content"] and "hall.test" in a["content"] and a["meta"]["status"] == "done"


async def test_no_amount_ends_soon_and_makes_none_up(core, licences):
    m, a = await _asked(core, lambda t: "NOT HERE")
    assert "I did not find a clear amount" in a["content"] and "from the steps" not in a["content"] and not tools.AMOUNT.search(a["content"])


async def test_what_the_model_remembers_is_named_as_that(core, licences):
    m, a = await _asked(core, lambda t: "It is ₹200 under the national rules." if "did not state it" in t or "do not state it" in t else "NOT HERE")
    assert a["content"].startswith("It is ₹200") and "what the AI model remembers" in a["content"]
