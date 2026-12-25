"""A script that has to last 45 seconds."""
import asyncio

from errand import timed
from errand.models.base import Reply


def test_how_long_it_has_to_last():
    assert [timed.wanted(t) for t in ("write script for 2nd one 45 seconds", "make a 1 minute speech on independence day", "give me a youtube short script 30 seconds")] == [45, 60, 30]
    assert not any(map(timed.wanted, ("how many seconds in a minute", "set a timer for 5 minutes", "write a short note on rain in 5 minutes", "write a script")))


def test_only_what_is_said_counts():
    script = "Here is a 45-second script:\n\n**[0:00–0:05]**\nOn a cold day the tank burst.\n\n(music)\nNobody was ready.\n\n---\n\n*Assumed: a fast style with pictures.*"
    assert timed.spoken(script + " " * 200) == 10 and "4 seconds (10 words)" in timed.lasts(script + " " * 200)
    marked = "[0-5s] Black-and-white pictures of Boston streets.\nNarrator: It was a cold day in Boston.\n\n[5-20s] An old photo.\nNarrator: Then the tank burst."
    assert timed.spoken(marked) == 11  # what is seen is not said


def test_the_right_number_of_words():
    text = "one two three four five six seven eight nine ten eleven twelve"
    assert timed.counted(text + "\n\n**About 100 words.**").endswith("**About 12 words.**") and timed.counted(text + "\n\n(12 words)") == text + "\n\n(12 words)" and timed.counted(text) == text


async def test_too_long_is_written_again(core):
    asked = []

    async def call(job, messages, **kw):
        asked.append(messages[-1]["content"])
        out = "word " * (160 if len(asked) == 1 else 110)
        await kw["on_text"](out)
        return Reply(text=out, model="m", provider="p")
    core.router.call = call
    chat = core.send(None, "write a youtube short script about tea, 45 seconds")
    await asyncio.wait_for(core.turns[chat], 20)
    said = core.messages(chat)[-1]["content"]
    assert len(asked) == 2 and "45 seconds read aloud are about 112 words" in asked[0] and "160 words to say, which takes about 64 seconds" in asked[1] and said.endswith("*Read aloud, this takes about 44 seconds (110 words).*")
