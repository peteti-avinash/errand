"""Model adapters, keys, limits and privacy, against a stand-in for each provider."""
import asyncio
import json
import logging

import httpx
import pytest

from errand.db import DB
from errand.models.base import ModelError, Reply
from errand.models.keys import KeyStore, RedactFilter
from errand.models.router import Router

KEY = "nvapi-abcdefghijklmnop1234"
SCHEMA = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}
HI = [{"role": "user", "content": "hi"}]
sse = lambda *ev: httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in ev) + "data: [DONE]\n\n")
say = lambda t, **u: sse({"choices": [{"delta": {"content": t[:2]}}]}, {"choices": [{"delta": {"content": t[2:]}, "finish_reason": "stop"}]}, {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 5, **u}})


@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setenv("ERRAND_KEYRING", "file")
    monkeypatch.setattr("asyncio.sleep", _nosleep)
    seen = []

    def build(handler, keys=("nvidia",)):
        def h(req):
            seen.append(req)
            return handler(req)
        db = DB(tmp_path / "t.db")
        ks = KeyStore(db, tmp_path)
        for k in keys:
            ks.set(k, KEY)
        r = Router(db, ks, transport=httpx.MockTransport(h))
        db.set("gpu_wait", False)
        r.seen = seen
        return r
    return build


async def _nosleep(_):
    return None


def ollama(req):
    if req.url.path == "/api/show":
        return httpx.Response(200, json={"capabilities": ["completion", "tools", "vision", "thinking"]})
    return httpx.Response(200, text='{"message":{"content":"{\\"n\\": 7}"}}\n{"done":true,"prompt_eval_count":9,"eval_count":4}\n')


