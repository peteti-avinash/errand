"""Claude through the Messages API. Newer Claude models reject sampling settings and forced tool choice, so neither is sent."""
import copy
import json

import httpx

from .base import ModelError, OnText, Reply, ToolCall, http_error, network_error


def _strict(schema: dict) -> dict:
    """Structured output needs closed objects and doesn't take array length limits (we check those ourselves)."""
    s = copy.deepcopy(schema)

    def walk(n: dict) -> None:
        n.pop("maxItems", None)
        if n.get("minItems", 0) > 1:
            n.pop("minItems")
        if n.get("type") == "object":
            n["additionalProperties"] = False
            for v in n.get("properties", {}).values():
                walk(v)
        elif n.get("type") == "array":
            walk(n["items"])
    walk(s)
    return s


class Anthropic:
    label = "Claude"

    def __init__(self, http: httpx.AsyncClient, base_url: str, key: str | None):
        self.http, self.base, self.key = http, base_url.rstrip("/"), key

    def _headers(self) -> dict:
        return {"x-api-key": self.key or "", "anthropic-version": "2023-06-01"}

    async def models(self) -> list[str]:
        try:
            r = await self.http.get(self.base + "/models", params={"limit": 100}, headers=self._headers(), timeout=20)
        except httpx.HTTPError as e:
            raise network_error(e, self.label) from e
        if r.status_code != 200:
            raise http_error(r.status_code, r.text, self.label)
        return [m["id"] for m in r.json().get("data", [])]

    async def chat(self, model: str, messages: list[dict], *, tools: list[dict] | None = None, schema: dict | None = None,
                   max_tokens: int = 1024, on_text: OnText | None = None, think: bool = False) -> Reply:
        system, out = "", []

        def add(role: str, blocks: list[dict]) -> None:
            if out and out[-1]["role"] == role:
                out[-1]["content"] += blocks
            else:
                out.append({"role": role, "content": blocks})
        for m in messages:
            text = m.get("content") or ""
            if m["role"] == "system":
                system += ("\n\n" if system else "") + text
            elif m["role"] == "tool":
                add("user", [{"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": text or "(empty)"}])
            elif m["role"] == "assistant" and (m.get("raw") or {}).get("for") == "anthropic":
                add("assistant", m["raw"]["content"])  # thinking blocks must return unchanged within a tool loop
            else:
                blocks = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": i}} for i in m.get("images") or []]
                if text:
                    blocks.append({"type": "text", "text": text})
                blocks += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.args} for c in m.get("tool_calls") or []]
                if blocks:
                    add(m["role"], blocks)
        body: dict = {"model": model, "messages": out, "max_tokens": max(max_tokens, 8000), "stream": True}
        if system:
            body["system"] = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        if tools:
            body["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]
        if schema:
            body["output_config"] = {"format": {"type": "json_schema", "schema": _strict(schema)}}
        rep, blocks, parts = Reply(model=model), {}, {}
        try:
            async with self.http.stream("POST", self.base + "/messages", json=body, headers=self._headers(),
                                        timeout=httpx.Timeout(300, connect=15)) as r:
                if r.status_code != 200:
                    raise http_error(r.status_code, (await r.aread()).decode("utf-8", "replace"), self.label)
                async for line in r.aiter_lines():
                    if not line.startswith("data:") or line[5:].strip() in ("", "[DONE]"):
                        continue
                    d = json.loads(line[5:])
                    k, i = d.get("type"), d.get("index")
                    if k == "error":
                        raise ModelError("server", f"Claude: {d['error'].get('message', '')}"[:300])
                    if k == "message_start":
                        if on_text:
                            await on_text("")  # it is at work
                        u = d["message"].get("usage") or {}
                        rep.input = sum(u.get(x) or 0 for x in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
                    elif k == "content_block_start":
                        blocks[i], parts[i] = d["content_block"], ""
                    elif k == "content_block_delta":
                        x, b = d["delta"], blocks[i]
                        if x["type"] == "text_delta":
                            b["text"] = b.get("text", "") + x["text"]
                            rep.text += x["text"]
                            if on_text:
                                await on_text(x["text"])
                        elif x["type"] == "input_json_delta":
                            parts[i] += x["partial_json"]
                        elif x["type"] == "thinking_delta":
                            b["thinking"] = b.get("thinking", "") + x["thinking"]
                        elif x["type"] == "signature_delta":
                            b["signature"] = b.get("signature", "") + x["signature"]
                    elif k == "message_delta":
                        rep.stop = d["delta"].get("stop_reason") or rep.stop
                        rep.output = (d.get("usage") or {}).get("output_tokens") or rep.output
        except httpx.HTTPError as e:
            raise network_error(e, self.label) from e
        for i, b in blocks.items():
            if b["type"] == "tool_use":
                b["input"] = json.loads(parts[i]) if parts[i].strip() else {}
                rep.tool_calls.append(ToolCall(b["id"], b["name"], b["input"]))
        if rep.stop == "refusal":
            raise ModelError("request", "Claude declined this request.")
        rep.raw = {"for": "anthropic", "content": [b for b in blocks.values() if b["type"] != "text" or b.get("text")]}
        return rep
