"""Plans for an exam: how it is read, which pages count, and the dates and sums that the program works out itself."""
import datetime as dt

import pytest

from errand import exam, totals
from errand.days import right_soon

TODAY = dt.date(2026, 12, 25)


@pytest.mark.parametrize("text,name,days", [("give me a 2 day study plan for the sap joule certification", "sap joule", 2), ("study plan for aws cloud practitioner certification, i have 3 weeks", "aws cloud practitioner", 21)])
def test_what_is_an_exam_plan(text, name, days):
    x = exam.read(text, today=TODAY)
    assert x and name in x["name"].casefold() and x["days"] == days


@pytest.mark.parametrize("text", ["birth certificate", "write a letter about my exam", "best laptop under 60000", "remind me of my exam tomorrow at 7"])
def test_what_is_none(text):
    assert exam.read(text, today=TODAY) is None


def test_the_next_question_is_about_the_same_exam():
    had = {"name": "SAP Joule", "days": 0, "hours": 0}
    x = exam.read("give me a 2 day study plan on how can we acheive more than 60 %", had=had, today=TODAY)
    assert x["name"] == "SAP Joule" and x["days"] == 2 and exam.read("latest news", had=had, today=TODAY) is None


def test_no_stolen_questions():
    assert exam.DUMPS.search("https://www.examtopics.com/exams/sap") and not exam.DUMPS.search("https://learning.sap.com/certifications")


def test_soon_is_worked_out_from_the_date():
    """Word for word from a real answer."""
    text = ("- Claim your free voucher (by Dec 31, 2026) on the certification page.\n- Schedule and take the C_JSD exam (must finish by Jan 31, 2027).\n\n"
            "*Important: Because today is Friday, 25 December 2026, claim the free voucher immediately — it expires tomorrow.*")
    out = right_soon(text, TODAY)
    assert "expires in 6 days" in out and "tomorrow" not in out and out.replace("in 6 days", "tomorrow") == text
    fine = "The sale ends tomorrow, 26 December 2026."
    assert right_soon(fine, TODAY) == fine


def test_the_hours_of_a_day_add_up():
    out = totals.hours("**Day 1 (3 hours)**\n- Read the guide (10 minutes)\n- Practise (30 minutes)\n")
    assert out.startswith("**Day 1 (40 minutes)**"), out
    same = "**Day 1 (3 hours)**\n- Read the guide\n- Practise (90 minutes)\n"
    assert totals.hours(same) == same  # one part has no time, so the sum is not known


async def test_the_right_exam_is_found_over_the_institutes_own_list(core, web):
    """A search for NISM Series VIII gave the page of Series XV, and Errand clicked around for four minutes."""
    from errand.agent.loop import Run
    web[0].extra_results = [("http://bazaar.test/inst/analyst", "Research Analyst | Bazaar", "bazaar series viii exam")]
    try:
        await core.browser.start()
        run = Run(core, None, "study plan for bazaar series viii exam", "x", clean=False, words="study plan for bazaar series viii exam")
        pages = await run.exam_texts({"name": "bazaar series viii", "days": 14, "hours": 0, "plan": True})
    finally:
        web[0].extra_results = []
    assert [p["url"].rsplit("/", 1)[1] for p in pages] == ["derivatives", "exams"] and "Pass mark 60%" in pages[0]["text"]


def test_links_that_name_the_exam():
    links = [("Login", "http://n.test/login"), ("NISM-Series-VIII: Equity Derivatives", "http://n.test/eq"), ("NISM-Series-XV: Research Analyst", "http://n.test/ra"), ("Certifications", "http://n.test/c"), ("Certification Examinations", "http://n.test/ce")]
    assert exam.leads(links, "nism series viii", set()) == ["http://n.test/eq"] and exam.lists(links, set()) == ["http://n.test/ce", "http://n.test/c"]