async def test_openai_style_chat_tools_images(make):
    def h(req):
        b = json.loads(req.content)
        assert req.headers["authorization"] == f"Bearer {KEY}" and b["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,QUJD")
        return sse({"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "browse_web", "arguments": '{"ta'}}]}}]},
                   {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": 'sk":"x"}'}}]}}]}, {"choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 2, "cost": 0.01}})
    r = make(h)
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    rep = await r.call("chat", [{"role": "user", "content": "x", "images": ["QUJD"]}], tools=[{"name": "browse_web", "description": "", "parameters": {}}])
    assert rep.tool_calls[0].args == {"task": "x"} and rep.cost == 0.01 and r.used_today() == {"nvidia": 5}


async def test_structured_falls_back_and_repairs(make):
    n = []

    def h(req):
        b = json.loads(req.content)
        n.append(b)
        if b.get("response_format", {}).get("type") == "json_schema":
            return httpx.Response(400, json={"error": {"message": "response_format json_schema is not supported"}})
        return say("no idea" if len(n) == 2 else '```json\n{"n": 3}\n```')
    r = make(h)
    r.db.set("jobs", {"browse": {"provider": "nvidia", "model": "m"}})
    v, _ = await r.structured("browse", HI, SCHEMA)
    assert v == {"n": 3} and [x.get("response_format", {}).get("type") for x in n] == ["json_schema", "json_object", "json_object"]


async def test_an_answer_without_a_word_is_asked_again(make):
    """A model once finished a search of 50 seconds with the answer "{"."""
    n = []
    r = make(lambda req: n.append(1) or say('{"answer": "{"}' if len(n) == 1 else '{"answer": "Australia won."}'))
    r.db.set("jobs", {"browse": {"provider": "nvidia", "model": "m"}})
    v, _ = await r.structured("browse", HI, {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]})
    assert v == {"answer": "Australia won."} and len(n) == 2


async def test_claude_request_shape_and_tool_loop(make):
    def h(req):
        b = json.loads(req.content)
        assert req.headers["x-api-key"] == KEY and not {"temperature", "top_p", "tool_choice", "thinking"} & set(b) and b["system"][0]["text"] == "sys"
        if len(b["messages"]) > 1:
            assert b["messages"][1]["content"][0] == {"type": "thinking", "thinking": "hm", "signature": "s1"} and b["messages"][2]["content"][0]["type"] == "tool_result"
        return sse({"type": "message_start", "message": {"usage": {"input_tokens": 5, "cache_read_input_tokens": 10}}}, {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}},
                   {"type": "content_block_delta", "index": 0, "delta": {"type": "thinking_delta", "thinking": "hm"}}, {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "s1"}},
                   {"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "t1", "name": "remember", "input": {}}},
                   {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": '{"fact":"y"}'}}, {"type": "message_delta", "delta": {"stop_reason": "tool_use"}, "usage": {"output_tokens": 7}})
    r = make(h, ("anthropic",))
    r.db.set("jobs", {"chat": {"provider": "anthropic", "model": "claude-x"}})
    msgs = [{"role": "system", "content": "sys"}, *HI]
    rep = await r.call("chat", msgs)
    assert rep.tool_calls[0].args == {"fact": "y"} and (rep.input, rep.output) == (15, 7)
    await r.call("chat", [*msgs, {"role": "assistant", "content": "", "tool_calls": rep.tool_calls, "raw": rep.raw}, {"role": "tool", "tool_call_id": "t1", "name": "remember", "content": "Saved."}])


async def test_ollama_local(make):
    r = make(ollama, ())
    v, rep = await r.structured("browse", HI, SCHEMA)
    b = json.loads(r.seen[-1].content)
    assert v == {"n": 7} and rep.provider == "local" and b["think"] is False and b["format"] == SCHEMA and b["options"]["num_ctx"] == 16384 and r.used_today() == {"local": 13}


async def test_wrong_key_is_plain_and_hides_the_key(make):
    r = make(lambda q: httpx.Response(401, json={"error": {"message": f"Bad key {KEY}"}}))
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    with pytest.raises(ModelError) as e:
        await r.call("chat", HI)
    assert e.value.kind == "auth" and KEY not in str(e.value) and "did not accept the key" in str(e.value)


async def test_backup_order_daily_limit_and_no_silent_cloud(make):
    def h(req):
        if req.url.host == "127.0.0.1":
            return httpx.Response(500, text="down") if req.url.path == "/api/chat" else ollama(req)
        return httpx.Response(429, json={"error": {"message": "quota exceeded"}}) if req.url.host == "api.groq.com" else say("ready")
    r = make(h, ("nvidia", "groq"))
    r.db.set("backup", [{"provider": "nvidia", "model": "m"}])
    with pytest.raises(ModelError):  # local fails, and may not move to the cloud by itself
        await r.call("chat", HI)
    assert {q.url.host for q in r.seen} == {"127.0.0.1"}
    r.db.set("cloud_fallback", True)
    assert (await r.call("chat", HI)).provider == "nvidia"
    r.db.set("jobs", {"chat": {"provider": "groq", "model": "g"}})
    assert (await r.call("chat", HI)).provider == "nvidia"
    r.db.set("limits", {"nvidia": 20})
    before = len([q for q in r.seen if "nvidia" in q.url.host])
    with pytest.raises(ModelError) as e:
        await r.call("chat", HI)
    assert "daily limit" in str(e.value) and len([q for q in r.seen if "nvidia" in q.url.host]) == before


async def test_cloud_steps_in_when_local_is_missing_busy_or_garbled(make, monkeypatch):
    state = {"show": 404}

    def h(req):
        if req.url.host != "127.0.0.1":
            return say('{"n": 5}')
        if req.url.path == "/api/show":
            return httpx.Response(state["show"], json={"capabilities": [], "error": "not found"})
        return httpx.Response(200, json={"models": []}) if req.url.path == "/api/ps" else httpx.Response(200, text='{"message":{"content":"hm"},"done":true}\n')
    r = make(h)
    with pytest.raises(ModelError) as e:
        await r.call("chat", HI)
    assert "ollama pull" in str(e.value)
    r.db.set("backup", [{"provider": "nvidia", "model": "m"}])
    r.db.set("cloud_fallback", True)
    assert (await r.call("chat", HI)).provider == "nvidia"  # not installed
    state["show"] = 200
    v, rep = await r.structured("browse", HI, SCHEMA)
    assert v == {"n": 5} and rep.provider == "nvidia"  # installed, but can't keep to the format

    async def busy(_):
        return 5000
    monkeypatch.setattr("errand.models.gpu.others", busy)
    monkeypatch.setattr("errand.models.gpu.time.monotonic", iter(range(0, 1000, 3)).__next__)
    r.db.set("gpu_wait", True)
    assert (await r.call("chat", HI)).provider == "nvidia"  # another program has the graphics card


async def test_private_text_stays_local(make):
    r = make(lambda q: ollama(q) if q.url.host == "127.0.0.1" else say("ready"))
    msgs = [{"role": "system", "content": "You help."}, {"role": "system", "private": True, "content": "Lives at 12 Lake Road"}, *HI]
    await r.call("chat", msgs)
    assert b"Lake Road" in r.seen[-1].content
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    await r.call("chat", msgs)
    assert b"Lake Road" not in r.seen[-1].content
    r.db.set("keep_private_local", False)
    await r.call("chat", msgs)
    assert b"Lake Road" in r.seen[-1].content


def test_keys_are_encrypted_and_kept_out_of_logs(make, tmp_path, caplog):
    r = make(ollama)
    r.db.conn.execute("PRAGMA wal_checkpoint(FULL)")
    assert KEY.encode() not in b"".join(p.read_bytes() for p in tmp_path.iterdir()) and KEY not in json.dumps(r.info()) and r.info()[10]["hint"] == "…1234"
    assert (tmp_path / "master.key").stat().st_mode & 0o777 == 0o600
    f, rec = RedactFilter(r.keys), logging.LogRecord("x", 20, "", 0, "sent %s and Bearer abcdefghijklmnopq", (KEY,), None)
    f.filter(rec)
    assert KEY not in rec.getMessage() and "abcdefghijkl" not in rec.getMessage()
    with pytest.raises(ValueError):
        r.add_custom("x", "http://example.com/v1")
    assert r.add_custom("LM Studio", "http://localhost:1234/v1") == "custom-lm-studio" and r.is_local("custom-lm-studio")


async def test_a_local_model_that_drops_out_is_started_again(make, monkeypatch):
    waits, tries, told = [], [], []

    async def quick(s):
        waits.append(s)
    monkeypatch.setattr("errand.models.router.asyncio.sleep", quick)
    r = make(ollama, ())

    async def chat(model, messages, on_text=None, **kw):
        tries.append(model)
        if len(tries) < 3:
            raise ModelError("network", "Could not reach Ollama (RemoteProtocolError).")
        return Reply(text="back", model=model)
    monkeypatch.setattr(r.ollama, "chat", chat)

    async def status(t):
        told.append(t)
    assert (await r.call("chat", [{"role": "user", "content": "hi"}], on_status=status)).text == "back"
    assert waits == [3, 8] and "Starting it again" in told[0]

    async def dead(model, messages, on_text=None, **kw):
        raise ModelError("network", "gone")
    monkeypatch.setattr(r.ollama, "chat", dead)
    monkeypatch.setattr("errand.models.router.gpu.low_memory", lambda: True)
    with pytest.raises(ModelError, match="low on memory"):
        await r.call("chat", [{"role": "user", "content": "hi"}])


NV = ["bigcode/starcoder2-15b", "google/gemma-3-12b-it", "nvidia/embed-qa-4", "nvidia/nemotron-3.5-lightning-30b-a3b", "qwen/qwen4-35b-a3b"]


def nvidia(working):
    def h(req):
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": m} for m in NV]})
        return say('{"city": "Tokyo"}') if json.loads(req.content)["model"] in working else httpx.Response(404, text="404 page not found")
    return h


async def test_a_model_that_cannot_chat_is_skipped_and_remembered(make):
    r = make(nvidia({"qwen/qwen4-35b-a3b"}))
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": NV[0]}})
    with pytest.raises(ModelError) as e:
        await r.call("chat", HI)
    assert e.value.kind == "missing" and NV[0] in str(e.value) and "Settings" in str(e.value)
    r.db.set("backup", [{"provider": "nvidia", "model": "qwen/qwen4-35b-a3b"}])
    r.gone.clear()
    r.seen.clear()
    assert (await r.call("chat", HI)).model == "qwen/qwen4-35b-a3b"
    assert (await r.structured("chat", HI, {"type": "object", "properties": {}}))[1].model == "qwen/qwen4-35b-a3b"
    assert [json.loads(q.content)["model"] for q in r.seen] == [NV[0], "qwen/qwen4-35b-a3b", "qwen/qwen4-35b-a3b"]  # the broken one is asked once


async def test_choosing_a_service_finds_a_model_that_answers(make):
    r = make(nvidia({NV[3], NV[4]}))
    assert await r.models("nvidia") == [NV[1], NV[3], NV[4]]  # only those that can chat
    assert await r.suggest("nvidia") == NV[3]
    r.db.set("backup", [{"provider": "nvidia", "model": NV[4]}])
    assert await r.suggest("nvidia") == NV[3]  # being used already does not make a slower one better
    real, wait = r.adapter("nvidia"), asyncio.Event()

    class Slow:
        models = real.models

        async def chat(self, m, *a, **k):
            await (wait.wait() if m == NV[3] else asyncio.wait([asyncio.ensure_future(wait.wait())], timeout=0.05))
            return Reply(text='{"city": "Tokyo"}', model=m)
    r._adapters["nvidia"] = Slow()
    assert await asyncio.wait_for(r.suggest("nvidia"), 6) == NV[4]  # the best one does not answer: no long wait for it
    r._adapters["nvidia"] = real
    with pytest.raises(ModelError) as e:
        await make(nvidia(set())).suggest("nvidia")
    assert e.value.kind == "missing" and "NVIDIA" in str(e.value)
    with pytest.raises(ModelError) as e:
        await make(lambda q: nvidia(set())(q) if q.url.path.endswith("/models") else httpx.Response(401, text=f"bad {KEY}")).suggest("nvidia")
    assert e.value.kind == "auth" and KEY not in str(e.value)
    r = make(nvidia(set()))
    pid = r.add_custom("My server", "http://localhost:1234/v1")
    r.seen.clear()
    assert await r.suggest(pid) in NV and not [q for q in r.seen if q.url.path.endswith("/completions")]  # your own server: nothing is loaded just to try it


@pytest.mark.parametrize("status,text,kind", [(400, "xyz is not a valid model ID", "missing"), (400, "The model `m` has been decommissioned", "missing"), (410, "Gone", "missing"),
                                              (400, "response_format json_schema is not supported", "request"), (400, "max_tokens is too large", "request"), (400, "With this model max_tokens is not supported, use max_completion_tokens", "request"), (400, "This model does not support image input", "request")])
def test_errors_that_mean_another_model_is_needed(status, text, kind):
    from errand.models.base import http_error
    assert http_error(status, json.dumps({"error": {"message": text}}), "X").kind == kind


async def test_nvidia_models_are_told_not_to_think(make):
    sent = []

    def h(req):
        b = json.loads(req.content)
        sent.append("chat_template_kwargs" in b)
        return httpx.Response(400, json={"error": {"message": "Extra inputs are not permitted: chat_template_kwargs"}}) if sent[-1] and b["model"] == "strict" else say("ready")
    r = make(h)
    assert (await r.test("nvidia", "m")).text == "ready" and sent == [True]
    assert (await r.test("nvidia", "strict")).text == "ready" and (await r.test("nvidia", "strict")).text == "ready"
    assert sent == [True, True, False, False]  # refused once, remembered after that


def cloud_and_local(cloud):
    def h(req):
        if req.url.host == "127.0.0.1":
            return httpx.Response(200, json={"models": []}) if req.url.path == "/api/ps" else ollama(req)
        return cloud(req)
    return h


async def test_this_computer_steps_in_when_the_cloud_fails(make):
    r = make(cloud_and_local(lambda q: httpx.Response(404, text="404 page not found")))
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    assert (await r.call("chat", HI)).provider == "local"
    r.db.set("local_last", False)
    with pytest.raises(ModelError) as e:
        await r.call("chat", HI)
    assert e.value.kind == "missing"
    r = make(lambda q: httpx.Response(404, json={"error": "not found"}))  # no local model either: the reason that counts is the one of the model you chose
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    r.db.set("local_last", True)
    with pytest.raises(ModelError) as e:
        await r.call("chat", HI)
    assert "NVIDIA" in str(e.value) and "ollama pull" not in str(e.value)


async def test_a_cloud_model_that_does_not_begin_is_left_for_ten_minutes(make, monkeypatch):
    monkeypatch.setattr("errand.models.router.STALL", 0.05)
    r = make(cloud_and_local(lambda q: say("ready")))
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    real, asked = r.adapter("nvidia"), []

    class Stuck:
        async def chat(self, *a, **k):
            asked.append(1)
            await asyncio.Event().wait()
    r._adapters["nvidia"], said = Stuck(), []

    async def status(t):
        said.append(t)
    assert (await r.call("chat", HI, on_status=status)).provider == "local" and "Using qwen3.5:9b" in said[0]
    assert (await r.call("chat", HI)).provider == "local" and len(asked) == 1  # not tried again at every step

    class Thinks:
        async def chat(self, m, msgs, *, on_text, **k):
            await on_text("")  # slow, but at work
            await asyncio.wait([asyncio.ensure_future(asyncio.Event().wait())], timeout=0.2)
            return Reply(text="thought about it", model=m)
    r.gone.clear()
    r._adapters["nvidia"] = Thinks()
    assert (await r.call("chat", HI)).text == "thought about it"
    r._adapters["nvidia"] = real


async def test_a_sleeping_graphics_card_is_left_asleep(chip, tmp_path, monkeypatch):
    """Every question woke the card for a moment, and the user's laptop showed two messages each time."""
    from errand.models import gpu
    smi, asked = tmp_path / "nvidia-smi", tmp_path / "asked"
    smi.write_text(f"#!/bin/sh\necho x >> {asked}\necho '3000, 8000'\n")
    smi.chmod(0o755)
    monkeypatch.setattr(gpu.shutil, "which", lambda name: str(smi))

    class Nothing:
        async def loaded(self):
            return []
    assert await gpu.others(Nothing()) == 0 and await gpu.usage() == (0, 8151) and not asked.exists()
    (chip / "power" / "runtime_status").write_text("active\n")
    assert await gpu.others(Nothing()) == 3000 and await gpu.usage() == (3000, 8000)
    (chip / "vendor").write_text("0x1002\n")  # another make of card: nothing is known about sleeping
    (chip / "power" / "runtime_status").write_text("suspended\n")
    assert not gpu.asleep()


async def test_a_graphics_card_that_gave_up_is_named(core, chip):
    """Memory ran out while the chip went to sleep, and its driver gave up. The model then ran on the processor, and nobody said why it took minutes."""
    from errand.models import gpu
    assert core._slow("local", 90) == {} and not gpu.broken()
    (chip / "power" / "runtime_status").write_text("error\n")
    assert "Restarting the computer" in core._slow("local", 90)["chip"] and core._slow("local", 3) == {} and "chip" not in core._slow("nvidia", 90)
    assert not gpu.asleep()
    with pytest.raises(ValueError, match="graphics chip"):
        await core.improve.practise("home:9b", "x")


@pytest.mark.parametrize("second", ["answers", "refuses"])
async def test_a_request_that_is_stuck_is_sent_once_more(make, monkeypatch, second):
    """One step of a search took 40 seconds in a queue, while the others took one."""
    monkeypatch.setattr("errand.models.router.AGAIN", 0.05)
    r = make(cloud_and_local(lambda q: say("ready")))
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    r.db.set("local_last", False)
    r.adapter("nvidia")
    asked, left, heard = [], [], []

    class Queue:
        async def chat(self, m, msgs, *, on_text, **k):
            n = len(asked)
            asked.append(n)
            try:
                if n == 0:
                    await asyncio.wait([asyncio.ensure_future(asyncio.Event().wait())], timeout=0.25 if second == "refuses" else 30)
                elif second == "refuses":
                    raise ModelError("rate", "too many requests")
                for t in ("Hello ", "there"):
                    await on_text(t)
                return Reply(text="Hello there", model=m)
            except asyncio.CancelledError:
                left.append(n)
                raise
    r._adapters["nvidia"] = Queue()

    async def on_text(t):
        heard.append(t)
    rep = await asyncio.wait_for(r.call("chat", HI, on_text=on_text), 3)
    await asyncio.wait([asyncio.ensure_future(asyncio.Event().wait())], timeout=0.05)
    assert rep.text == "Hello there" and heard == ["Hello ", "there"] and asked == [0, 1] and left == ([0] if second == "answers" else [])


async def test_both_begin_and_only_one_is_heard(make, monkeypatch):
    monkeypatch.setattr("errand.models.router.AGAIN", 0.05)
    r = make(cloud_and_local(lambda q: say("ready")))
    r.db.set("jobs", {"chat": {"provider": "nvidia", "model": "m"}})
    r.adapter("nvidia")
    asked, heard = [], []

    class Late:
        async def chat(self, m, msgs, *, on_text, **k):
            asked.append(1)
            me = len(asked)
            await asyncio.wait([asyncio.ensure_future(asyncio.Event().wait())], timeout=0.12 if me == 1 else 0.07)  # they begin together
            for t in "abc":
                await on_text(f"{t}{me}")
                await asyncio.sleep(0)
            return Reply(text=f"abc{me}", model=m)
    r._adapters["nvidia"] = Late()

    async def on_text(t):
        heard.append(t)
    rep = await r.call("chat", HI, on_text=on_text)
    assert len(heard) == 3 and len({h[1] for h in heard}) == 1 and rep.text == "abc" + heard[0][1]


async def test_a_sister_model_steps_in(make, monkeypatch):
    """"Hi" took 43 seconds: the chosen model did not answer, and another one with the same key did in half a second."""
    monkeypatch.setattr("errand.models.router.AGAIN", 0.05)
    r = make(cloud_and_local(lambda q: say("ready")))
    r.db.set("jobs", {j: {"provider": "nvidia", "model": "stuck"} for j in ("chat", "vision")})
    r.adapter("nvidia")
    asked, said, tried = [], [], []

    class Service:
        async def chat(self, m, msgs, *, on_text=None, **k):
            asked.append(m)
            if m == "stuck":
                await asyncio.Event().wait()
            await on_text("hello")
            return Reply(text="hello", model=m)

    async def suggest(pid, but=""):
        tried.append(but)
        return "sister"

    async def status(t):
        said.append(t)
    r._adapters["nvidia"], r.suggest = Service(), suggest
    rep = await asyncio.wait_for(r.call("chat", HI, on_status=status), 3)
    assert rep.model == "sister" and rep.provider == "nvidia" and asked == ["stuck", "sister"] and said == ["stuck does not answer right now. sister of the same service does."]
    assert (await r.call("chat", HI)).model == "sister" and asked[2:] == ["sister"] and tried == ["stuck"]  # at once, for ten minutes
    assert r.db.get("jobs")["chat"]["model"] == "stuck"  # what you chose stays chosen
    r.gone.clear()
    r.stands.clear()  # after a restart the sister is known without trying six models again
    assert (await asyncio.wait_for(r.call("chat", HI), 3)).model == "sister" and tried == ["stuck"]
    assert (await asyncio.wait_for(r.call("vision", [{"role": "user", "content": "look", "images": ["aGk="]}]), 3)).provider == "local"  # nobody knows whether the sister can see
