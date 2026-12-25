"""A report on the user's own channel: what is meant, what is read, what is worked out, and that nothing is played or changed."""
import json

import pytest

from errand import studio
from errand.agent.loop import Finished, Run
from errand.agent.tools import offered
from tests.sites import W

OPEN = "https://studio.youtube.com/channel/UCpracticechannel0000/analytics/tab-overview"


@pytest.mark.parametrize("text", ["analyse my youtube channel", "do a deep analysis on my channela", "review all my videos on youtube", "watch my channel and write a report", "can you audit my yt channel"])
def test_what_is_a_request_for_a_report(text):
    assert studio.wants(text) and studio.whole(text, OPEN, []) == ""


@pytest.mark.parametrize("text", ["how many videos are on my channel", "upload all my videos", "analyse mrbeast's channel", "do i have a good channel", "what is a channel report", "delete every video on my channel", "analyse my competitors on youtube",
                                  "analyse my sales", "play my videos on youtube", "write a report about the first world war", "watch all the videos in the folder"])
def test_what_is_not(text):
    assert not studio.wants(text) and not studio.whole(text, "https://example.org/", [])


def test_a_request_that_needs_what_was_said_before():
    for t in ("see and analysis all the videos", "no i am saying u to watch every video and write a report"):
        assert not studio.whole(t, "https://example.org/", ["hi"])
        assert studio.wants(studio.whole(t, OPEN, [])) and studio.wants(studio.whole(t, "", ["open my youtube studio"]))


def test_go_to_content_is_the_menu():
    there = "https://studio.youtube.com/channel/UCpracticechannel0000"
    assert studio.section("u should go for content", OPEN) == f"{there}/content" and studio.section("open shorts", OPEN) == f"{there}/videos/short" and studio.section("go to the dashboard", OPEN) == there
    assert not studio.section("go to content marketing", OPEN) and not studio.section("go to content", "https://example.org/") and not studio.section("what is in content", OPEN)


def test_lines_of_the_table():
    r = studio.a_row("0:47 Why He Risked It in 1939 #shorts 1,374 21.9% 6.8 20.7% 0:28 60.8% 1 9.1% 158 2.5% 26 23.2% 2 100%")
    assert (r["title"], r["long"], r["views"], r["hours"], r["average"], r["watched"], r["clicked"], r["likes"]) == ("Why He Risked It in 1939 #shorts", "0:47", 1374, 6.8, "0:28", 60.8, 2.5, 26)
    r = studio.a_row("8:57 The Dam 9 0.1% 0.1 0.4% — — 0 0.0% 66 0% 0 0.0% 0 0.0%")
    assert r["views"] == 9 and r["watched"] is None and r["shown"] == 66
    assert studio.a_row("Total 6,286 32.8 0:34 67.5% 11 3,491 1.5% 112 2")["views"] == 6286 and studio.a_row("Content Duration Views") is None


def test_only_the_words_and_only_given_figures():
    assert studio.spoken(["0:12 12 seconds So in college", "1:03 1 minute, 3 seconds I wrote 3 papers.", "1:02:03 1 hour, 2 minutes, 3 seconds Done"]) == "So in college I wrote 3 papers. Done"
    assert studio.honest("It has 1,374 views. That is 85% more than usual. The start is slow.", "Views 1,374") == "It has 1,374 views. The start is slow."


def test_an_offer_of_what_was_asked_for():
    said = "I need to open the Content section. Could you please guide me to it? Or would you like me to navigate there now?"
    assert offered(said, "no i am saying u to watch every video and write a report") and not offered(said, "how do i do that?") and not offered("Would you like me to make it shorter?", "write a poem about rain")


@pytest.fixture
def tube(monkeypatch):
    monkeypatch.setattr(studio, "HOST", "studio.tube.test")
    monkeypatch.setattr(studio, "HOME", "http://studio.tube.test/")
    monkeypatch.setattr(studio, "WATCH", "http://www.tube.test/watch?v=")


