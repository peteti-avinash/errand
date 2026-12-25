""""My train is at 7 pm, when should I leave": counted back, and never a guess. The map services are stand-ins here."""
import asyncio

import httpx
import pytest

from errand import setoff
from errand.core import Core

PLACES = {"gachibowli": [("place", "suburb", "Gachibowli", 17.44, 78.35)], "secunderabad railway station": [("landuse", "industrial", "Station Depot", 10, 70), ("railway", "station", "Secunderabad Junction", 17.43, 78.50)],
          "hyderabad international airport": [("aeroway", "aerodrome", "Rajiv Gandhi International Airport", 17.24, 78.43)], "kacheguda railway station": [("historic", "monument", "Kacheguda Railway Station", 17.39, 78.50)]}


def service(r):
    if "nominatim" in r.url.host:
        return httpx.Response(200, json=[{"category": c, "type": t, "name": n, "lat": str(a), "lon": str(b)} for c, t, n, a, b in PLACES.get(r.url.params["q"].lower(), [])])
    return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": 22000, "duration": 1700}]})


@pytest.mark.parametrize("text,want", [("my train is at 7 pm from secunderabad when should i leave from gachibowli", ("train", 1140, "secunderabad", "gachibowli")), ("train at 21:15 from kacheguda, when should i start", ("train", 1275, "kacheguda", "")),
    ("i have a flight at 6 am from hyderabad airport, what time should i leave from kukatpally", ("flight", 360, "hyderabad", "kukatpally")), ("bus is at 10:30 pm from mgbs, i am in ameerpet, when should i leave", ("bus", 1350, "mgbs", "ameerpet")),
    ("when should i leave my job", None), ("my train is at 7 pm when should i leave", None), ("which train leaves at 7 pm from secunderabad", None)])
def test_what_is_asked(text, want):
    q = setoff.read(text)
    assert (q and (q["by"], q["at"], q["b"], q["a"])) == want


async def test_counted_back():
    ask = lambda t: setoff.answer(setoff.read(t), httpx.MockTransport(service))
    said, url = await ask("my train is at 7 pm from secunderabad when should i leave from gachibowli")
    assert "Leave Gachibowli by **5:25 pm**" in said and "Secunderabad Junction 30 minutes early: 6:30 pm" in said and "about 65 minutes" in said and "17.4300,78.5000" in url
    assert "the day before" in (await ask("flight at 1 am from hyderabad when should i leave from gachibowli"))[0]
    said, url = await ask("my train is at 7 pm from nowhere when should i leave from gachibowli")
    assert "won't guess" in said and not url
    assert "Kacheguda Railway Station" in (await ask("train at 9 pm from kacheguda, when should i leave from gachibowli"))[0]
    for text in ("train", "bus", "flight"):  # whoever leaves then is there in time, with the traffic counted in
        q = {"by": text, "at": 1140}
        road, early, leave = setoff.need(q, 22, 28)
        assert leave + road + early <= 1140 and road >= 28


async def test_the_start_is_asked_for(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    core = Core(tmp_path, transport=httpx.MockTransport(service))
    chat = core.send(None, "train at 21:15 from kacheguda, when should i start")
    await asyncio.wait_for(core.turns[chat], 20)
    assert core.messages(chat)[-1]["content"].startswith("Where do you start from?")
    core.send(chat, "from gachibowli")
    await asyncio.wait_for(core.turns[chat], 20)
    m = core.messages(chat)[-1]
    assert "Leave Gachibowli by" in m["content"] and m["meta"]["source"]["name"] == "OpenStreetMap"
    await core.close()