def test_facts_about_the_exam_are_no_questions_to_learn():
    page = [{"title": "Equity Derivatives", "url": "http://n.test/eq", "site": "n.test", "text": "100 questions in 120 minutes. There shall be negative marking of 25% of the marks assigned to a question. Options and futures."}]
    r = {"how": "Multiple choice, 100 questions in 120 minutes.", "deadlines": [], "topics": [], "enough": "", "blocks": [{"part": 1, "do": "Learn options", "minutes": 60, "page": 1}],
         "questions": [{"q": q, "a": "x"} for q in ("How many questions are in the exam?", "What is the negative marking for a wrong answer?", "What is the maximum score of the exam?", "What is a put option?")]}
    out = exam.written(r, {"name": "n", "days": 1, "hours": 0}, page, lambda t, share: True, TODAY)
    assert "negative marking of 25%" in out and "1. What is a put option?" in out and "How many questions" not in out and "maximum score" not in out


async def test_only_the_front_page_is_found(core, web):
    from errand.agent.loop import Run
    web[0].extra_results = [("http://bazaar.test/inst", "Bazaar Institute", "Bazaar Institute, exams and more at bazaar.in")]
    try:
        await core.browser.start()
        run = Run(core, None, "study plan for bazaar series viii exam", "x", clean=False, words="study plan for bazaar series viii exam")
        pages = await run.exam_texts({"name": "bazaar series viii", "days": 14, "hours": 0, "plan": True})
    finally:
        web[0].extra_results = []
    assert pages and pages[0]["url"].endswith("/derivatives")


def test_another_series_is_another_exam():
    say = "nism series viii equity derivatives " * 5
    assert not exam.about("nism series viii", "NISM-Series-V-D: Mutual Fund Distributors", "https://nism.ac.in/x", say) and not exam.about("nism series viii", "SEBI Circular for NISM-Series-XXV-B", "https://nism.ac.in/y", say)
    assert exam.about("nism series viii", "Equity Derivatives Exam | NISM", "https://nism.ac.in/equity-derivatives", say) and exam.about("nism series viii", "NISM Series VIII syllabus", "https://a.test/", "")
    assert exam.about("sap joule", "SAP Certified - Joule Studio Developer", "https://learning.sap.com/x", "") and exam.about("aws cloud practitioner", "AWS Certified Cloud Practitioner v2", "https://aws.amazon.com", "")


def test_the_figures_of_the_exams_own_page():
    """As NISM prints them: the figure above its name."""
    text = "1500 +\nFees (₹)\n120\nTest Duration(in minutes)\n100\nNo. of Questions\n100\nMaximum Marks\n60\nPass Marks*(%)\n3\nCertificate Validity(in years)#\nHome"
    assert exam.facts(text, "") == "100 questions, 120 minutes, pass mark 60%" and exam.facts(text, "100 questions in 120 minutes.") == "pass mark 60%"
    assert exam.facts("The exam has 65 questions and takes 90 minutes. The passing score is 70%.", "") == "65 questions, 90 minutes, pass mark 70%"
    assert exam.facts("Module 1 has 20 questions. Module 2 has 30 questions.", "") == "" and exam.facts("Read for 30 minutes.", "") == ""


def test_how_it_is_tested_is_said_also_when_the_model_does_not():
    page = [{"title": "Equity Derivatives", "url": "http://n.test/eq", "site": "n.test", "text": "120\nTest Duration(in minutes)\n100\nNo. of Questions\n60\nPass Marks*(%)\nThere shall be negative marking of 25% of the marks."}]
    r = {"how": "Something that is on no page.", "deadlines": [], "topics": [], "enough": "", "questions": [], "blocks": [{"part": 1, "do": "Learn options", "minutes": 60, "page": 1}]}
    out = exam.written(r, {"name": "n", "days": 1, "hours": 0}, page, lambda t, share: False, TODAY)
    assert out.startswith("**How you are tested:** 100 questions, 120 minutes, pass mark 60%. There shall be negative marking of 25% of the marks.")