async def answers(messages, schema, max_tokens):
    if "videos" in schema["properties"]:
        assert schema["properties"]["videos"]["minItems"] == messages[1]["content"].count("Spoken words:") + messages[1]["content"].count("could not be read")
        ns = [int(x) for x in __import__("re").findall(r"^Video (\d+):", messages[1]["content"], __import__("re").M)]
        return {"videos": [{"n": n, "about": f"Story number {n}.", "strong": "It opens with a date. It has 99999 views.", "weak": "The first sentence is slow.", "better": "Start with the danger."} for n in ns[:3]]}  # it stops too early, like the real one
    return {"stands_out": ["Stories about one person do best.", "It grew by 4321%."], "next": ["Name the person in the title."]}


async def test_the_whole_report(core, tube, monkeypatch):
    await core.browser.start()
    q = "watch every video on my youtube channel and write a report"
    one, asked = Run(core, None, q, q, clean=False, words=q), []

    async def think(messages, schema, max_tokens):
        asked.append(messages)
        return await answers(messages, schema, max_tokens)
    one.think = think
    with pytest.raises(Finished) as e:
        await one.by_studio()
    t = e.value.text
    assert t.startswith("## Report: Old Stories") and "**2 videos and 4 Shorts**" in t and "3,254 views" in t and "He Said Yes to Everyone" in t and "**1,374 views** (42% of all) · 60.8% watched on average" in t
    assert t.index("He Said Yes") < t.index("**2. [The Wall") < t.index("**3. [The Blast") and "Name the person in the title." in t and "Start with the danger." in t
    assert t.count("Start with the danger.") == 6
    assert "99999" not in t and "4321" not in t  # figures that nobody gave
    assert "in 5 of 6 videos" in t and "Would You Ask Him Back?" in t.split("### How I looked")[1] and "Would You Ask" not in t.split("### How I looked")[0]
    assert "cold morning in 1889" in json.dumps(asked) and "5 seconds" not in json.dumps(asked)
    seen = [p for _, h, p, _ in W.requests if h.endswith("tube.test")]
    assert "/watch" in seen and not any("videoplayback" in p or "stats" in p for p in seen) and core.browser.silent is None  # nothing was played, so nothing is counted
    assert all(m == "GET" for m, h, *_ in W.requests if h.endswith("tube.test"))


async def test_only_what_is_in_the_window_is_listed(core):
    """The menu under "Advanced mode" was pressed again and again, although the window lay over it."""
    await core.browser.start()
    await core.browser.open("http://studio.tube.test/channel/UCpracticechannel0000/analytics/explore")
    await core.browser.settle()
    s = await core.browser.snapshot()
    rows = [t for _, t in s.rows]
    assert s.popup and any("A window lies over the page" in t for t in rows) and any('"Breakdown"' in t for t in rows) and not any('"Content"' in t or "Below the window" in t or "(covered)" in t for t in rows)
    await core.browser.open("http://studio.tube.test/channel/UCpracticechannel0000/videos/short")
    await core.browser.settle()
    s = await core.browser.snapshot()
    assert not s.popup and any('"Content"' in t for _, t in s.rows)


async def test_the_sentences_of_a_real_chat(core, tube, monkeypatch):
    """"No, I am saying you to watch every video and write a report" was answered with "would you like me to navigate there now?"."""
    import asyncio
    asked = []

    async def browse(chat_id, task, *a, **k):
        asked.append((task, k.get("words")))
        core.add_message(chat_id, "assistant", "The report", run=1, status="done")

    async def call(job, messages, **k):
        text = "I need to open the Content section first. Would you like me to navigate there now?"
        await k["on_text"](text)
        from errand.models.base import Reply
        return Reply(text=text, model="m")
    monkeypatch.setattr(core, "_browse", browse)
    monkeypatch.setattr(core.router, "call", call)
    chat = 0
    for t in ("do a deep analysis on my youtube channela", "see and analysis all the videos", "no i am saying u to watch every video and write a report", "go into every one of them now please"):
        chat = core.send(chat or None, t)
        await asyncio.wait_for(core.turns[chat], 20)
    assert len(asked) == 4 and all(studio.wants(t) for t, _ in asked[:3]) and asked[0][0] == "do a deep analysis on my youtube channela" and asked[3][0] == "go into every one of them now please"
