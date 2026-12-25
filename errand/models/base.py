"""Types shared by the model adapters.

Neutral message: {"role": system|user|assistant|tool, "content": str, "images": [base64 jpeg], "tool_calls": [ToolCall],
"tool_call_id": str, "name": str, "raw": provider-specific data that must go back unchanged in the same tool loop}.
"""
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import httpx

OnText = Callable[[str], Awaitable[None]]


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class Reply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input: int = 0
    output: int = 0
    cost: float | None = None
    stop: str = ""
    raw: dict | None = None
    provider: str = ""
    model: str = ""


class ModelError(Exception):
    """kind: auth, limit, rate, network, server, missing, busy, slow, format, request, setup. The kinds in BACKUP may move on to the backup models."""
    BACKUP = {"limit", "rate", "network", "server", "missing", "busy", "slow"}

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


GONE = re.compile(r"model\b.{0,80}\b(not found|does not exist|doesn't exist|not exist|not a valid|no longer|decommissioned|retired)|(unknown|invalid|no such) model\b|not a chat model|not a valid model", re.I | re.S)


def http_error(status: int, body: str, label: str) -> ModelError:
    try:
        d = json.loads(body)
        d = d[0] if isinstance(d, list) and d else d
        e = d.get("error", d)
        msg = (e.get("message") or e.get("detail") or json.dumps(e)) if isinstance(e, dict) else str(e)
    except (ValueError, AttributeError):
        msg = re.sub(r"<[^>]+>|\s+", " ", body).strip()
    msg = msg[:300]
    if status in (401, 403):
        return ModelError("auth", f"{label} did not accept the key: {msg}")
    if status == 402 or (status == 429 and re.search(r"quota|billing|credit|per day|daily", msg, re.I)):
        return ModelError("limit", f"{label} says the key has reached its limit: {msg}")
    if status == 429:
        return ModelError("rate", f"{label} is asking to slow down: {msg}")
    if status in (404, 410) or (status in (400, 422) and GONE.search(msg)):  # the service has no such model, or it is not one that can chat
        return ModelError("missing", f"{label} does not offer this model for chat ({status}: {msg}). Choose another one in Settings, under AI models.")
    if status >= 500:
        return ModelError("server", f"{label} has a problem right now ({status}): {msg}")
    return ModelError("request", f"{label} refused the request ({status}): {msg}")


def network_error(e: httpx.HTTPError, label: str) -> ModelError:
    return ModelError("network", f"Could not reach {label} ({type(e).__name__}).")


def extract_json(text: str) -> dict:
    """The first complete JSON object in a reply, even with code fences or thinking text around it."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    dec, i = json.JSONDecoder(), text.find("{")
    while i != -1:
        try:
            v, _ = dec.raw_decode(text[i:])
            if isinstance(v, dict):
                return v
        except ValueError:
            pass
        i = text.find("{", i + 1)
    raise ValueError("no JSON object in the reply")


def check(value, schema: dict, path: str = "answer") -> None:
    """A small validator for the subset of JSON Schema used here."""
    t = schema.get("type")
    kinds = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "number": (int, float)}
    if t and (not isinstance(value, kinds[t]) or (t in ("integer", "number") and isinstance(value, bool))):
        raise ValueError(f"{path} must be of type {t}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{path} must be one of {schema['enum']}")
    if t == "object":
        for k in schema.get("required", []):
            if k not in value:
                raise ValueError(f"{path}.{k} is missing")
        for k, s in schema.get("properties", {}).items():
            if value.get(k) is not None:
                check(value[k], s, f"{path}.{k}")
            else:
                value.pop(k, None)
    elif t == "array":
        if len(value) < schema.get("minItems", 0):
            raise ValueError(f"{path} is empty")
        del value[schema.get("maxItems", len(value)):]
        for i, v in enumerate(value):
            check(v, schema["items"], f"{path}[{i}]")
