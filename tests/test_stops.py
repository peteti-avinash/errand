"""Where a run has to stop: at a warning of the browser, and when no search engine gives anything."""
import asyncio
import datetime as dt
from types import SimpleNamespace

import pytest

from errand import once
from errand.agent import loop as L
from errand.agent.loop import Finished, Run


async def test_a_security_warning_is_never_pressed_away(core):
    """It pressed "Advanced" and "Proceed to www.tsspdcl.in (unsafe)" by itself."""
    q = "how much is the current bill for 250 units"
    run = Run(core, None, q, q, clean=False, words=q)
    pressed = []

    class Page:
        async def info(self, gid):
            pressed.append(gid)
    run.b = Page()
    run.snap = SimpleNamespace(url="chrome-error://chromewebdata/", ids={3}, card=False, site="chromewebdata")
    for do in ("click", "type", "select"):
        ok, why = await run.act({"do": do, "id": 3, "text": "x"})
        assert not ok and "nothing on it may be pressed" in why
    assert not pressed


async def test_the_same_question_in_other_words_ends(core, script, monkeypatch):
    monkeypatch.setattr(L, "in_the_news", lambda q: f"http://search.test/?q={q.replace(' ', '+')}")
    q = "how much is the current bill for 250 units"
    s = script("http://search.test/?q=a", *[[{"do": "open", "text": f"current bill words number w{i}"}] for i in range(12)])
    await core.browser.start()
    run = Run(core, None, q, q, clean=False, words=q)
    run.in_news = True

    async def fine(q):  # Bing fills an empty list of news with links of its own, so the list does not look empty
        return None
    run.sense = fine
    try:
        await asyncio.wait_for(run.steps(), 40)
    except Finished as e:
        assert e.status == "unfinished", (run.history, run.news_asked, run.n, e.text)
    except Exception as e:  # the stand-in has nothing for the closing answer
        assert run.news_asked, e
    assert len(run.news_asked) == 5 and run.n < 8, (run.history, run.lost, run.status, run.n)


NOW = dt.datetime(2026, 12, 25, 7, 30).timestamp()


@pytest.mark.parametrize("text,when", [("tomorrow 6 am wake me up", "26 06:00"), ("6 am wake me up", "26 06:00"), ("tomorrow morning 6 wake me up", "26 06:00"), ("wake me up tomorrow morning 6", "26 06:00"), ("saturday 7 wake me up", "26 07:00"), ("wake me up saturday 7", "26 07:00"),
                                       ("tomorrow at 17:30 wake me up", "26 17:30"), ("wake me up on 28 december at 6", "28 06:00"), ("wake me up in 20 minutes", "25 07:50"), ("remind me tomorrow morning to take 6 tablets", "26 08:00")])
def test_when_to_wake(text, when):
    assert dt.datetime.fromtimestamp(once.read(text, NOW)["next"]).strftime("%d %H:%M") == when


def test_what_is_no_alarm():
    assert once.read("is 6 am too early to wake me up", NOW) is None and once.read("my dog can wake me up", NOW) is None


async def test_a_wake_up_call_says_what_it_cannot_do(core):
    chat = core.send(None, "tomorrow 6 am wake me up")
    await asyncio.wait_for(core.turns[chat], 20)
    assert "set the alarm on your phone too" in core.messages(chat)[-1]["content"]
