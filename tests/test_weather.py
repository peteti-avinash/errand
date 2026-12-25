"""Weather questions: which place and day are meant, and which of many places with the same name."""
import asyncio

import httpx
import pytest

from errand import weather
from errand.core import Core

LAST = {"place": "Hyderabad, Telangana, India", "when": "tomorrow"}
P = lambda name, admin, country, code, pop, tz="Asia/Kolkata": {"name": name, "admin1": admin, "country": country, "country_code": code, "population": pop, "timezone": tz, "latitude": 1, "longitude": 2}
WORLD = {"Panjim": [P("Panjim", "Goa", "India", "IN", 65586)], "Hyderabad": [P("Hyderabad", "Telangana", "India", "IN", 6993262), P("Hyderābād", "Sindh", "Pakistan", "PK", 1921275, "Asia/Karachi")],
         "Paris": [P("Paris", "Texas", "United States", "US", 24782, "America/Chicago"), P("Paris", "Île-de-France", "France", "FR", 2138551, "Europe/Paris")], "Pune": [P("Pune", "Maharashtra", "India", "IN", 2935744)]}


def server(r: httpx.Request) -> httpx.Response:
    if "geocoding" in r.url.host:
        return httpx.Response(200, json={"results": WORLD.get(r.url.params["name"].title(), [])})
    days = [f"2026-12-{d}" for d in range(22, 32)]  # from a Tuesday
    return httpx.Response(200, json={"current": {"temperature_2m": 24.4, "apparent_temperature": 25, "weather_code": 1, "relative_humidity_2m": 40, "wind_speed_10m": 9},
                                     "daily": {"time": days, "weather_code": list(range(1, 4)) + [61] * 7, "temperature_2m_max": list(range(28, 38)), "temperature_2m_min": list(range(16, 26)), "precipitation_probability_max": [5] * 10}})


@pytest.mark.parametrize("text,place,when", [
    ("whats the weather in hyderabad tomorrow", "hyderabad", "tomorrow"), ("weather goa", "goa", ""), ("hyderabad weather", "hyderabad", ""), ("will it rain in Pune this weekend?", "Pune", "this weekend"), ("how hot is it in dubai", "dubai", ""),
    ("do i need an umbrella tomorrow in london", "london", "tomorrow"), ("tell me the weather in paris, france", "paris, france", ""), ("weather forecast for next 5 days in delhi", "delhi", "next 5 days"), ("whats the weather today", "", "today"),
    ("weather in the city i live in", "", ""), ("what's the weather like in mumbai pls", "mumbai", ""), ("is it going to rain today in chennai", "chennai", "today")])
def test_place_and_day(text, place, when):
    assert weather.read(text) == {"place": place, "when": when}


@pytest.mark.parametrize("text", ["why is the weather bad", "write a poem about rain", "what is the boiling temperature of water", "weather app for android", "open weather.com", "best time to visit goa weather wise", "tell me a joke",
                                  "check the weather in goa and book a hotel", "what was the weather yesterday", "how to play chess", "hot chocolate recipe"])
def test_not_the_weather(text):
    got = weather.read(text)
    assert not got or got.get("odd")


@pytest.mark.parametrize("text,place,when", [("and in goa?", "goa", "tomorrow"), ("what about friday", LAST["place"], "friday"), ("and tomorrow?", LAST["place"], "tomorrow"), ("in pune", "pune", "tomorrow"), ("what about delhi on sunday", "delhi", "sunday"),
                                             ("and the day after tomorrow", LAST["place"], "day after tomorrow")])
def test_the_next_question(text, place, when):
    assert weather.read(text, LAST) == {"place": place, "when": when}


@pytest.mark.parametrize("text", ["thanks", "ok", "mumbai", "tell me a joke", "who made it", "and explain why", "how is that possible"])
def test_not_the_next_question(text):
    assert not weather.read(text, LAST)


async def _chat(tmp_path, *said):
    c = Core(tmp_path, transport=httpx.MockTransport(server))
    chat = None
    for t in said:
        chat = c.send(chat, t)
        await asyncio.gather(*c.turns.values())
    out = [m["content"] for m in c.messages(chat) if m["role"] == "assistant"]
    await c.close()
    return out


async def test_a_weather_chat(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    monkeypatch.setattr(weather, "_near", lambda p: p["country_code"] == "IN")
    a = await _chat(tmp_path, "whats the weather in hyderabad tomorrow", "and in goa?", "what about sunday", "weather in paris", "weather in paris, texas")
    assert "Hyderabad, Telangana" in a[0] and "Tomorrow, Wednesday 23 December: partly cloudy, 17 to 29 °C, 5% chance of rain." in a[0]
    assert "Panjim, Goa" in a[1] and "Tomorrow, Wednesday" in a[1] and "Now: mostly clear, 24 °C" in a[3] and "Sunday 27 December: light rain" in a[2] and "Goa" in a[2]
    assert "France" in a[3] and "Texas" in a[4] and "°F" in a[4]


async def test_weather_at_home(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    monkeypatch.setattr(weather, "_near", lambda p: p["country_code"] == "IN")
    a = await _chat(tmp_path, "whats the weather", "pune")
    assert a[0].startswith("For which place?") and "Pune, Maharashtra" in a[1]


@pytest.mark.parametrize("text,place,when", [("kal pune me barish hogi kya", "pune", "tomorrow"), ("aaj mausam kaisa hai", "", "today"), ("repu hyderabad lo varsham paduthunda", "hyderabad", "tomorrow"), ("hyderabad lo weather ela undi", "hyderabad", ""),
                                             ("new delhi me kal barish hogi", "new delhi", "tomorrow"), ("wether tomorow", "", "tomorrow"), ("wheather in goa tommorow", "goa", "tomorrow")])
def test_typos_hindi_and_telugu(text, place, when):
    from errand.agent.tools import tidied
    from errand.weather import read
    assert read(tidied(text)) == {"place": place, "when": when}
    assert read("barish song play") is None and read("kal") is None
