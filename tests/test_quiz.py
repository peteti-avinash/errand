"""A quiz in the chat."""
import asyncio

import httpx
import pytest

from errand import quiz
from errand.app import create_app, token
from errand.models.base import Reply


@pytest.mark.parametrize("text,n,about", [("quiz me on the solar system", 5, "the solar system"), ("quiz me", 5, ""), ("test me on class 10 physics", 5, "class 10 physics"), ("ask me 5 questions about india", 5, "india"), ("give me 10 mcqs on photosynthesis", 10, "photosynthesis"),
                                          ("make a quiz about cricket with 8 questions", 8, "cricket"), ("quiz me on this", 5, ""), ("20 mcq on python basics", 15, "python basics"), ("mcqs from this pdf", 5, ""), ("can you quiz me on what you just said", 5, "")])
def test_asked_for(text, n, about):
    w = quiz.wants(text)
    assert (w["n"], w["about"]) == (n, about)


@pytest.mark.parametrize("text", ["ask me a question", "make a quiz website", "what is a quiz", "test the app", "quiz", "write a quiz in python", "how to make a quiz", "best quiz apps", "i have a quiz tomorrow", "test my internet speed"])
def test_not_a_quiz(text):
    assert quiz.wants(text) is None


@pytest.mark.parametrize("text,want", [("make it harder", (3, "Planets", "hard")), ("5 more", (5, "Planets", "")), ("next quiz on space rockets", (3, "space rockets", "")), ("another one", (3, "Planets", "")), ("give me 10 more questions", (10, "Planets", "")), ("easier ones please", (3, "Planets", "easy")),
                                       ("thanks", None), ("more about jupiter", None), ("make it a word file", None), ("why is 2 wrong", None), ("next week i have an exam", None)])
def test_what_follows_a_quiz(text, want):
    z = quiz.more(text, {"title": "Planets", "items": [{}] * 3})
    assert (z and (z["n"], z["about"], z["level"])) == want


@pytest.mark.parametrize("text,about,level", [("naku solar system meeda quiz pettu", "solar system", ""), ("mujhse india ke baare mein 5 sawal pucho", "india", ""), ("cricket par quiz lo", "cricket", ""), ("Quiz me on Solar system with harder questions", "Solar system", "hard")])
def test_other_ways_to_ask(text, about, level):
    z = quiz.wants(text)
    assert (z["about"], z["level"]) == (about, level)


Q = lambda q, opts, right, why="Because.": {"q": q, "options": opts, "right": right, "why": why}
GOOD = [Q("Which planet is the largest?", ["Mars", "Jupiter", "Earth", "Venus"], 1), Q("How many planets are there?", ["9", "8", "7", "10"], 1), Q("What is the Sun?", ["A star", "A planet", "A moon", "A comet"], 0), Q("Which is the red planet?", ["Mars", "Saturn", "Earth", "Venus"], 0)]


def test_only_sound_questions():
    bad = [Q("Which planet is the largest?", ["a", "b", "c", "d"], 0), Q("Two the same here?", ["Mars", "mars", "Earth", "Venus"], 0), Q("Which of them all?", ["Mars", "Venus", "Earth", "All of the above"], 3), Q("Key points nowhere?", ["1", "2", "3", "4"], 7), {"q": "broken"}, Q("Too few of them?", ["a", "b"], 0), Q("Who directed that film?", ["P. Pullaiah", "Pullaiah", "Bapu", "K. Viswanath"], 0)]
    assert [x["q"] for x in quiz.sound({"items": GOOD + bad})] == [x["q"] for x in GOOD]
    assert quiz.sound({"items": [Q("With letters before?", ["A) Mars", "B) Venus", "C) Earth", "D) Pluto"], 2)]})[0]["options"] == ["Mars", "Venus", "Earth", "Pluto"]
    assert not quiz.sound({"items": [Q("Which ancient university was in Nalanda?", ["Takshashila", "Nalanda University", "Valabhi", "Vikramashila"], 1)]})  # it says its own answer
    assert quiz.sound({"items": [Q("Who led the drafting?", ["S. Patel", "M. Gandhi", "J. Nehru", "B. R. Ambedkar"], 3)]})[0]["options"][3] == "B. R. Ambedkar"


