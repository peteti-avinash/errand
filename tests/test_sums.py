"""Units, loans and BMI are worked out by code. The expected figures come from exact arithmetic, not from an earlier run."""
import pytest

from errand import days, sums


def say(text, last=None):
    q = sums.read(text, last)
    return sums.answer(q) if q else ""


@pytest.mark.parametrize("text,has", [
    ("5 feet 7 inches in cm", "**170.18 cm**"), ("5'7\" to cm", "**170.18 cm**"), ("5'7 in cm", "**170.18 cm**"), ("5.7 feet in cm", "If you mean 5 feet 7 inches, it is **170.18 cm**"), ("170 cm in feet", "**5 feet 6.9 inches**"),
    ("how many cm in 5 feet", "**152.4 cm**"), ("convert 98.6 f to c", "**37°C**"), ("-40 c to f", "**-40°F**"), ("5 pounds in kg", "**2.27 kg**"), ("1 acre in sq ft", "**43,560 sq ft**"), ("1 million in lakhs", "**10 lakh**"), ("5 crore in million", "**50 million**"),
    ("200 minutes in hours", "**3 hours and 20 minutes**"), ("2 hours 30 minutes in minutes", "**150 minutes**"), ("60 mph in km/h", "**96.56 km/h**"), ("5 feet me kitne cm", "**152.4 cm**"), ("0.5 mm in inches", "**0.01969 inches**"),
    ("emi for 5 lakh loan at 9% for 3 years", "**₹15,900**"), ("emi for 5 lakh loan at 9% for 3 years", "in all: ₹72,395"), ("loan of 20000 dollars at 6% for 5 years", "**$387**"), ("car loan 8l at 9.5% 60 months emi", "**₹16,801**"), ("1 lakh loan at 1% per month for 12 months", "**₹8,885**"),
    ("loan of 12000 at 0% for 1 year", "**₹1,000**"), ("bmi for 70 kg 5 feet 7", "**24.2**"), ("my weight is 80 kg and height is 175 cm what is my bmi", "**26.1**"), ("bmi 150 lbs 5'9\"", "**22.2**")])
def test_worked_out(text, has):
    assert has in say(text), say(text)


@pytest.mark.parametrize("text", ["5 pounds in rupees", "100 usd to inr", "2 bhk in pune", "5 km in 30 minutes", "3 days in goa", "1 kg to 2 kg", "1 cup in ml", "best home loan rates", "emi for 5 lakh loan", "what is bmi", "5 kg in cm", "i pay 5000 per month at 2% for 3 years loan",
                                  "my loan is 5 lakh at 9% for 3 years can i afford it with 60k salary", "how much loan for 20000 emi at 9% for 5 years", "simple interest on 10000 at 5% for 2 years", "i am 25 years old 70 kg 170 cm bmi", "bmi 7 kg 170 cm", "", "in meters", "half c in f"])
def test_everything_else_is_left_alone(text):
    assert not say(text), say(text)


def test_going_on():
    q = sums.read("5 feet 7 inches in cm")
    assert "**1.7 m**" in say("in meters", q) and "**182.88 cm**" in say("and 6 feet", q) and not say("in kg", q) and not say("in goa", q)
    q = sums.read("emi for 5 lakh loan at 9% for 3 years")
    assert "**₹10,379**" in say("what if 5 years", q) and "₹1,22,751" in say("what if 5 years", q) and "**₹16,134**" in say("and at 10%", q) and "**₹31,800**" in say("for 10 lakh", q) and not say("what about 5", q) and not say("which bank is best", q)
    assert "**22.4**" in say("and for 65 kg", sums.read("bmi for 70 kg 5 feet 7"))


def test_figures_from_the_head():
    assert sums.by_head("That is 2,112.79.", "1790.5 plus 18 percent") and not sums.by_head("That is 20.", "25% of 80") and not sums.by_head("It has 1,790.50 in it.", "1790.5 plus 18 percent") and not sums.by_head("Built in 1889.", "how tall is the eiffel tower")


def test_days_left_after_what_was_said():
    import datetime as dt
    t, now = dt.date(2026, 12, 23), dt.datetime(2026, 12, 23, 17, 50, tzinfo=dt.UTC)
    ask = lambda text, said="": (q := days.read(text, None, t, said=said)) and days.answer(q, now)
    for text, said, has in (("kitne din bache hain", "meri behen ka janamdin 5 march ko hai", "**72 din** baaki hain"), ("how many days left", "my sister's birthday is on 5 march", "**72 days**"), ("christmas ko kitne din bache hain", "", "**2 din**"),
                            ("inka enni rojulu unnayi", "naa exam march 5", "**72 rojulu** unnayi"), ("5 march tak kitne din hai", "", "**72 din**"), ("how many weeks are left", "born on 5 march 1990", "**10 weeks and 2 days**")):
        assert has in (ask(text, said) or ""), (text, ask(text, said))
    for text, said in (("kitne din bache hain", "hello"), ("how many days left", "from 5 march to 9 april i am away"), ("train me kitne din lagte hain", "5 march"), ("how many days left", ""), ("how many days left", "i was born on 5/3/20200")):
        assert not ask(text, said), text


@pytest.mark.parametrize("text,want", [("what is 12 x 12", "12 × 12 = **144**"), ("(1200 + 350) / 2", "= **775**"), ("345*12+7?", "= **4,147**"), ("what's 15000 divided by 12", "**1,250**"), ("calculate 2 to the power 10", "2 ^ 10 = **1,024**"),
                                       ("1,50,000 / 12", "**12,500**"), ("12.5 times 4 =", "**50**"), ("100 minus 45 plus 5", "**60**"), ("1000/8", "**125**")])
def test_a_plain_sum(text, want):
    assert want in sums.answer(sums.read(text))


@pytest.mark.parametrize("text", ["what is 24/7", "26/11", "24/12/2026", "what is 4x4", "98480-22338", "+91 98480 22338", "040-2345 6789", "2026-12-24", "5-6", "3.5.2", "10 / 0", "12", "what is 5 x the price", "what is 7 plus 3 apples"])
def test_no_plain_sum(text):
    assert sums.read(text) is None


def test_a_sum_goes_on():
    q = sums.read("12 x 12")
    q = sums.read("and divided by 2", q)
    assert "**72**" in sums.answer(q)
    assert "**75**" in sums.answer(sums.read("plus 3", q)) and "**216**" in sums.answer(sums.read("multiply it by 3", q)) and sums.read("and in hindi?", q) is None and sums.read("plus 3") is None
