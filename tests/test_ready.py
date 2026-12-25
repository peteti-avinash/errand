"""Many websites show an answer that an AI wrote. It is read as one more source, and is never passed off as more than that."""
import asyncio

import pytest

from errand import lists
from errand.agent import tools
from errand.models.base import Reply


async def _say(core, chat, text):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 40)
    return chat, core.messages(chat)[-1]


class Model:
    def __init__(self, core, answer, whole="who was the captain of Harbour United in the last Premier Cup"):
        self.seen, self.answer, self.whole = [], answer, whole
        core.router.structured, core.router.call = self.structured, self.call

    async def structured(self, job, messages, schema, **kw):
        text = "\n".join(str(m["content"]) for m in messages)
        self.seen.append(text)
        p, rep = schema["properties"], Reply(model="fake", provider="local")
        if "answer" in p:
            return {"answer": self.answer(text)}, rep
        if "request" in p:
            return {"request": self.whole}, rep
        return {k: [] if v.get("type") == "array" else "" for k, v in p.items()} | {"note": "", "actions": [{"do": "done", "text": "from the steps"}]}, rep

    async def call(self, job, messages, **kw):
        self.seen.append("chat")
        if kw.get("on_text"):
            await kw["on_text"]("From memory: Sathish.")
        return Reply(text="From memory: Sathish.", model="fake", provider="local")


async def test_the_ai_answer_of_a_search_engine_is_used_and_named(core):
    core.db.set("check_answers", False)  # the prompts are counted here, and the second look is one more
    m = Model(core, lambda t: "Mira Sol was the captain." if "Mira Sol" in t else "Harbour United won the last Premier Cup in 2026, beating Hill Town by 5 goals." if "The AI answer that search.test shows" in t else "NOT HERE")
    chat, a = await _say(core, None, "who won the last premier cup")
    assert a["content"] == "Harbour United won the last Premier Cup in 2026, beating Hill Town by 5 goals.\n\nThis comes from the AI answer on search.test, which can be wrong."
    seen = m.seen[-1]
    assert seen.count("beating Hill Town") == 1 and "sometimes wrong" in seen and "Ask a follow" not in seen.split("The AI answer that")[1] and "may include mistakes" not in seen.split("The AI answer that")[1]
    m.seen.clear()
    chat, a = await _say(core, chat, "who was the captain")  # it belongs to something recent, so it is not answered from memory
    assert a["content"] == "Mira Sol was the captain." and "chat" not in m.seen


async def test_what_customers_say_on_a_shop_page(core):
    core.db.set("check_answers", False)  # the prompts are counted here, and the second look is one more
    m = Model(core, lambda t: "It boils fast, but the lid breaks after a few months." if "summary of the customer reviews that the AI of hall.test wrote" in t else "NOT HERE")
    chat, _ = await _say(core, None, "open http://hall.test/kettle")
    chat, a = await _say(core, chat, "what do customers say")
    assert a["content"] == "It boils fast, but the lid breaks after a few months.\n\nThis comes from the summary of customer reviews that the AI of hall.test wrote." and m.seen[-1].count("cord is short") >= 1
    await core.browser.open("http://hall.test/")
    assert await core.browser.ai() == []
    await core.browser.open("http://search.test/?q=kaveri")
    assert await core.browser.ai() == []


async def test_the_same_search_is_not_typed_again(core):
    from tests.conftest import Script
    core.db.set("search_url", "http://search.test/?q=%s")
    s = Script(core, "http://search.test/?q=kaveri+river", [[{"do": "type", "id": "Search", "text": "kaveri river", "enter": True}]])
    await _say(core, None, "go to http://search.test/?q=kaveri+river and use the page to find the boat club")
    assert any("already shows the results of this search" in p for p in s.prompts)


@pytest.mark.parametrize("text", ["what do customers say", "is it worth buying", "show me the reviews", "is this good", "what are people saying about it", "any problems with it", "pros and cons"])
def test_asks_for_reviews(text):
    assert tools.REVIEWS.search(text)


def test_which_questions_belong_to_the_one_before():
    assert all(map(tools.fact_after, ("who was the captain", "and when was the final", "how many goals", "what was the score", "where was it played")))
    assert not any(map(tools.fact_after, ("write a poem", "who should i call", "thanks", "who was the first person to climb mount everest without oxygen")))


def test_save_it_as_a_list(tmp_path):
    from errand.db import DB
    db = DB(tmp_path / "x.db")
    q = lists.read("save it as my shopping list")
    assert q == {"do": "add", "list": "shopping", "x": "it"}
    assert lists.Lists(db).do(q, "Where do you want to shop?", "i need to buy rice, dal and oil").endswith("- Rice\n- Dal\n- Oil")
    assert lists.Lists(db).do(lists.read("add these to my packing list"), "Sure.", "what is the capital of france?") == "What should I add to your packing list?"
