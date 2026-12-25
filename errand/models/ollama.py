"""Local models through Ollama's native API, which lets us set the context size and force the output format."""
import json
import uuid

import httpx

from .base import ModelError, OnText, Reply, ToolCall, http_error, network_error


class Ollama:
    label = "Ollama"

    def __init__(self, http: httpx.AsyncClient, base_url: str, num_ctx: int = 16384, keep_alive: str = "5m"):
        self.http, self.base, self.num_ctx, self.keep_alive = http, base_url.rstrip("/"), num_ctx, keep_alive
        self._caps: dict[str, list[str]] = {}

    async def _json(self, method: str, path: str, **kw) -> dict:
        try:
            r = await self.http.request(method, self.base + path, **kw)
        except httpx.HTTPError as e:
            raise ModelError("network", "Ollama is not running on this computer. Start it, or choose another model in Settings.") from e
        if r.status_code == 404 and path == "/api/show":
            raise ModelError("missing", f"The model {kw['json']['model']} is not installed. Install it with: ollama pull {kw['json']['model']}")
        if r.status_code != 200:
            raise http_error(r.status_code, r.text, self.label)
        return r.json()

    async def _json_free(self, method: str, path: str, **kw) -> None:
        """For answers without content."""
        try:
            r = await self.http.request(method, self.base + path, **kw)
        except httpx.HTTPError as e:
            raise ModelError("network", "Ollama is not running on this computer.") from e
        if r.status_code not in (200, 404):
            raise http_error(r.status_code, r.text, self.label)

    async def models(self) -> list[str]:
        return sorted(m["name"] for m in (await self._json("GET", "/api/tags", timeout=8)).get("models", []))

    async def sizes(self) -> dict[str, float]:
        """What is installed here, and how many GB each one takes."""
        return {m["name"]: (m.get("size") or 0) / 1e9 for m in (await self._json("GET", "/api/tags", timeout=8)).get("models", [])}

    async def loaded(self) -> list[dict]:
        return (await self._json("GET", "/api/ps", timeout=8)).get("models", [])

    async def capabilities(self, model: str) -> list[str]:
        if model not in self._caps:
            self._caps[model] = (await self._json("POST", "/api/show", json={"model": model}, timeout=15)).get("capabilities") or []
        return self._caps[model]

    async def unload(self, model: str) -> None:
        await self._json("POST", "/api/generate", json={"model": model, "keep_alive": 0}, timeout=30)

    async def chat(self, model: str, messages: list[dict], *, tools: list[dict] | None = None, schema: dict | None = None,
                   max_tokens: int = 1024, on_text: OnText | None = None, think: bool = False) -> Reply:
        out = []
        for m in messages:
            d = {"role": m["role"], "content": m.get("content") or ""}
            if m.get("images"):
                d["images"] = m["images"]
            if m.get("tool_calls"):
                d["tool_calls"] = [{"function": {"name": c.name, "arguments": c.args}} for c in m["tool_calls"]]
            if m["role"] == "tool":
                d["tool_name"] = m.get("name", "")
            out.append(d)
        body = {"model": model, "messages": out, "stream": True, "keep_alive": self.keep_alive,
                "options": {"num_ctx": self.num_ctx, "num_predict": max_tokens, "temperature": 0.0 if schema else 0.6}}
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        if schema:
            body["format"] = schema
        if "thinking" in await self.capabilities(model):
            body["think"] = think
        rep = Reply(model=model)
        try:
            async with self.http.stream("POST", self.base + "/api/chat", json=body, timeout=httpx.Timeout(600, connect=8)) as r:
                if r.status_code != 200:
                    raise http_error(r.status_code, (await r.aread()).decode("utf-8", "replace"), self.label)
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    d = json.loads(line)
                    if d.get("error"):
                        raise ModelError("server", f"Ollama: {d['error']}"[:300])
                    msg = d.get("message") or {}
                    if msg.get("content"):
                        rep.text += msg["content"]
                        if on_text:
                            await on_text(msg["content"])
                    for c in msg.get("tool_calls") or []:
                        f = c.get("function") or {}
                        rep.tool_calls.append(ToolCall(c.get("id") or uuid.uuid4().hex[:8], f.get("name", ""), f.get("arguments") or {}))
                    if d.get("done"):
                        rep.input, rep.output = d.get("prompt_eval_count") or 0, d.get("eval_count") or 0
                        rep.stop = d.get("done_reason") or ""
        except httpx.HTTPError as e:
            raise network_error(e, self.label) from e
        return rep
