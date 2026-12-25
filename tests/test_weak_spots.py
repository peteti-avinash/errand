"""Faults seen in real runs, so that they stay fixed."""
import time

import pytest

from errand.agent.loop import CIRCLE

C = lambda i: {"do": "click", "id": i}
DONE = lambda t="finished": {"do": "done", "text": t}


@pytest.mark.parametrize("ms", [300, 800, 1500])
async def test_a_slow_button_is_not_called_dead(script, play, ms):
    s = script(f"http://lab.test/slow?ms={ms}", [C("Load more")], [DONE("42")])
    await play("Press load more on lab.test")
    assert "The answer is 42" in s.prompts[1] and "nothing changed" not in s.prompts[1]


async def test_a_dead_button_is_still_noticed(script, play):
    s = script("http://lab.test/circle", [C("Archive")], [DONE()])
    await play("Press archive on lab.test")
    assert "nothing changed" in s.prompts[1]


@pytest.mark.parametrize("hasty", [DONE("There are no prices."), C("Home")])
async def test_a_page_that_fills_up_late_is_read_again(core, script, play, hasty):
    s = script("http://lab.test/late?ms=700", [hasty], [DONE("Blue kettle, ₹700")])
    quick = core.router.structured

    async def slow(*a, **k):
        import asyncio
        await asyncio.sleep(1.2)
        return await quick(*a, **k)
    core.router.structured = slow
    msg, _ = await play("Which kettle is cheapest on lab.test?")
    assert msg["content"] == "Blue kettle, ₹700" and "Blue kettle" in s.prompts[1] and len(s.prompts) == 2


ROUND = [[C(x)] for pair in zip(("Sports", "Local news", "Culture", "Travel", "Science", "Food"), ("Front page", "Home", "Start", "Main page", "Top", "Index"), strict=True) for x in pair]


async def test_going_in_circles_gets_help_and_then_ends(core, script, play):
    s = script("http://lab.test/circle", *ROUND)
    msg, _ = await play("Find the archive story on lab.test")
    at = next(i for i, p in enumerate(s.prompts) if "going in circles" in p)
    left = s.prompts[at].split("Not tried yet on this page:")[1].split("Try something")[0]
    assert at == CIRCLE + 1 and '"Archive"' in left and '"Sports"' not in left and '"Local news"' not in left
    assert msg["meta"]["status"] == "unfinished" and len(s.prompts) <= 13 and CIRCLE < 10


async def test_filling_in_a_long_form_is_not_a_circle(script, play):
    fields = ("Colour", "Size", "Material", "Pattern", "Shape", "Finish")
    s = script("http://lab.test/form", *[[{"do": "type", "id": f, "text": "plain"}] for f in fields], *[[{"do": "type", "id": "Colour", "text": "plain"}] for _ in range(2)], [{"do": "scroll", "text": "down"}], [DONE()])
    await play("Fill in the form on lab.test, everything plain")
    assert not any("going in circles" in p for p in s.prompts[:len(fields) + 1]) and any("going in circles" in p for p in s.prompts[-2:])


async def test_circles_bring_in_the_backup_only_if_allowed(core, script, play):
    core.router.cloud_backup = lambda: ("nvidia", "big-model")
    s = script("http://lab.test/circle", *ROUND)
    msg, _ = await play("Find it on lab.test")
    kinds = [r["kind"] for r in core.db.all("SELECT kind FROM steps")]
    assert "switch" in kinds and s


async def test_travel_times_are_worked_out_by_code(core, script, play):
    s = script("http://trains.test/results?from=Mumbai&to=Pune&date=2027-01-02", [DONE("The Rajdhani Express is the fastest.")], [DONE("The Shatabdi, 4 h 20 min.")])
    other = core.router.structured

    async def reader(job, messages, schema, **k):
        if "rows" in schema["properties"]:
            rows = [("Rajdhani Express", "06:10", "10:40"), ("Karnataka Express", "08:30", "14:45"), ("Shatabdi", "11:00", "15:20"), ("Island Express", "21:15", "05:50")]
            from errand.models.base import Reply
            return {"rows": [{"name": n, "leaves": a, "arrives": b, "stated": ""} for n, a, b in rows]}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    core.router.structured = reader
    msg, _ = await play("On trains.test, which train from Mumbai to Pune takes the least time?")
    assert "Shatabdi" in msg["content"] and "The shortest is Shatabdi with 4 h 20 min" in s.prompts[1]


