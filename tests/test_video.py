"""Questions about one video: from the words that are spoken in it, never from memory."""
import asyncio

import pytest

from errand import totals, video
from errand.agent.loop import Finished, Run

LINES = ["0:12 12 seconds So in college", "0:19 19 seconds I wrote papers.", "1:03 1 minute, 3 seconds Then the panic monster woke up.", "1:02:03 1 hour, 2 minutes, 3 seconds Thank you"]


def test_which_video_and_what_is_asked():
    assert video.of("https://youtu.be/arj7oStGLkU?t=3") == video.of("see https://www.youtube.com/watch?list=x&v=arj7oStGLkU now") == video.of("https://youtube.com/shorts/arj7oStGLkU") == "arj7oStGLkU"
    assert not video.of("https://www.youtube.com/@TED") and not video.of("https://example.org/watch?v=arj7oStGLkU")
    for t in ("what does he say about sleep", "at what minute does he talk about the ted talk", "summarise this video", "key points please", "tell me what he says in the video", "what is this video about"):
        assert video.about(t), t
    for t in ("play this video", "open the second one", "who made it", "like the video", "download it"):
        assert not video.about(t), t


def test_parts_and_times():
    ps = video.parts(LINES)
    assert ps == [("0:12", "So in college I wrote papers."), ("1:03", "Then the panic monster woke up."), ("1:02:03", "Thank you")]
    a = video.linked("He was in college [0:12]. The monster wakes [1:20], and ends [9:59:59].", "arj7oStGLkU", ps)
    assert a == "He was in college [0:12](https://www.youtube.com/watch?v=arj7oStGLkU&t=12s). The monster wakes [1:03](https://www.youtube.com/watch?v=arj7oStGLkU&t=63s), and ends."
    assert video.linked("[1:10]", "x" * 11, ps) == f"At [1:03](https://www.youtube.com/watch?v={'x' * 11}&t=63s): “Then the panic monster woke up.”" and video.linked("No [0:12]", "x" * 11, ps) == "No, that is not said in the video."
    assert video.linked("A talk about waiting. - [0:12] college - [1:03] the monster", "x" * 11, ps).count("\n- [") == 2
    assert video.linked("Two places [0:12, 1:03]", "x" * 11, ps).count("](") == 2


@pytest.fixture
def clips(monkeypatch):
    import re
    monkeypatch.setattr(video, "WATCH", "http://www.tube.test/watch?v=")
    monkeypatch.setattr(video, "_VIDEO", re.compile(r"https?://www\.tube\.test/watch\?v=([\w-]{11})"))


async def ask(core, q, answer, **kw):
    one, seen = Run(core, None, q, q, clean=False, words=q, **kw), []

    async def think(messages, schema, max_tokens):
        seen.append(messages)
        return {"answer": answer}
    one.think = think
    with pytest.raises(Finished) as e:
        await one.open_link(q.split()[-1])
    return e.value, seen, one


async def test_from_the_captions(core, clips):
    await core.browser.start()
    e, seen, one = await ask(core, "summarise this video http://www.tube.test/watch?v=vid0000000a", "A story.\n- [1:03] nobody had slept")
    assert e.text == "**[He Said Yes to Everyone #shorts - Tube](http://www.tube.test/watch?v=vid0000000a)**\n\nA story.\n- [1:03](http://www.tube.test/watch?v=vid0000000a&t=63s) nobody had slept"
    assert "[1:03] Nobody had slept." in seen[0][1]["content"] and "minute, 3 seconds" not in seen[0][1]["content"] and one.paper_at.endswith("vid0000000a")
    from tests.sites import W
    W.reset()
    e, *_ = await ask(core, "what does he say about cats http://www.tube.test/watch?v=vid0000000a", "NOT HERE")
    assert "not said in the video" in e.text and not W.requests  # the words are kept, so the page is not opened again


async def test_without_captions_it_says_so(core, clips):
    await core.browser.start()
    e, *_ = await ask(core, "summarise this video http://www.tube.test/watch?v=vid0000000d", "It is about a table leg.")
    assert e.text.startswith("This video has no captions") and "table leg" in e.text


async def test_a_question_after_the_summary_goes_back_to_the_video(core, monkeypatch):
    """"At what minute" was answered from memory: 1:46, which was made up."""
    asked = []

    async def browse(chat_id, task, *a, **k):
        asked.append(task)
        core.add_message(chat_id, "assistant", "It is about waiting.", run=1, status="done", paper="https://www.youtube.com/watch?v=arj7oStGLkU")
    async def call(job, messages, **k):
        from errand.models.base import Reply
        await k["on_text"]("You're welcome!")
        return Reply(text="You're welcome!", model="m")
    monkeypatch.setattr(core, "_browse", browse)
    monkeypatch.setattr(core.router, "call", call)
    chat = None
    for t in ("summarise this video https://www.youtube.com/watch?v=arj7oStGLkU", "at what minute does he talk about the ted talk", "what does he say about the panic monster", "ok thanks", "explain the part about sleep in simple words"):
        chat = core.send(chat, t)
        await asyncio.wait_for(core.turns[chat], 20)
    assert asked.pop().startswith("explain the part about sleep in simple words https://") and asked[1:] == [f"{t} https://www.youtube.com/watch?v=arj7oStGLkU" for t in ("at what minute does he talk about the ted talk", "what does he say about the panic monster")]


def test_totals_of_amounts_from_and_to():
    t = "| Item | A month |\n|--|--|\n| Rent | 3,000 – 10,000 |\n| Gas | 1,000 – 1,500 |\n| Milk | 8,000 – 15,000 |\n| Cups | 2,000 – 4,000 |\n| **Total** | **16,000 – 44,500** |"
    assert totals.right(t).endswith("| **Total** | **14,000 – 30,500** |")
    t = "- Rent: ₹3,000 – ₹10,000 (depends on the place)\n- Gas: ₹1,000 – ₹1,500\n- Milk: ₹8,000\n\n**Monthly total: about ₹10,000 – ₹30,000**"
    assert totals.right(t).endswith("**Monthly total: about ₹12,000 – ₹19,500**")
    for t in ("- Rent: ₹3,000 – ₹10,000\n- Gas: ₹1,000 – ₹1,500\n- Milk: ₹8,000\n\nTotal: about ₹12,000 – ₹20,000", "- Tea: 10 to 20 per cup\n- Milk: 5 to 9\n- Gas: 5 to 9\nTotal: 100 to 200", "- Rent: 5 to 9\n- Discount: 1 to 2\n- Gas: 5 to 9\nTotal: 9 to 16",
              "- Day 1: 5 to 9 km\n- Day 2: walk\nTotal: 30 to 40 km"):
        assert totals.right(t) == t
