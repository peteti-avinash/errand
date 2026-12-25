"""Any service that speaks the OpenAI chat format. Services differ in small ways, so an option they refuse is dropped and remembered."""
import json
import re
import uuid

import httpx

from .base import ModelError, OnText, Reply, ToolCall, extract_json, http_error, network_error


class OpenAICompat:
    def __init__(self, http: httpx.AsyncClient, pid: str, label: str, base_url: str, key: str | None):
        self.http, self.pid, self.label, self.base, self.key = http, pid, label, base_url.rstrip("/"), key
        self.quirks: dict[str, dict] = {}

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.key}"} if self.key else {}

    async def models(self) -> list[str]:
        try:
            r = await self.http.get(self.base + "/models", headers=self._headers(), timeout=20)
        except httpx.HTTPError as e:
            raise network_error(e, self.label) from e
        if r.status_code != 200:
            raise http_error(r.status_code, r.text, self.label)
        d = r.json()
        rows = d.get("data", d.get("models", [])) if isinstance(d, dict) else d
        return sorted({(m.get("id") or m.get("name") or "").removeprefix("models/") for m in rows} - {""})

    def _messages(self, messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            d: dict = {"role": m["role"], "content": m.get("content") or ""}
            if m.get("images"):
                d["content"] = [{"type": "text", "text": m.get("content") or ""}] + [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{i}"}} for i in m["images"]]
            if m.get("tool_calls"):
                d["tool_calls"] = [{"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.args)}}
                                   for c in m["tool_calls"]]
                if (m.get("raw") or {}).get("for") == self.pid:
                    d.update(m["raw"]["fields"])
            if m["role"] == "tool":
                d["tool_call_id"] = m["tool_call_id"]
            out.append(d)
        return out

    async def chat(self, model: str, messages: list[dict], *, tools: list[dict] | None = None, schema: dict | None = None,
                   max_tokens: int = 1024, on_text: OnText | None = None, think: bool = False) -> Reply:
        q = self.quirks.setdefault(model, {"limit": "max_completion_tokens" if self.pid == "openai" else "max_tokens",
                                           "format": "json_schema", "usage": self.pid != "mistral", "quiet": self.pid == "nvidia"})
        for _ in range(5):
            body = {"model": model, "messages": self._messages(messages), "stream": True, q["limit"]: min(max(max_tokens, 6000), q.get("most", 10**9))}
            if q["usage"]:
                body["stream_options"] = {"include_usage": True}
            if q["quiet"] and not think:  # its models think for ten seconds before every step otherwise
                body["chat_template_kwargs"] = {"enable_thinking": False}
            if self.pid == "openrouter":
                body["usage"] = {"include": True}
            if tools:
                body["tools"] = [{"type": "function", "function": t} for t in tools]
            if schema and q["format"] == "json_schema":
                body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}
            elif schema and q["format"] == "json_object":
                body["response_format"] = {"type": "json_object"}
            try:
                return await self._stream(body, on_text)
            except ModelError as e:
                if e.kind != "request" or not self._adapt(q, str(e).lower(), bool(schema)):
                    raise
        raise ModelError("request", f"{self.label} refused every request format we know for {model}.")

    @staticmethod
    def _adapt(q: dict, err: str, structured: bool) -> bool:
        if "max_tokens" in err or "max_completion_tokens" in err:
            most = re.search(r"(?:at most|maximum(?: \w+){0,4}|up to|less than or equal to|<=|no more than)\D{0,12}(\d[\d,]{2,7})", err)
            if most and "most" not in q and "unsupported parameter" not in err:  # small models can only write short answers
                q["most"] = max(256, int(most[1].replace(",", "")))
                return True
            q["limit"] = "max_tokens" if q["limit"] == "max_completion_tokens" else "max_completion_tokens"
            if q.get("limit_flipped"):
                return False
            q["limit_flipped"] = True
            return True
        if "stream_options" in err and q["usage"]:
            q["usage"] = False
            return True
        if q["quiet"] and not (structured and re.search(r"response_format|json_schema|json_object", err)):
            q["quiet"] = False
            return True
        if structured and q["format"] != "none":
            q["format"] = "json_object" if q["format"] == "json_schema" else "none"
            return True
        return False

    async def _stream(self, body: dict, on_text: OnText | None) -> Reply:
        rep, calls, extra, alive = Reply(model=body["model"]), {}, {}, False
        try:
            async with self.http.stream("POST", self.base + "/chat/completions", json=body, headers=self._headers(),
                                        timeout=httpx.Timeout(300, connect=15)) as r:
                if r.status_code != 200:
                    raise http_error(r.status_code, (await r.aread()).decode("utf-8", "replace"), self.label)
                async for line in r.aiter_lines():
                    if not line.startswith("data:") or line[5:].strip() in ("", "[DONE]"):
                        continue
                    d = json.loads(line[5:])
                    if d.get("error"):
                        raise http_error(int(d["error"].get("code") or 500) if str(d["error"].get("code", "")).isdigit() else 500,
                                         json.dumps(d), self.label)
                    u = d.get("usage") or {}
                    if u:
                        rep.input, rep.output = u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0
                        rep.cost = u.get("cost", rep.cost)
                    for ch in d.get("choices") or []:
                        delta = ch.get("delta") or {}
                        if on_text and not alive:  # it is at work, even if it only thinks so far
                            alive = True
                            await on_text("")
                        rep.stop = ch.get("finish_reason") or rep.stop
                        if delta.get("reasoning_content") and self.pid == "deepseek":
                            extra["reasoning_content"] = extra.get("reasoning_content", "") + delta["reasoning_content"]
                        if isinstance(delta.get("content"), str) and delta["content"]:
                            rep.text += delta["content"]
                            if on_text:
                                await on_text(delta["content"])
                        for c in delta.get("tool_calls") or []:
                            s = calls.setdefault(c.get("index", len(calls)), {"id": "", "name": "", "args": "", "extra": {}})
                            f = c.get("function") or {}
                            s["id"] = c.get("id") or s["id"]
                            s["name"] += f.get("name") or ""
                            s["args"] += f.get("arguments") or ""
        except httpx.HTTPError as e:
            raise network_error(e, self.label) from e
        for s in calls.values():
            try:
                args = extract_json(s["args"]) if s["args"].strip() else {}
            except ValueError:
                args = {}
            rep.tool_calls.append(ToolCall(s["id"] or uuid.uuid4().hex[:8], s["name"], args))
        if extra:
            rep.raw = {"for": self.pid, "fields": extra}
        return rep
