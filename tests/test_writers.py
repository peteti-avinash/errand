"""A model that cannot write Telugu hands over to one that can."""
import asyncio

from errand.agent.scripts import strayed
from errand.models.base import ModelError, Reply

BAD, GOOD = "నువ్వు తెలుగులో లేavao లేయర్ కావాలి అని", "గౌరవనీయులైన అయ్యా, నాకు జ్వరం వచ్చింది. రెండు రోజులు సెలవు కావాలి."


def models(core, provider, said, own=()):
    """said: what each model writes. The first one is the chosen one."""
    first, asked = next(iter(said)), []

    async def call(job, messages, **kw):
        await kw["on_text"](said[first])
        return Reply(text=said[first], model=first, provider=provider)

    async def alone(pid, m, messages, **kw):
        asked.append(m)
        if said[m] is None:
            await asyncio.sleep(30)
        if said[m] == "":
            raise ModelError("server", "out of order")
        return Reply(text=said[m], model=m, provider=pid)

    async def names(pid):
        return list(own) if pid == "local" else list(said)
    core.router.call, core.router.alone, core.router.models = call, alone, names
    core.router.is_local = lambda pid: pid == "local"
    return asked


async def say(core, text="write a leave letter in telugu"):
    chat = core.send(None, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return core.messages(chat)[-1]


async def test_another_model_writes_it_and_is_remembered(core):
    asked = models(core, "nvidia", {"nemotron": BAD, "gemma-3-4b-it": GOOD, "glm-5": GOOD, "qwen4-35b": None, "step-5": GOOD})
    m = await say(core)
    assert m["content"] == GOOD and m["meta"]["model"] == "glm-5" and "care" not in m["meta"] and set(asked) == {"glm-5", "qwen4-35b"}  # not the tiny one, not an unknown one
    asked.clear()
    assert (await say(core))["content"] == GOOD and asked == ["glm-5"] and core.db.get("writers") == {"Telugu": ["nvidia", "glm-5"]}


async def test_when_no_other_model_can_it_says_so(core):
    models(core, "nvidia", {"nemotron": BAD, "glm-5": BAD, "qwen4-35b": ""})
    m = await say(core)
    assert m["content"] == BAD and "nemotron is weak at it" in m["meta"]["care"] and not core.db.get("writers")


async def test_a_local_model_never_hands_over_to_the_cloud(core):
    asked = models(core, "local", {"small": BAD, "glm-5": GOOD})
    m = await say(core)
    assert m["content"] == BAD and "not written properly" in m["meta"]["care"] and not asked


async def test_good_text_stays(core):
    asked = models(core, "nvidia", {"nemotron": GOOD, "glm-5": GOOD})
    assert (await say(core))["meta"]["model"] == "nemotron" and not asked


def test_an_answer_in_the_wrong_letters():
    ask = "గణతంత్ర దినోత్సవం గురించి చిన్న వ్యాసం రాయండి"
    assert strayed("Mi piliche Republic Day essay content: January 26 India entry India Republican constitution, India Republic ayyindi.", ask) == "Telugu"
    assert not strayed("జనవరి 26న భారతదేశం గణతంత్ర దినోత్సవాన్ని జరుపుకుంటుంది. ఈ రోజు రాజ్యాంగం అమలులోకి వచ్చింది.", ask)
    assert not strayed("Republic Day is on 26 January. On that day the constitution came into force.", ask + " in english") and not strayed("Republic Day is on 26 January every year in India, a holiday.", "republic day gurinchi cheppu")


async def test_an_installed_model_writes_it_first(core, monkeypatch):
    """A letter in Telugu took 74 seconds and was of no use, while a model that can write it was on the computer all the time."""
    from errand.models import gpu

    async def free(*a):
        return True
    monkeypatch.setattr(gpu, "wait_until_free", free)
    monkeypatch.setattr(gpu, "low_memory", lambda *a: False)
    asked = models(core, "nvidia", {"nemotron": BAD, "glm-5": GOOD, "gemma4:12b": GOOD}, own=["qwen3.5:9b", "gemma4:12b", "gemma3:1b"])
    m = await say(core)
    assert m["content"] == GOOD and asked == ["gemma4:12b"] and m["meta"]["local"] and "care" not in m["meta"]
    asked.clear()
    chat = core.send(None, "write a leave letter")
    core.router.call = lambda job, messages, **kw: hand(kw)

    async def hand(kw):
        await kw["on_text"]("Respected Sir, I need two days of leave.")
        return Reply(text="Respected Sir, I need two days of leave.", model="nemotron", provider="nvidia")
    await asyncio.wait_for(core.turns[chat], 20)
    chat = core.send(chat, "now in telugu")
    await asyncio.wait_for(core.turns[chat], 20)
    assert core.messages(chat)[-1]["content"] == GOOD and asked == ["gemma4:12b"]  # at once, without the model that cannot


def test_the_same_in_another_language():
    from errand.agent.scripts import same_in
    assert [same_in(t) for t in ("now in telugu", "translate it to hindi", "can you write this in tamil", "same in marathi pls", "give me the letter in telugu")] == ["Telugu", "Hindi", "Tamil", "Marathi", "Telugu"]
    assert not any(same_in(t) for t in ("write a poem in telugu", "what is telugu", "telugu movies", "translate to telugu: i am late", "now in french"))


async def test_a_word_that_stayed_english_is_translated_too(core, monkeypatch):
    from errand.agent.scripts import left_over
    from errand.models import gpu
    first, asked = "నా సోదరి వివాహం scheduled చేయబడింది", []
    assert left_over(first + " https://example.org/page WhatsApp me@mail.com") == ["scheduled"]

    async def free(*a):
        return True

    async def alone(pid, m, messages, **kw):
        asked.append(messages[-1]["content"])
        return Reply(text=first if len(asked) == 1 else GOOD, model=m, provider=pid)
    monkeypatch.setattr(gpu, "wait_until_free", free)
    monkeypatch.setattr(gpu, "low_memory", lambda *a: False)
    models(core, "nvidia", {"nemotron": "Respected Sir, I need two days of leave."}, own=["gemma4:12b"])
    core.router.alone = alone
    chat = core.send(None, "write a leave letter")
    await asyncio.wait_for(core.turns[chat], 20)
    core.send(chat, "now in telugu")
    await asyncio.wait_for(core.turns[chat], 20)
    assert core.messages(chat)[-1]["content"] == GOOD and len(asked) == 2 and "still in English: scheduled" in asked[1]


async def test_a_script_in_telugu_goes_to_the_one_that_can_at_once(core, monkeypatch):
    """The cloud model thought for 49 seconds and gave Telugu in English letters."""
    from errand.agent.scripts import missing
    from errand.models import gpu

    async def free(*a):
        return True
    monkeypatch.setattr(gpu, "wait_until_free", free)
    monkeypatch.setattr(gpu, "low_memory", lambda *a: False)
    asked = models(core, "nvidia", {"nemotron": BAD, "gemma4:12b": GOOD}, own=["gemma4:12b"])
    chat = core.send(None, "write a 30 sec reel script about filter coffee in telugu")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert m["content"] == GOOD and asked == ["gemma4:12b"] and m["meta"]["local"]
    core.send(chat, "now make it funny")
    await asyncio.wait_for(core.turns[chat], 20)
    assert asked == ["gemma4:12b"] * 2  # and it stays with that one
    assert missing("Filter coffee", "write a leave letter in telugu") == "Telugu" and not any(missing("x", t) for t in ("write a caption in telugu in english letters", "give me 5 movies in telugu", "make a list of songs in tamil"))
