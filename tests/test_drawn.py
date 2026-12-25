"""Real charts in PowerPoint files."""
import asyncio
import io
import zipfile
from xml.dom import minidom

import pytest

from errand import charts, drawn, make

CENSUS = [["Year", "Population (million)"], ["1991", "846"], ["2001", "1,029"], ["2011", "1,211"]]
COST = [["Item", "Amount"], ["Rent", "₹8,000"], ["Food", "₹6,000"], ["Total", "₹14,000"]]
md = lambda rows: "\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0]), *("| " + " | ".join(r) + " |" for r in rows[1:])])


def test_what_can_be_drawn():
    c, m = drawn.chart_of(CENSUS), drawn.chart_of(COST)
    assert c["line"] and c["series"] == [("Population (million)", [846, 1029, 1211])] and c["format"] == "#,##0"
    assert not m["line"] and m["names"] == ["Rent", "Food"] and m["format"] == '"₹"#,##0' and m["left"] == "Total: ₹14,000"
    big = drawn.chart_of([["Year", "People"], ["1951", "361 million"], ["2011", "1.21 billion"]])
    assert big["series"][0][1] == [361e6, 1.21e9]  # not 361 next to 1.21
    uneven = drawn.chart_of([["Year", "People"], ["1951", "361"], ["1991", "846"], ["2011", "1210"]])
    assert uneven["times"] and not uneven["line"] and '<c:barDir val="col"/>' in drawn.chart(uneven, "0B6B5E", "1F2A28")  # a line would be too steep at the end
    assert drawn.chart_of([["Nutrient", "Amount"], ["Calories", "400"], ["Protein", "20"], ["Fat", "15"]]) is None and drawn.chart_of([["Nutrient", "Grams"], ["Protein", "20"], ["Fat", "15"]])
    same = drawn.chart_of([["State", "People"], ["Goa", "1.5 million"], ["Kerala", "35 million"]])
    assert same["series"][0][1] == [1.5, 35] and same["format"] == '#,##0.0#" million"'
    assert drawn.chart_of([["Year", "Men", "Women"], ["1991", "64.1%", "39.3%"], ["2001", "75.3%", "53.7%"]])["format"].endswith('"%"')


@pytest.mark.parametrize("rows", [[["City", "Known for"], ["Pune", "IT"], ["Goa", "Beaches"]], [["Event", "Year"], ["Independence", "1947"], ["Republic", "1950"]], [["City", "Known for", "People"], ["Pune", "IT", "7 million"], ["Goa", "Beaches", "1 million"]],
                                  [["Item", "Price"], ["Pen", "₹10"]], [["Item", "Price", "Weight"], ["Pen", "₹10", "5 g"], ["Book", "₹90", "50 g"]], [["No.", "Runs"], ["1", "50"], ["2", "60"]], [["Name", "Runs"], ["A", "0"], ["B", "0"]], [["Item", "Price", "Stock"], ["Pen", "10", "5000"], ["Book", "90", "9000"]], [["Time", "Rate"], ["Mon", "8–10"], ["Tue", "9"]]])
def test_what_stays_a_table(rows):
    assert drawn.chart_of(rows) is None


def test_the_file():
    text = f"# India\nIn figures.\n\n## Census\n\n{md(CENSUS)}\n\nIt more than tripled.\n\n## Costs\n- Rent & food < all.\n\n{md(COST)}\n\n## Cities\n\n| City | Known for |\n|---|---|\n| Pune | IT |"
    z = zipfile.ZipFile(io.BytesIO(make.pptx(text)))
    for n in z.namelist():
        if n.endswith((".xml", ".rels")):
            minidom.parseString(z.read(n))
    drawings = sorted(n for n in z.namelist() if n.startswith("ppt/charts/chart"))
    s = [make.plain(x["title"]) for x in make.slides(text)]
    assert s == ["India", "Census", "Costs", "Costs: in figures", "Cities"] and drawings == ["ppt/charts/chart2.xml", "ppt/charts/chart4.xml"]
    line, bars = (z.read(n).decode() for n in drawings)
    assert "<c:lineChart>" in line and "<c:v>1029</c:v>" in line and "<c:barChart>" in bars and '<c:min val="0"/>' in bars and "14,000" not in bars
    slide = z.read("ppt/slides/slide2.xml").decode()
    assert "It more than tripled." in slide and "Population (million)" in slide and 'descr="Chart. Population (million): 1991 846' in slide and "Total: ₹14,000" in z.read("ppt/slides/slide4.xml").decode()
    assert "chart2.xml" in z.read("ppt/slides/_rels/slide2.xml.rels").decode() and "chart" not in z.read("ppt/slides/_rels/slide5.xml.rels").decode() and "/ppt/charts/chart2.xml" in z.read("[Content_Types].xml").decode()
    book = zipfile.ZipFile(io.BytesIO(z.read("ppt/embeddings/numbers2.xlsx")))  # the numbers that PowerPoint opens
    assert 'name="Data"' in book.read("xl/workbook.xml").decode() and "<v>1029</v>" in book.read("xl/worksheets/sheet1.xml").decode() and "Data!$B$2:$B$4" in line


@pytest.mark.parametrize("text,name,rows", [("my expenses: rent 8000, food 6000, travel 3000. make a chart", "expenses", 3), ("rent 8000, food 6000, make a pie chart", "", 2), ("Sales:\njan 100\nfeb 120\nmar 90\nand draw a line graph", "Sales", 3), ("ravi 45, sita 60, balu 30. show it as a bar chart", "", 3)])
def test_numbers_first_and_then_a_chart(text, name, rows):
    c = charts.wants(text)
    assert c and len(c["rows"]) == rows and c["name"] == name


def test_no_chart_is_meant():
    assert not charts.wants("rent is 8000, food 6000, what is a chart") and not charts.wants("i walked 5 km and slept 7 hours, how am i doing") and charts.wants("tell me about rain. make a chart") is None


async def test_the_chart_in_the_chat(core, monkeypatch):
    async def no_model(*a, **k):
        raise AssertionError("no model is needed")
    monkeypatch.setattr(core.router, "call", no_model)
    chat = core.send(None, "my expenses: rent 8000, food 6000, travel 3000. make a chart")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert "| Rent | 8000 |" in m["content"] and "chart" in m["meta"]
