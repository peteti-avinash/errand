"""Two phones side by side, from the fact boxes of Wikipedia. The service is a stand-in here."""
import asyncio
import json

import httpx
import pytest

from errand import versus as V
from errand.core import Core
from errand.models.base import Reply

ROW = lambda k, v: f"<tr><th>{k}</th><td>{v}</td></tr>"
BOX = lambda *rows, more="": f"<table class='infobox'>{''.join(ROW(*r) for r in rows)}</table>{more}"
NOVA = BOX(("First released", "May 1, 2026; 7 months ago"), ("Weight", "177 g<sup>[1]</sup>"), ("System-on-chip", "Nova A19"), ("Memory", "8 GB"), ("Storage", "256 GB"), ("Battery", "3692 mAh"), ("Display", "6.3 in"), ("Front camera", "18 MP"),
           ("Rear camera", "48 MP<style>.x{}</style>"), ("Related", "Nova 7 Pro Max: bigger"), ("Operating system", "Original: N 26<br>Current: N 27"))
ORBIT = BOX(("First released", "<b>S9, S9+</b>: March 11, 2026<br><b>S9 FE</b>: June 4, 2026"), ("Weight", "S9: 167 g<br>S9+: 190 g<br>S9 Ultra: 214 g"), ("System-on-chip", "S9 &amp; S9+ (US, China): Dragon 8<br>S9 &amp; S9+ (worldwide): Exy 26<br>S9 Ultra: Dragon 8 Max"),
            ("Memory", "S9 &amp; S9+: 12 GB<br>S9 Ultra: 12 GB, 16 GB<br>LPDDR5X"), ("Storage", "All: 256 GB"), ("Water resistance", "IP68"), more="<p>The S9 has a 4,300 mAh battery.</p><table class='wikitable'><tr><th>Specification</th><th>Orbit S9 FE</th><th>Orbit S9</th><th>Orbit S9+</th><th>Orbit S9 Ultra</th></tr>"
            "<tr><td>Resolution</td><td colspan=2>2340×1080</td><td colspan=2>3120×1440</td></tr><tr><td>Front camera</td><td colspan=4>12 MP</td></tr></table>")
BIG = BOX(("System-on-chip", "Nova A19 Pro"), ("Weight", "Pro: 206 g<br>Pro Max: 233 g"), ("Battery", "Pro: 3988 mAh<br>Pro Max: 4823 mAh (SIM)<br>5088 mAh (eSIM)"), ("Memory", "12 GB"), ("Storage", "256 GB"), ("Water resistance", "IP68"), ("Display", "Pro: 6.3 in<br>Pro Max: 6.9 in"))
PAGES = {"Nova 7": NOVA, "Orbit S9": ORBIT, "Nova 7 Pro": BIG, "Nova": BOX(("Developer", "Nova Inc"))}


def service(r):
    q = r.url.params
    if q["action"] == "query":
        return httpx.Response(200, json={"query": {"search": [{"title": t} for t in PAGES]}})
    return httpx.Response(200, json={"parse": {"title": q["page"], "text": {"*": PAGES[q["page"]]}}})


@pytest.fixture(autouse=True)
def fresh():
    V._KEPT.clear()


@pytest.mark.parametrize("text,two", [("compare iphone 17 and samsung s26", ("iphone 17", "samsung s26")), ("iphone 17 vs pro", ("iphone 17", "iphone 17 pro")), ("galaxy s26 ultra vs iphone 17 pro max which is better", ("galaxy s26 ultra", "iphone 17 pro max")),
                                      ("compare iphone 17 and samsung s26 price", None), ("python vs java", None), ("iphone 17 and samsung s26", None)])
def test_what_is_compared(text, two):
    assert V.read(text) == two


async def test_each_gets_its_own_figures():
    look = lambda a, b: V.both(a, b, httpx.MockTransport(service))
    a, b = await look("nova 7", "orbit s9")
    assert a["facts"]["Weight"] == "177 g" and a["facts"]["Software"] == "N 27" and a["facts"]["Released"] == "May 1, 2026" and a["facts"]["Main cameras"] == "48 MP"
    assert (b["facts"]["Weight"], b["facts"]["Processor"], b["facts"]["Memory"], b["facts"]["Storage"]) == ("167 g", "Exy 26", "12 GB", "256 GB")
    assert b["own"] == ["Resolution: 2340×1080", "Front camera: 12 MP"]  # over two columns, and not the figure of the bigger one
    big, ultra = await look("nova 7 pro max", "orbit s9 ultra")
    assert big["title"] == "Nova 7 Pro" and big["facts"]["Weight"] == "233 g" and big["facts"]["Display"] == "6.9 in" and ultra["facts"]["Weight"] == "214 g" and ultra["facts"]["Processor"] == "Dragon 8 Max"
    assert "S9 Ultra** is lighter (214 against 233 g)" in V.answer(big, ultra)
    assert "more memory" not in V.answer(big, ultra)  # 12 GB, or 12 and 16: it depends on which one is bought


async def test_a_phone_without_a_page_is_not_mixed_up():
    look = lambda a, b: V.both(a, b, httpx.MockTransport(service))
    assert await look("nova 7", "orbit s10") is None and await look("nova 7 mini", "orbit s9") is None  # "Related: Nova 7 Pro Max" is no line about it


def test_only_what_stands_there():
    x = {"text": "The S9 has a 4,300 mAh battery", "name": "orbit s9"}
    assert V.proven({"Battery": "4,300 mAh", "Display": "6.2 in"}, x, ["Battery", "Display"]) == {"Battery": "4,300 mAh"} and V.proven({"Battery": "big | good"}, x, ["Battery"]) == {}


async def test_in_the_chat(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    core = Core(tmp_path, transport=httpx.MockTransport(service))
    asked = []

    async def structured(job, messages, schema, **kw):
        asked.append(messages[-1]["content"])
        return {"Battery": "4,300 mAh", "Display": "2340×1080", "Front camera": "12 MP", "Main cameras": "99 MP"}, Reply(text=json.dumps({}), input=5, output=5)
    core.router.structured = structured
    chat = core.send(None, "compare nova 7 and orbit s9")
    await asyncio.wait_for(core.turns[chat], 20)
    said = core.messages(chat)[-1]["content"]
    assert "| Battery | 3692 mAh | 4,300 mAh |" in said and "| Main cameras | 48 MP | not given |" in said and "**Orbit S9** is lighter (167 against 177 g)" in said and "bigger battery (4,300 against 3,692 mAh)" in said
    assert len(asked) == 1 and "3120" not in asked[0]
    await core.close()
