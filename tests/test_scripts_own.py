"""Translations in the letters of their own language, with sounds that the program works out, and slides: how many, and how they look."""
import asyncio

import pytest

from errand import drawn, make
from errand.agent import scripts
from errand.core import Core
from errand.models.base import Reply


@pytest.fixture
async def core(tmp_path):
    c = Core(tmp_path)
    c.db.set("jobs", {j: {"provider": "p", "model": "m"} for j in ("chat", "browse", "vision", "background")})
    yield c
    await c.close()


def answers(core, *texts):
    asked, left = [], list(texts)

    async def call(job, msgs, **k):
        asked.append(msgs)
        text = left.pop(0)
        if k.get("on_text"):
            await k["on_text"](text)
        return Reply(text=text, model="m", provider="p")
    core.router.call = call
    return asked


async def say(core, text, chat=None):
    chat = core.send(chat, text)
    await asyncio.wait_for(core.turns[chat], 20)
    return chat, core.messages(chat)[-1]


@pytest.mark.parametrize("text,yes", [("translate good morning to telugu, hindi and tamil", True), ("how do you say thank you in japanese", True), ("what is milk in telugu", True), ("say happy new year in telugu", True), ("write happy birthday in kannada", True),
                                      ("what is the best movie in telugu", False), ("translate this to english", False), ("translate 'x' to hindi in english letters", False), ("write a poem in telugu", False), ("write a letter to my boss in hindi", False), ("tell me about hindi", False)])
def test_what_is_a_translation(text, yes):
    assert scripts.translates(text) is yes


def test_a_whole_text_gets_no_sounds():
    assert "brackets" not in scripts.own_letters("translate it to telugu") and "brackets" in scripts.own_letters("translate this to telugu: good night") and "brackets" in scripts.own_letters("what is milk in telugu")


@pytest.mark.parametrize("text,said", [("శుభోదయం", "shubhodayam"), ("పాలు", "paalu"), ("మీరు ఎలా ఉన్నారు?", "meeru elaa unnaaru?"), ("పండుగ", "panduga"), ("సంవత్సర", "samvatsara"), ("ಧನ್ಯವಾದಗಳು", "dhanyavaadagalu"), ("హైదరాబాద్", "haidaraabaad"), ("ok", "ok")])
def test_sounds(text, said):
    assert scripts.sounds(text) == said


def test_only_the_sounds_are_replaced():
    assert scripts.heard('శుభాకాంక్షలు!\n\n(sūtanna sōny — "good wishes")\nHindi: सुप्रभात (Suprabhat)\n**పాలు** (pal)\nMilk (white)') == 'శుభాకాంక్షలు!\n\n(shubhaakaankshalu — "good wishes")\nHindi: सुप्रभात (Suprabhat)\n**పాలు** (paalu)\nMilk (white)'


async def test_the_right_letters_are_asked_for_once_more(core):
    asked = answers(core, "pālu (pālu)", "పాలు (pal)")
    _, m = await say(core, "what is milk in telugu")
    assert m["content"] == "పాలు (paalu)" and len(asked) == 2 and "letters of its own language" in asked[0][-1]["content"] and "Telugu script" in asked[1][-1]["content"]


@pytest.mark.parametrize("text,change,n", [("make a ppt about saving water, 4 slides", False, 4), ("10-slide presentation on ai", False, 10), ("ppt with five slides about dogs", False, 5), ("a one page ppt about me", False, 1), ("add 2 slides about cats", True, 0), ("make it 5 slides", True, 5),
                                           ("reduce it to 4 slides", True, 4), ("a ppt of the first 3 slides", False, 0), ("ppt on 3 idiots movie", False, 0), ("add a slide about rain", True, 0), ("a ppt with 90 slides", False, 0)])
def test_how_many_slides(text, change, n):
    assert make.how_many(text, change) == n


def deck(n):
    return "# Water\n\nAll about it.\n\n" + "\n".join(f"## Part {i}\n- One.\n- Two.\n" for i in range(n - 1))


async def test_the_number_of_slides_is_kept(core):
    asked = answers(core, deck(6), deck(4))
    _, m = await say(core, "make a ppt about saving water, 4 slides")
    assert make.headings(m["content"]) == 4 and len(asked) == 2 and "exactly 3 more follow" in asked[0][-1]["content"] and "these are 6 slides" in asked[1][-1]["content"]


async def test_a_worse_second_try_is_not_taken(core):
    answers(core, deck(5), deck(9))
    _, m = await say(core, "make a ppt about saving water, 4 slides")
    assert make.headings(m["content"]) == 5


def test_one_slide_and_no_number():
    assert "one single slide" in make.how("pptx", 1) and make.how("pptx") == make.HOW["pptx"] and make.how("docx", 4) == make.HOW["docx"]
    assert make.headings("# Moon\n- It is round.\n- It is far.") == 1


def test_the_look_at_the_slides_has_what_the_file_has():
    text = "# Water\n\nx\n\n## Use\n| Activity | Cost (₹) |\n|---|---|\n| Shower | ₹50 |\n| Dishes | ₹1,060.5 |\n| Rest | ₹200 |\n\nDishes need **most**.\n\n## Points\n- **One** thing\n  - Small\n\n## Who\n| Who | Task |\n|---|---|\n| Asha | Taps |"
    got = make.preview(text)
    assert [s["title"] for s in got] == [s["title"] for s in make.slides(text)] == ["Water", "Use", "Points", "Who"] and got[0]["first"]
    c = got[1]["chart"]
    assert c["shape"] == "columns" and c["series"][0]["shown"] == ["₹50.0", "₹1,060.5", "₹200.0"] and got[1]["note"][1] == ["most", "b"] and got[1]["rows"] is None
    assert got[2]["lines"][1] == {"d": 1, "m": "•", "t": [["Small", ""]]} and got[3]["rows"][1][0] == [["Asha", ""]]


def test_numbers_look_as_in_the_chart():
    assert drawn.written('"₹"#,##0', -1200) == "-₹1,200" and drawn.written('#,##0.0#"%"', 12.25) == "12.25%" and drawn.written('#,##0" million"', 1029) == "1,029 million"
