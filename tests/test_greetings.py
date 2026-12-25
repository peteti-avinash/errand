"""Ready messages in Telugu and Hindi: no model writes them."""
import asyncio
import difflib
import re

import pytest

from errand import greetings as g
from errand.agent.scripts import garbled, sounds
from errand.core import Core


@pytest.mark.parametrize("text, when, lang, who, name", [
    ("amma puttinaroju ki telugu lo oka chinna message rayi", "birthday", "telugu", 0, ""), ("write a birthday message for my friend in telugu", "birthday", "telugu", 9, ""), ("birthday wishes message to Ravi in hindi", "birthday", "hindi", -1, "Ravi"),
    ("sankranti message in telugu", "sankranti", "telugu", -1, ""), ("diwali message for my boss in hindi", "diwali", "hindi", 8, ""), ("diwali message for office in telugu", "diwali", "telugu", 8, ""), ("christmas wishes in telugu", "christmas", "telugu", -1, ""),
    ("అమ్మ పుట్టినరోజుకి ఒక మెసేజ్ రాయి", "birthday", "telugu", 0, ""), ("माँ के जन्मदिन के लिए एक छोटा सा मैसेज लिखो", "birthday", "hindi", 0, ""), ("anniversary message for my parents in telugu", "anniversary", "telugu", 8, ""),
])
def test_what_is_wanted(text, when, lang, who, name):
    q = g.read(text)
    assert (q["when"], q["lang"], q["who"], q["name"]) == (when, lang, who, name)


@pytest.mark.parametrize("text", [
    "write a birthday message for amma in telugu and mention her garden", "birthday message for amma", "what is the telugu word for message", "translate this message to telugu: sorry", "write a sorry message to my boss in telugu for being late", "congrats message to my brother in hindi for new job",
    "remind me to send a birthday message to amma in telugu", "when is diwali", "thanks",
])
def test_what_a_model_has_to_write(text):
    assert g.read(text) is None


def test_every_text_reads_the_way_it_is_written():
    bare = lambda t: re.sub(r"(.)\1+", r"\1", re.sub(r"[^a-z]", "", t.lower().replace("sh", "s").replace("th", "t").replace("ee", "i").replace("oo", "u")))
    for k, both in [*g.TEXTS.items(), ("parent", g._PARENT)]:
        for lang, forms in both.items():
            for script, read in forms:
                assert not garbled(script) and not re.search(r"[A-Za-z]", script) and read.isascii(), (k, lang)
                assert len(re.findall(r"[.!।]", script)) == len(re.findall(r"[.!]", read)), (k, lang)
                if lang == "telugu":
                    assert difflib.SequenceMatcher(None, bare(sounds(script)), bare(read), autojunk=False).ratio() > .85, (k, read)


def test_near_and_polite():
    say = lambda t, last=None: g.answer(g.read(t, last))
    first = g.read("birthday message for amma in telugu")
    assert g.answer(first).startswith("అమ్మా, పుట్టినరోజు శుభాకాంక్షలు! నువ్వు నా కోసం") and "Amma, Puttinaroju subhakankshalu! Nuvvu naa kosam" in g.answer(first) and "Say “polite”" in g.answer(first)
    assert "మీరు నా కోసం" in say("polite", first) and "మీరు నా కోసం" in say("for nanna", first) and say("for Suresh", first).startswith("Suresh, పుట్టినరోజు") and say("in hindi", first).startswith("माँ, जन्मदिन")
    assert "దీపావళి" in say("and for diwali", first) and "Say “" not in say("and for diwali", first)
    assert all(g.read(t, first) is None for t in ("thanks", "make it longer", "shorter", "sorry", "what is the weather", "ok"))


async def test_in_a_chat_without_a_model(tmp_path):
    core = Core(tmp_path)

    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call
    chat = core.send(None, "amma puttinaroju ki telugu lo oka chinna message rayi")
    await asyncio.wait_for(core.turns[chat], 20)
    core.send(chat, "in hindi")
    await asyncio.wait_for(core.turns[chat], 20)
    said = [m["content"] for m in core.messages(chat) if m["role"] == "assistant"]
    assert said[0].startswith("అమ్మా, ") and said[1].startswith("माँ, ")
    await core.close()