async def test_prices_are_compared_by_code(core, script, play):
    rows = [("The Great Railway Bazaar", "£30.54"), ("A Year in Provence: Volume One", "£56.88"), ("Neither Here nor There", "£38.95"), ("The Road to Little ...", "£23.21"), ("Invented", "£1.00")]
    other = core.router.structured

    async def reader(job, messages, schema, **k):
        if "rows" in schema["properties"]:
            from errand.models.base import Reply
            return {"rows": [{"name": n, "price": p} for n, p in rows]}, Reply(model="fake", provider="local")
        return await other(job, messages, schema, **k)
    s = script("http://lab.test/books", [DONE("The cheapest is The Great Railway Bazaar at £30.54.")], [DONE("The cheapest is The Road to Little, at £23.21.")])
    other, core.router.structured = core.router.structured, reader
    msg, _ = await play("On lab.test, which is the cheapest book in the Travel category and what does it cost?")
    assert "The cheapest is The Road to Little ... at £23.21" in s.prompts[1] and "£23.21" in msg["content"]


async def test_an_old_figure_is_questioned_once(script, play):
    s = script("http://cityfacts.test/rivertown", [DONE("1,390,000 people in 2016.")], [DONE("1,390,000 people, but that is from 2016.")])
    msg, _ = await play("What is the population of Rivertown? See cityfacts.test")
    assert "The newest year in your answer is 2016" in s.prompts[1] and "from 2016" in msg["content"]


async def test_table_rows_are_one_line(script, play):
    s = script("http://phones.test/", [C("Moto Zed")], [DONE()])
    await play("Look at phones.test")
    assert "Moto Zed | ₹15,499 | 6,000 mAh | 6 GB | 6.5 in" in s.prompts[0]


async def test_www_is_tried_both_ways(script, play):
    s = script("https://onlywww.test/", [DONE()])
    await play("Look at onlywww.test")
    assert "Here it is" in s.prompts[0]
    s = script("https://www.phones.test/", [DONE()])
    await play("Look at phones.test")
    assert "Moto Zed" in s.prompts[0]


@pytest.mark.parametrize("typed,status,orders", [(700.0, "approved", 1), (5000.0, "blocked", 0)])
async def test_an_unreadable_price_is_typed_by_the_user(core, script, play, world, typed, status, orders):
    script("http://lab.test/noprice", [C("Place your order")], [DONE()])
    seen = []

    async def answer(e):
        if e["type"] == "approval":
            seen.append(e)
            with pytest.raises(ValueError):
                core.decide(e["id"], "yes")  # not without a price
            assert core.decide(e["id"], "yes", typed)
    msg, _ = await play("Order the desk lamp on lab.test", on_event=answer)
    assert seen[0]["amount"] is None and seen[0]["detail"] == ["Checkout", "One last look", "Chosen: UPI", "Desk lamp"]
    assert msg["meta"]["decisions"][0]["status"] == status and len(world.orders) == orders
    assert core.db.one("SELECT COALESCE(SUM(amount),0) s FROM spend")["s"] == (typed if orders else 0)


async def test_the_screen_hears_where_clicks_land(core, script, play):
    script("http://lab.test/circle", [C("Archive")], [DONE()])
    points = []

    async def note(e):
        points.extend([e] if e["type"] == "point" else [])
    t = time.time()
    msg, _ = await play("Press archive on lab.test", on_event=note)
    assert len(points) == 1 and 0 < points[0]["x"] < 1 and 0 < points[0]["y"] < 1
    assert msg["meta"]["sites"] == ["lab.test"] and 0 < msg["meta"]["seconds"] <= time.time() - t + 1


async def test_an_article_is_read_whole_at_the_first_scroll(script, play, core):
    """Six slow steps down a news article, and then the model read it after all."""
    s = script("http://lab.test/article", [{"do": "scroll", "text": "down"}], [{"do": "done", "text": "The Blue One weighs 167 grams."}])
    msg, _ = await play("Open lab.test/article, look at it and then tell me which phone is lighter")
    assert msg["content"] == "The Blue One weighs 167 grams." and "167 grams" not in s.prompts[0] and "--- full text of the page ---" in s.prompts[1] and "167 grams" in s.prompts[1]


async def test_scrolling_is_scrolling_when_it_was_asked_for(script, play, core):
    s = script("http://lab.test/article", [{"do": "scroll", "text": "down"}], [{"do": "done", "text": "Done."}])
    await play("Open lab.test/article and scroll down")
    assert not any("--- full text of the page ---" in p for p in s.prompts)
