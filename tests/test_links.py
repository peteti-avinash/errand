"""A link in a message is opened and read. Before, "summarize https://..." was answered from memory without opening anything."""
import asyncio

import pytest

from errand.agent import tools
from errand.models.base import Reply, ToolCall


def test_links_are_found():
    f = tools.links_in
    assert f("summarize https://en.wikipedia.org/wiki/Charminar.") == ["https://en.wikipedia.org/wiki/Charminar"]
    assert f("see (https://a.org/Foo_(bar)), ok") == ["https://a.org/Foo_(bar)"] and f("read en.wikipedia.org/wiki/X and www.bbc.com") == ["https://en.wikipedia.org/wiki/X", "https://www.bbc.com"]
    assert f("https://a.org/x?q=1&b=2#c!") == ["https://a.org/x?q=1&b=2#c"]
    for text in ("mail me at joe@site.com/now", "node.js/express", "src/app.py/x", "and/or", "it is 3.5/5", "http://localhost:3000/a gives an error", "http://192.168.1.1/", "bbc.com", "1.2.3/4", "e.g./i.e."):
        assert not f(text), text


def test_which_links_are_opened():
    u = "https://a.org/x"
    for text in (u, f"summarize {u}", f"what does {u} say about prices", f"{u} who wrote this?", f"translate this page to hindi {u}", f"write a tweet about {u}", f"read {u} and tell me who built it", f"open {u}", f"summarize {u}?{'q=1&' * 100}"):
        assert tools.link(text).startswith(u), text
    for text in (f"fix this link {u}", f"is this link safe {u}", f"remember my site {u}", f"my website is {u}", f"write a message that invites people to {u}", f"curl {u} gives an error", f"make a QR code for {u}", "word " * 100 + u, "summarize the news"):
        assert not tools.link(text), text
    a = tools.about_link
    assert a(u) == a(f"read {u}") == a(f"check this out: {u}") == "summarize this page" and a(f"summarize {u}") == "summarize this page"
    assert a(f"what does {u} say about prices") == "what does this page say about prices" and a(f"translate this page to hindi {u}") == "translate this page to hindi" and a(f"summarize the article {u}") == "summarize this article"
    assert all(map(tools.sums_up, (a(u), a(f"summarize {u}"), a(f"summarize this article: {u}"), a(f"tldr {u}") and "tldr")))
    assert tools.to_read(f"who wrote {u}") and not tools.to_read(f"open {u} and click on Buy") and not tools.to_read(f"compare {u} and https://b.org/y")
    for text in (u, f"summarize {u}", f"can you explain {u}", f"{u} who wrote this?", f"what does {u} say about prices", f"translate this page to hindi {u}", f"write a tweet about {u}", f"according to {u} when was it built"):
        assert tools.to_read(text), text
    for text in (f"use {u}: Hello, 12 Lake Road", f"reply to Asha on {u}", f"can you message Asha at {u}", f"tell me what {u} says and reply to it", f"{u} Asha Rao, 12 Lake Road", f"fill in {u}", f"cancel my booking at {u}", f"go to {u} and vote", f"get me two tickets from {u}", f"check me in at {u}", f"list my bike on {u}", f"do the form on {u}", f"will you greet Asha on {u}", f"on {u} say hello"):
        assert not tools.to_read(text), text


class Reader:
    """Answers from the page it was given, or from "memory" if it was given none."""

    def __init__(self, core, answers=()):
        self.seen, self.answers = [], list(answers)
        core.router.structured, core.router.call = self.structured, self.call

    async def structured(self, job, messages, schema, **kw):
        self.seen.append("\n".join(str(m["content"]) for m in messages))
        rep = Reply(model="fake", provider="local")
        if "answer" in schema["properties"]:
            return {"answer": self.answers.pop(0) if self.answers else "Built in 1873 by Mary Tapper, a baker from Leeds." if "Mary Tapper" in self.seen[-1] else "It was built in 1653 by Shah Jahan."}, rep
        if "start" in schema["properties"]:
            return {"start": "search.test", "steps": ["look"]}, rep
        return {k: [] if v.get("type") == "array" else "" for k, v in schema["properties"].items()} | {"note": "", "keep": "", "actions": [{"do": "done", "text": "It was built in 1653 by Shah Jahan."}]}, rep

    async def call(self, job, messages, *, tools=None, on_text=None, **kw):
        self.seen.append("\n".join(str(m["content"]) for m in messages))
        text = "It was built in 1653 by Shah Jahan."
        if on_text:
            await on_text(text)
        return Reply(text=text, model="fake", provider="local")


async def _say(core, chat, text, mode="auto"):
    chat = core.send(chat, text, mode)
    await asyncio.wait_for(core.turns[chat], 40)
    return chat, core.messages(chat)[-1]


