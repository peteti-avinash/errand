"""Work on the table above, a spending entry that is corrected by its name, and an alarm for a time that was just named."""
import datetime as dt

import pytest

from errand import once, spent, tables
from errand.core import Core

T = "Here:\n\n| Name | Marks |\n|---|---|\n| Ravi | 45 |\n| Sita | 78 |\n| John | 62 |"
SHOP = "| Item | Qty | Price (₹) |\n|---|---|---|\n| Rice | 1 | 1,350 |\n| Oil | 2 | 180 |\n| Tea | 3 | 180 |\n| **Total** |  | **1,710** |"


@pytest.mark.parametrize("text,said,want", [("who is the topper", T, "**Sita** has the highest marks: **78**."), ("who scored the lowest marks?", T, "**Ravi** has the lowest marks: **45**."), ("which is the cheapest", SHOP, "**Oil and Tea** have the lowest Price (₹): **180**."),
                                            ("what is the average", T, "The average of marks is **61.67**."), ("which one has the highest qty", SHOP, "**Tea** has the highest qty: **3**.")])
def test_who_is_first(text, said, want):
    assert tables.answer(text, said) == want


def test_a_row_or_a_column_more():
    assert tables.answer("add average", T).endswith("| John | 62 |\n| **Average** | **61.67** |")
    assert tables.answer("add total and average", T).endswith("| **Total** | **185** |\n| **Average** | **61.67** |")
    assert tables.answer("add an average row", SHOP).endswith("| **Total** |  | **1,710** |\n| **Average** | **2** | **570** |") and tables.answer("add the total", SHOP).count("Total") == 1
    assert "| Name | Marks | Rank |" in (r := tables.answer("add ranks", T)) and "| Ravi | 45 | 3 |" in r and "| Sita | 78 | 1 |" in r


def test_sorted_by_a_column():
    order = lambda q, t: [r[0] for r in tables.last_table(tables.answer(q, t))[1:]]
    assert order("sort it by marks", T) == ["Sita", "John", "Ravi"] and order("sort by marks low to high", T) == ["Ravi", "John", "Sita"] and order("arrange the table by name", T) == ["John", "Ravi", "Sita"]
    assert order("sort by price highest first", SHOP) == ["Rice", "Oil", "Tea", "**Total**"] and order("sort by price", SHOP) == ["Oil", "Tea", "Rice", "**Total**"]


@pytest.mark.parametrize("text,said", [("who is the pm of india", T), ("which is the best", SHOP), ("which is the highest mountain", T), ("add a column for grade", T), ("who is the topper", "Sita has 78."), ("sort by colour", T), ("which has the highest", "| Phone | Price | Battery |\n|---|---|---|\n| A | 10 | 50 |\n| B | 20 | 40 |"),
                                       ("add average", "| Year | What |\n|---|---|\n| 2001 | a |\n| 2002 | b |"), ("who is first", "| Word | Meaning |\n|---|---|\n| a | b |\n| c | d |")])
def test_other_questions_are_left_to_the_model(text, said):
    assert tables.answer(text, said) == ""


async def test_an_entry_is_corrected_by_its_name(tmp_path):
    core = Core(tmp_path)
    s = spent.Spent(core.db)
    s.do(spent.read("i spent 250 on lunch and 80 on auto"))
    q = spent.read("actually lunch was 200", True)
    assert q["do"] == "fix one" and "Changed: **Lunch** ₹200, not ₹250." in (said := s.do(q)) and "₹280" in said
    assert spent.read("change auto to 100", True)["x"] == "auto" and spent.read("actually lunch was 200") is None and not s.has("my sister")
    assert "“auto was 90”" in s.do(spent.read("no, 90", True)) or "“lunch was 90”" in s.do(spent.read("no, 90", True))
    await core.close()


def test_an_alarm_for_the_time_above():
    now = dt.datetime(2026, 12, 24, 13, 30).timestamp()
    at = lambda t, said, earlier="": (r := once.at_it(t, said, earlier, now)) and (dt.datetime.fromtimestamp(r["next"]).strftime("%d %b %H:%M"), r["task"])
    told, train = "Aim to wake up by **5:00 am**. The station is 45 minutes away and your train leaves at 6:40 am.", "my train is at 6:40 am tomorrow, when should i wake up"
    assert at("set alarm for that", told, train) == ("25 Dec 05:00", "remind me that it is time to get up") and at("wake me up then", told, train)[0] == "25 Dec 05:00"
    assert at("set a reminder for it", "The match starts at 7:30 pm.", "when is the match today") == ("24 Dec 19:30", "remind me that it is time")
    assert at("set a reminder for that", told, train) is None and at("set alarm for that", "It is a nice day.") is None and at("set alarm for 6 am", told) is None and at("set alarm for that", "Your slot is 7 pm.", "free today or tomorrow?") is None


PHONES = "| Feature | iPhone 17 | Galaxy S26 |\n|---|---|---|\n| **RAM** | 8GB | 12GB |\n| **Battery** | 3,692 mAh | 4,300 mAh |\n| Weight | 177 g | 167 g |\n| Front Camera | 18MP | 12MP |\n| Display | 6.3-inch OLED | 6.3-inch FHD+ |\n| Charging | Not listed | 25W |\n| **Price (India)** | Starts at Rs 82,900 | Starts at Rs 87,999 |"


@pytest.mark.parametrize("text,want", [("which is the cheapest", "**iPhone 17**. Price (India): Starts at Rs 82,900. Galaxy S26: Starts at Rs 87,999."), ("which one is cheaper?", "**iPhone 17**."), ("which one is lighter", "**Galaxy S26**. Weight: 167 g. iPhone 17: 177 g."), ("which has the bigger battery", "**Galaxy S26**. Battery: 4,300 mAh."),
                                       ("which has the biggest display", "No difference there: Display is 6.3-inch OLED for both."), ("which has more ram", ""), ("which has the highest charging", ""), ("which is the best", "")])
def test_two_things_side_by_side(text, want):
    got = tables.answer(text, PHONES)
    assert got.startswith(want) if want else got == ""


def test_prices_in_two_currencies_are_not_compared():
    assert tables.answer("which is cheaper", PHONES.replace("Starts at Rs 87,999", "$799")) == "" and tables.answer("which is cheaper", PHONES + "\n| Price (US) | $799 | $899 |") == ""


def test_ranges_have_to_win_at_both_ends():
    t = "| | Bus | Train |\n|---|---|---|\n| Typical price | ₹250 – ₹800 | ₹115 – %s |\n| Hours | 5 | 4 |"
    assert tables.answer("which is cheaper", t % "₹700").startswith("**Train**. Typical price: ₹115 – ₹700. Bus: ₹250") and tables.answer("which is cheaper", t % "₹2,000") == ""