def test_the_right_one_moves_with_its_text():
    for s in range(20):
        for a, b in zip(GOOD, quiz.mixed(GOOD, s)):
            assert b["options"][b["right"]] == a["options"][a["right"]] and sorted(a["options"]) == sorted(b["options"])
    assert quiz.mixed(GOOD, 1)[1]["options"] == ["7", "8", "9", "10"]


def model(core, answers, items=GOOD):
    asked = []

    async def structured(job, msgs, shape, **kw):
        asked.append(msgs)
        return ({"title": "Solar system", "items": items} if "items" in shape["properties"] else {"answers": answers}), Reply(text="", model="m", provider="p")

    async def call(job, msgs, **kw):
        asked.append(msgs)
        await kw["on_text"]("Because it is so.")
        return Reply(text="Because it is so.", model="m", provider="p")
    core.router.structured, core.router.call = structured, call
    return asked


async def say(core, text, chat=None):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


async def test_a_question_with_a_doubtful_key_is_left_out(core):
    asked = model(core, [1, 3, 0, 0])
    chat, m = await say(core, "quiz me on the solar system")
    assert [x["q"] for x in m["meta"]["quiz"]["items"]] == ["Which planet is the largest?", "What is the Sun?", "Which is the red planet?"] and m["meta"]["quiz"]["title"] == "Solar system"
    assert "right" not in str(asked[1][-1]["content"]).lower() and "Because" not in str(asked[1])  # the second look does not see the key
    async with httpx.AsyncClient(transport=httpx.ASGITransport(create_app(core)), base_url="http://127.0.0.1:8787", headers={"Authorization": "Bearer " + token(core.home)}) as h:
        assert (await h.post(f"/api/quiz/{m['id']}", json={"given": [0, None, None]})).status_code == 200
        for bad in ([0], [9, 0, 0], "x", [True, 0, 0], None):
            assert (await h.post(f"/api/quiz/{m['id']}", json={"given": bad})).status_code == 400
        assert (await h.post("/api/quiz/99999", json={"given": [0]})).status_code == 400
    assert core.messages(chat)[-1]["meta"]["quiz"]["given"] == [0, None, None]
    await say(core, "why is the first one wrong", chat)
    assert "The user chose:" in str(asked[-1]) and "Not answered yet" in str(asked[-1])


async def test_a_quiz_goes_on_and_into_a_file(core):
    asked = model(core, [1, 1, 0, 0])
    chat, m = await say(core, "quiz me on the solar system")
    assert m["content"].startswith("# Quiz: Solar system") and "## Answers" in m["content"]
    _, m = await say(core, "make it harder", chat)
    assert m["meta"]["quiz"] and "Make them hard" in str(asked[-2]) and "Not these again" in str(asked[-2]) and "- What is the Sun?" in str(asked[-2]).replace("\\n", " ")
    n = len(asked)
    _, m = await say(core, "make a word file of these questions", chat)
    assert m["meta"]["file"]["kind"] == "docx" and len(asked) == n  # as it is: no model writes the answers anew


async def test_about_the_answer_above(core):
    asked = model(core, [1, 1, 0, 0])
    chat, _ = await say(core, "tell me about planets")
    core.db.run("UPDATE messages SET content=? WHERE role='assistant'", "Jupiter is the largest planet. " * 20)
    _, m = await say(core, "quiz me on this", chat)
    assert len(m["meta"]["quiz"]["items"]) == 4 and "Jupiter is the largest planet." in str(asked[-2])


async def test_about_nothing(core):
    asked = model(core, [])
    _, m = await say(core, "quiz me")
    assert not asked and "about" in m["content"] and m["meta"]["tries"]


async def test_no_good_questions(core):
    model(core, [3, 3, 3, 3])
    _, m = await say(core, "quiz me on the solar system")
    assert "quiz" not in m["meta"] and m["meta"]["error"] == "format"