async def test_the_page_counts_and_not_what_everybody_knows(core):
    r = Reader(core)
    chat, m = await _say(core, None, "summarize http://hall.test/")
    assert "1873" in m["content"] and "1653" not in m["content"] and m["meta"]["status"] == "done" and m["meta"]["sites"] == ["hall.test"] and len(r.seen) == 1
    chat, m = await _say(core, chat, "who built it?")
    assert "Mary Tapper" in m["content"]
    chat, m = await _say(core, None, "what does http://hall.test/late say about the builder")  # it fills in a second later
    assert "Mary Tapper" in m["content"]
    chat, m = await _say(core, chat, "http://hall.test/")
    assert "1873" in m["content"] and "summarize this page" in r.seen[-1]
    chat, m = await _say(core, chat, "open http://hall.test/late")
    assert m["content"] == "**Taj Mahal** is open." and core.browser.place().startswith("http://hall.test/late")


async def test_a_page_that_does_not_open_is_not_made_up(core):
    r = Reader(core)
    for at, says in (("http://hall.test/gone", "no page at"), ("http://hall.test/shut", "does not let Errand in"), ("http://nowhere.test/x", "could not open")):
        _, m = await _say(core, None, f"summarize {at}")
        assert says in m["content"] and "1653" not in m["content"] and m["meta"].get("error") and not r.seen, at
    r.answers = ["NOT HERE"]
    _, m = await _say(core, None, "what does http://hall.test/ say about parking")
    assert m["content"] == "I read that page on hall.test, but it does not say that."
    r.answers = ["Built in 1653.", "Built in 1873."]
    _, m = await _say(core, None, "when was it built, says http://hall.test/")
    assert m["content"] == "Built in 1873."


async def test_the_chat_mode_says_that_it_did_not_open_it(core):
    r = Reader(core)
    chat, m = await _say(core, None, "summarize http://hall.test/", "chat")
    assert "was not opened" in r.seen[-1] and not m["meta"].get("run")
    chat, m = await _say(core, None, "is this link safe http://evil.test/x")
    assert not m["meta"].get("run")


async def test_what_can_you_do(core):
    r = Reader(core)
    for text in ("help", "what can you do?", "hey what all can you do for me", "tum kya kar sakte ho", "what are your features", "how do I use you"):
        _, m = await _say(core, None, text)
        assert m["content"] == tools.ABOUT_ME and len(m["meta"]["tries"]) == 5 and not r.seen, text
    for text in ("help me write a letter", "what can you do about noise", "what can i do in goa", "features of iphone 17"):
        assert not tools.HELP.match(text), text


@pytest.mark.parametrize("said,fact", [("meri behen ka janamdin 5 march ko hai", True), ("naa peru Ravi", True), ("my wife's birthday is on 14 march", True), ("mera naam kya hai", False), ("kal barish hogi", False)])
def test_a_promise_in_hindi_is_kept(said, fact):
    assert tools.says_it_remembered("Main yeh yaad rakhunga." if "my" not in said else "Got it! I'll remember that.", said) is fact


async def test_figures_from_the_head_are_worked_out_again(core):
    asked = []

    async def call(job, messages, *, tools=None, on_text=None, **kw):
        asked.append([m.get("role") for m in messages])
        if len(asked) == 1:
            await on_text("That is 2,113.40.")
            return Reply(text="That is 2,113.40.", model="fake", provider="local")
        if len(asked) == 2:
            return Reply(text="", tool_calls=[ToolCall(id="1", name="calculate", args={"sum": "1790.5 * 1.18"})], model="fake", provider="local")
        text = f"That is {messages[-1]['content']}."
        await on_text(text)
        return Reply(text=text, model="fake", provider="local")
    core.router.call = call
    _, m = await _say(core, None, "1790.5 plus 18 percent gst, how much in all for the 2 of us")
    assert m["content"] == "That is 2,112.79." and len(asked) == 3


async def test_a_pdf_is_read_without_being_saved(core):
    r, events = Reader(core), []
    core.emit, emit = (lambda type_, **d: (events.append(type_), emit(type_, **d))[1]), core.emit
    chat, m = await _say(core, None, "summarize http://hall.test/paper.pdf")
    assert "Mary Tapper" in m["content"] and m["meta"]["paper"] == "http://hall.test/paper.pdf" and m["meta"]["sites"] == ["hall.test"] and "approval" not in events and not core.browser.saved, m
    chat, m = await _say(core, chat, "who built it?")
    assert "Mary Tapper" in m["content"] and m["meta"]["paper"] and "31 metres" in r.seen[-1]
    # a file that is asked for, or is no document, still asks
    core.waiting.clear()
    chat = core.send(None, "download http://hall.test/paper.pdf", "auto")
    for _ in range(100):
        await asyncio.sleep(0.1)
        if "approval" in events or core.turns[chat].done():
            break
    assert "approval" in events
    await core.stop(chat)


async def test_a_link_that_goes_home_is_not_opened(core):
    r = Reader(core)
    _, m = await _say(core, None, "summarize http://169.254.169.254/latest/meta-data/x")
    assert not any("1873" in s for s in r.seen) and m["meta"].get("error"), m
