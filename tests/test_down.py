""""Is WhatsApp down?": from the website itself, and never a guess."""
import asyncio

import httpx
import pytest

from errand import down
from errand.core import Core


@pytest.mark.parametrize("text,host", [("whats app is down or only for me", "web.whatsapp.com"), ("is instagram down", "www.instagram.com"), ("why is chatgpt not working today", "chatgpt.com"), ("is example.com down?", "example.com"), ("youtube not opening", "www.youtube.com"),
                                       ("is my laptop down", ""), ("sit down", ""), ("how to get google working", ""), ("is the market down today", ""), ("is amazon stock down", ""), ("youtube", "")])
def test_what_is_asked(text, host):
    assert (down.read(text) or {"host": ""})["host"] == host


def service(codes):
    def go(r):
        x = codes[r.url.host]
        if x is None:
            raise httpx.ConnectError("no")
        return httpx.Response(x) if isinstance(x, int) else httpx.Response(200, json={"status": {"indicator": x[0], "description": x[1]}})
    return httpx.MockTransport(go)


async def test_what_is_said():
    async def yes():
        return True

    async def no():
        return False

    def door(x):
        async def knock(host):
            return x
        return knock
    hub, wa = down.read("is github down"), down.read("is whatsapp down")
    good = ("none", "All Systems Operational")
    assert (t := await down.answer(hub, service({"github.com": 200, "www.githubstatus.com": good}), yes)).startswith("**GitHub is up**") and "says “All Systems Operational”" in t
    assert "“Partial outage”. The website itself still answers" in await down.answer(hub, service({"github.com": 200, "www.githubstatus.com": ("minor", "Partial outage")}), yes)
    assert "seems to be down" in await down.answer(wa, service({"web.whatsapp.com": 503}), yes) and "is up" in await down.answer(wa, service({"web.whatsapp.com": 403}), yes)
    gone = service({"web.whatsapp.com": None})
    assert "Your own internet" in await down.answer(wa, gone, no) and "does not answer" in await down.answer(wa, gone, yes, door("shut"))
    assert "I can't tell" in await down.answer(wa, gone, yes, door("open")) and "no website at" in await down.answer(wa, gone, yes, door("nowhere"))


async def test_in_the_chat(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    core = Core(tmp_path, transport=service({"web.whatsapp.com": 200}))
    chat = core.send(None, "is whatsapp down or only for me")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert m["content"].startswith("**WhatsApp is up**") and m["meta"]["tries"][0] == "Search the web: WhatsApp down today"
    await core.close()


def test_another_model_of_the_same_phone():
    """The page said that the iPhone 17 Pro is discontinued, and the answer told the user not to buy the iPhone 17, which was still sold."""
    from errand.agent.checks import endings, wrong_ending
    from errand.agent.tools import buy_or_wait
    seen = endings("Apple Discontinues iPhone 17 Pro and iPhone 17 Pro Max after the event.")
    assert "iPhone 17 Pro" in wrong_ending("The iPhone 17 was discontinued in September.", seen)
    assert not wrong_ending("The iPhone 17 Pro was discontinued.", seen) and not wrong_ending("The iPhone 17 is still sold.", seen) and not wrong_ending("iPhone 17 is discontinued.", [*seen, "the iPhone 17 is no longer sold"])
    assert buy_or_wait("is iphone 17 worth it or should i wait", "December 2026") == "is iphone 17 worth buying in December 2026" and buy_or_wait("should i buy ps5 now or wait", "May 2027") == "is ps5 worth buying in May 2027"
    assert not any(buy_or_wait(t, "May 2027") for t in ("is it worth it", "is gold worth buying now", "is he here now", "should i wait"))
