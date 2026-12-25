"""How far by road, from the map service. The services are stand-ins here."""
import asyncio

import httpx
import pytest

from errand import roads
from errand.core import Core


@pytest.mark.parametrize("text, a, b, want", [
    ("how far is warangal from hyderabad", "hyderabad", "warangal", "far"), ("distance between hyderabad and goa", "hyderabad", "goa", "far"), ("whats the distance from hyderabad to goa by road", "hyderabad", "goa", "far"), ("hyderabad to vizag distance", "hyderabad", "vizag", "far"),
    ("how many km from pune to mumbai", "pune", "mumbai", "far"), ("hyderabad nundi tirupati ki entha dooram", "hyderabad", "tirupati", "far"), ("delhi se agra kitni door hai", "delhi", "agra", "far"),
    ("how long does it take to drive from hyderabad to bangalore", "hyderabad", "bangalore", "long"), ("how long does it take to reach srisailam from hyderabad by car", "hyderabad", "srisailam", "long"),
])
def test_what_is_asked(text, a, b, want):
    assert roads.read(text) == {"a": a, "b": b, "want": want}


@pytest.mark.parametrize("text", ["how far is the airport from hyderabad", "how far is the moon from earth", "calculate the distance between 2 and 9", "distance formula", "how far is it on google maps", "how long is a football match", "how long does it take to boil an egg", "how far is goa from hyderabad by train",
                                  "how far is my office from here", "how long does it take to learn python", "why is it so far from pune to goa", "and to goa"])
def test_what_is_something_else(text):
    assert roads.read(text) is None


def test_what_follows():
    q = roads.read("how far is warangal from hyderabad")
    assert roads.read("and to goa?", q) == {"a": "hyderabad", "b": "goa", "want": "far"} and roads.read("what about from pune", q)["a"] == "pune" and roads.read("how long does it take", q)["want"] == "long"
    assert all(roads.read(t, q) is None for t in ("thanks", "is it safe", "and by train", "book a cab"))


PLACES = {"hyderabad": [("Hyderabad", 17.384, 78.4564, "Telangana", "India", "Asia/Kolkata", 6809970), ("Hyderabad", 25.39, 68.37, "Sindh", "Pakistan", "Asia/Karachi", 1732693)], "warangal": [("Warangal", 18.0, 79.5833, "Telangana", "India", "Asia/Kolkata", 620116)],
          "port blair": [("Port Blair", 11.6661, 92.7464, "Andaman and Nicobar", "India", "Asia/Kolkata", 112050)], "golconda": [("Golconda", 37.36, -88.48, "Illinois", "United States", "America/Chicago", 668)], "colombo": [("Colombo", 6.93, 79.85, "Western", "Sri Lanka", "Asia/Colombo", 648034)]}


def service(r: httpx.Request) -> httpx.Response:
    if "geocoding" in r.url.host:
        return httpx.Response(200, json={"results": [dict(zip(("name", "latitude", "longitude", "admin1", "country", "timezone", "population"), p)) for p in PLACES.get(r.url.params["name"].lower(), [])]})
    if "92.7464" in r.url.path:
        return httpx.Response(400, json={"code": "NoRoute"})
    return httpx.Response(200, json={"code": "Ok", "waypoints": [{"distance": 12}], "routes": [{"distance": 151880.4, "duration": 7739.9, "legs": [{"steps": [{"mode": "driving"}, {"mode": "ferry" if "79.8500" in r.url.path else "driving"}]}]}]})


async def test_the_answer(monkeypatch):
    monkeypatch.setattr(roads.weather, "_near", lambda p: p["timezone"] == "Asia/Kolkata")
    ask = lambda t: roads.answer(roads.read(t), httpx.MockTransport(service))
    said, url = await ask("how far is warangal from hyderabad")
    assert said == "**152 km** by road from Hyderabad (Telangana) to Warangal (Telangana). By car that is about 2 h 10 min without traffic or stops. In a straight line it is 138 km." and url.endswith("route=17.3840,78.4564;18.0000,79.5833")
    assert (await ask("how long does it take to drive from hyderabad to warangal"))[0].startswith("About **2 h 10 min** by car")
    assert (await ask("distance from hyderabad to port blair"))[0].startswith("I found no road from Hyderabad (Telangana) to Port Blair")
    assert "part of it is on a ferry" in (await ask("distance from hyderabad to colombo"))[0]
    assert await ask("how far is golconda from hyderabad") is None and await ask("how far is nowhere from hyderabad") is None  # a village in Illinois is not meant


async def test_in_a_chat_without_a_model(tmp_path, monkeypatch):
    monkeypatch.setattr(roads.weather, "_near", lambda p: p["timezone"] == "Asia/Kolkata")
    core = Core(tmp_path)
    core.transport = httpx.MockTransport(service)

    async def call(*a, **k):
        raise AssertionError("no model is needed")
    core.router.call = core.router.structured = call
    chat = core.send(None, "how far is warangal from hyderabad")
    await asyncio.wait_for(core.turns[chat], 20)
    core.send(chat, "how long does it take")
    await asyncio.wait_for(core.turns[chat], 20)
    said = [m for m in core.messages(chat) if m["role"] == "assistant"]
    assert "152 km" in said[0]["content"] and said[0]["meta"]["source"]["name"] == "OpenStreetMap" and said[1]["content"].startswith("About **2 h 10 min**")
    await core.close()
