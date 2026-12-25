"""Chooses which model does each job, keeps private text local, counts usage and applies limits and the backup order."""
import asyncio
import ipaddress
import json
import re
import time
from urllib.parse import urlsplit

import httpx

from . import gpu
from .anthropic import Anthropic
from .base import ModelError, Reply, check, extract_json
from .keys import KeyStore
from .ollama import Ollama
from .openai_compat import OpenAICompat

LOCAL = "local"
SEES = re.compile(r"\bvl\b|vision|omni|gemini|claude|gpt-[45]|multimodal|\bvlm\b", re.I)  # models that can look at a picture, by their names
AGAIN = 8  # seconds without a first word, after which a cloud model is asked once more
STALL = 30  # seconds in which a cloud model must have begun to answer, if another one can take over
DEFAULT_MODEL = "qwen3.5:9b"
JOBS = {"chat": "Chat", "browse": "Browser tasks", "vision": "Reading screenshots", "background": "Background work"}
PROVIDERS = {
    "openai": ("OpenAI", "https://api.openai.com/v1", "https://platform.openai.com/api-keys", "https://openai.com/policies/"),
    "anthropic": ("Anthropic (Claude)", "https://api.anthropic.com/v1", "https://platform.claude.com/settings/keys",
                  "https://www.anthropic.com/legal/commercial-terms"),
    "gemini": ("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "https://aistudio.google.com/apikey",
               "https://ai.google.dev/gemini-api/terms"),
    "groq": ("Groq", "https://api.groq.com/openai/v1", "https://console.groq.com/keys", "https://console.groq.com/docs/your-data"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1", "https://openrouter.ai/settings/keys", "https://openrouter.ai/privacy"),
    "mistral": ("Mistral", "https://api.mistral.ai/v1", "https://console.mistral.ai/api-keys", "https://legal.mistral.ai/terms"),
    "deepseek": ("DeepSeek", "https://api.deepseek.com", "https://platform.deepseek.com/api_keys",
                 "https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html"),
    "xai": ("xAI", "https://api.x.ai/v1", "https://console.x.ai", "https://x.ai/legal/terms-of-service-enterprise"),
    "together": ("Together", "https://api.together.xyz/v1", "https://api.together.ai/settings/api-keys", "https://www.together.ai/privacy"),
    "nvidia": ("NVIDIA", "https://integrate.api.nvidia.com/v1", "https://build.nvidia.com/settings/api-keys",
               "https://www.nvidia.com/en-us/agreements/cloud-services/"),
}


# Services list everything they have in one row: also models that only sort, translate, draw, listen or complete code.
NOT_CHAT = re.compile(r"embed|rerank|guard|gliner|clip\b|translat|detector|starcoder|whisper|tts|speech|audio|transcri|realtime|image|video|dall-e|sora|veo|lyria|"
                      r"moderation|safety|\bpii|topic-control|calibration|decider|babbage|davinci|turbo-instruct|\baqa\b|\bocr", re.I)
KNOWN = re.compile(r"qwen|gpt|claude|gemini|llama|glm|kimi|deepseek|mistral|nemotron|minimax|grok|gemma", re.I)
QUICK = re.compile(r"flash|mini\b|lightning|haiku|turbo|instant|fast|small", re.I)
ODD = re.compile(r"preview|exp\b|beta|base\b|code|reason|think|nano|lite|latest|\d{4}-?\d{2}-?\d{2}", re.I)


WRITES = ("gemini", "claude", "gpt", "glm", "inkling", "gemma", "qwen", "llama", "mistral", "deepseek", "kimi")  # those that wrote a Telugu letter without a mistake come before those that were not tried


def fitness(model: str) -> tuple:
    """Which of a service's models to try first: well known, quick or of a good size, and the newest of those. On the practice tasks a large model that answers at once does far better than a small quick one."""
    size = max((float(n) for n in re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)b\b", model.lower())), default=0)
    n = 2 * bool(KNOWN.search(model)) + 3 * bool(QUICK.search(model)) - 3 * bool(ODD.search(model))
    n += 0 if not size else -4 if size < 8 else -1 if size < 20 or size > 200 else 1 if size < 70 else 5
    return n, [float(v) for v in re.findall(r"\d+(?:\.\d+)?", model)][:1]


def private_host(url: str) -> bool:
    h = urlsplit(url).hostname or ""
    if h == "localhost" or h.endswith((".local", ".lan")):
        return True
    try:
        return not ipaddress.ip_address(h).is_global
    except ValueError:
        return False


class Router:
    def __init__(self, db, keys: KeyStore, *, ollama_url: str = "http://127.0.0.1:11434", transport: httpx.AsyncBaseTransport | None = None):
        self.db, self.keys = db, keys
        self.http = httpx.AsyncClient(transport=transport, follow_redirects=False)
        self.ollama = Ollama(self.http, ollama_url)
        self._adapters: dict[str, object] = {}
        self._gpu = asyncio.Lock()
        self.used_local: set[str] = set()
        self.last_local = 0.0
        self.stands: dict[tuple[str, str], tuple[str, float]] = {}  # a model that does not answer: the one of the same service that takes its place, and since when that is known
        self.gone: dict[tuple[str, str], float] = {}  # models a service turned out not to offer, and when

    # ---- providers
    def info(self) -> list[dict]:
        limits, today = self.db.get("limits", {}), self.used_today()
        rows = [{"id": LOCAL, "label": "This computer", "local": True, "ready": True, "used": today.get(LOCAL, 0)}]
        for pid, (label, _, key_url, terms) in PROVIDERS.items():
            rows.append({"id": pid, "label": label, "local": False, "ready": self.keys.get(pid) is not None, "hint": self.keys.hint(pid),
                         "key_url": key_url, "terms_url": terms, "limit": limits.get(pid), "used": today.get(pid, 0)})
        for c in self.db.all("SELECT * FROM custom_providers ORDER BY label"):
            rows.append({"id": c["id"], "label": c["label"], "local": private_host(c["base_url"]), "custom": True, "ready": True,
                         "base_url": c["base_url"], "hint": self.keys.hint(c["id"]), "limit": limits.get(c["id"]), "used": today.get(c["id"], 0)})
        return rows

    def add_custom(self, label: str, base_url: str) -> str:
        u, label = urlsplit(base_url.strip()), label.strip()[:40]
        if u.scheme not in ("http", "https") or not u.hostname or not label or u.username:
            raise ValueError("Enter a name and a web address such as http://localhost:1234/v1")
        if u.scheme == "http" and not private_host(base_url):
            raise ValueError("Use https for services on the internet, so your key can't be read on the way.")
        pid = "custom-" + (re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or "server")
        self.db.run("INSERT INTO custom_providers VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET label=excluded.label, base_url=excluded.base_url",
                    pid, label, base_url.strip().rstrip("/"))
        self.forget(pid)
        return pid

    def forget(self, pid: str) -> None:
        self._adapters.pop(pid, None)
        self.gone = {c: t for c, t in self.gone.items() if c[0] != pid}

    def label(self, pid: str) -> str:
        return next((p["label"] for p in self.info() if p["id"] == pid), pid)

    def is_local(self, pid: str) -> bool:
        return next((p["local"] for p in self.info() if p["id"] == pid), False)

    def adapter(self, pid: str):
        if pid == LOCAL:
            return self.ollama
        if pid not in self._adapters:
            key = self.keys.get(pid)
            if pid in PROVIDERS:
                label, base = PROVIDERS[pid][:2]
                if not key:
                    raise ModelError("auth", f"There is no API key for {label}. Add one in Settings.")
                self._adapters[pid] = Anthropic(self.http, base, key) if pid == "anthropic" else OpenAICompat(self.http, pid, label, base, key)
            else:
                c = self.db.one("SELECT * FROM custom_providers WHERE id=?", pid)
                if not c:
                    raise ModelError("setup", "That model service was removed. Choose another one in Settings.")
                self._adapters[pid] = OpenAICompat(self.http, pid, c["label"], c["base_url"], key)
        return self._adapters[pid]

    async def models(self, pid: str) -> list[str]:
        names = await self.adapter(pid).models()
        return [m for m in names if not NOT_CHAT.search(m)] or names

    async def quicker(self, pid: str) -> str:
        """Puts a quicker model in place of the slow one, where the user had chosen this service. Reading screenshots keeps its model: not every model can see."""
        slow = self.choice("browse")[1] if self.choice("browse")[0] == pid else self.choice("chat")[1]
        new = await self.suggest(pid, slow)
        self.db.set("jobs", {j: {**c, "model": new} if j != "vision" and c["provider"] == pid and c["model"] == slow else c for j, c in (self.db.get("jobs", {}) or {}).items()})
        self.db.set("backup", [{**b, "model": new} if b["provider"] == pid and b["model"] == slow else b for b in self.db.get("backup", []) or []])
        return new

    async def suggest(self, pid: str, but: str = "") -> str:
        """A model of this service that really answers, in the form Errand needs. but: the one that was too slow. The names alone don't tell: some are listed but switched off, or very slow."""
        names = [m for m in await self.models(pid) if m != but]
        used = [c["model"] for c in [*(self.db.get("jobs", {}) or {}).values(), *(self.db.get("backup", []) or [])] if c["provider"] == pid]
        ranked = sorted(names, key=lambda m: (*fitness(m)[:1], m in used, fitness(m)), reverse=True)[:6]
        if self.is_local(pid) and ranked:  # your own server: trying them would load them all into memory
            return ranked[0]
        ask = [{"role": "user", "content": 'What is the capital of Japan? Answer only with JSON such as {"city": "Paris"}'}]
        schema = {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}

        async def answers(m: str):
            try:
                rep = await asyncio.wait_for(self.adapter(pid).chat(m, ask, schema=schema, max_tokens=300), 12)
                self._count(pid, rep)
                return "tokyo" in str(extract_json(rep.text).get("city", "")).lower()
            except (ModelError, ValueError, TimeoutError) as e:
                return e
        asked, got = {asyncio.create_task(answers(m)): m for m in ranked}, []
        left, good, end = set(asked), set(), None
        try:
            while left and (end is None or time.monotonic() < end):  # all at once. When one has answered, the better ones get three more seconds: a slow model is no use
                done, left = await asyncio.wait(left, timeout=None if end is None else end - time.monotonic(), return_when=asyncio.FIRST_COMPLETED)
                got += [t.result() for t in done]
                good |= {asked[t] for t in done if t.result() is True}
                end = end or (time.monotonic() + 3 if good else None)
                if good and min(map(ranked.index, good)) < min((ranked.index(asked[t]) for t in left), default=99):
                    break
        finally:
            for t in asked:
                t.cancel()
        if good:
            return min(good, key=ranked.index)
        for e in got:
            if isinstance(e, ModelError) and e.kind in ("auth", "limit", "rate", "network"):
                raise ModelError(e.kind, self.keys.redact(str(e)))
        raise ModelError("missing", f"None of the models I tried at {self.label(pid)} answered in time. Choose one from the list yourself, or try again later.")

    async def stand_in(self, pid: str, model: str, pictures: bool = False) -> str:
        """The model of the same service that answers while this one does not. "Hi" once took 43 seconds, although a sister model with the same key answered in half a second."""
        key, book = (pid, model), self.db.get("stand_ins", {}) or {}
        name, at = self.stands.get(key, (book.get(f"{pid}/{model}", ""), 0))
        if not name and time.time() - at > 600:
            try:
                name = await asyncio.wait_for(self.suggest(pid, model), 15)
            except Exception:  # it only helps: without one, everything goes on as before
                name = ""
            self.stands[key] = name, time.time()
            if name:
                self.db.set("stand_ins", {**book, f"{pid}/{model}": name})
        elif name:
            self.stands[key] = name, at or time.time()
        return name if not pictures or SEES.search(name) else ""

    async def test(self, pid: str, model: str) -> Reply:
        rep = await self.adapter(pid).chat(model, [{"role": "user", "content": "Reply with the single word: ready"}], max_tokens=20)
        self._count(pid, rep)
        self.gone.pop((pid, model), None)
        return rep

    # ---- limits and usage
    def used_today(self) -> dict[str, int]:
        return {r["provider"]: r["n"] for r in self.db.all("SELECT provider, SUM(input+output) n FROM usage WHERE day=? GROUP BY provider",
                                                          time.strftime("%Y-%m-%d"))}

    def _count(self, pid: str, r: Reply) -> None:
        self.db.run("INSERT INTO usage VALUES(?,?,?,1,?,?,?) ON CONFLICT(day,provider,model) DO UPDATE SET calls=calls+1, input=input+excluded.input,"
                    " output=output+excluded.output, cost=cost+excluded.cost", time.strftime("%Y-%m-%d"), pid, r.model, r.input, r.output, r.cost or 0)

    def choice(self, job: str) -> tuple[str, str]:
        c = (self.db.get("jobs", {}) or {}).get(job) or {}
        return c.get("provider", LOCAL), c.get("model") or self.db.get("local_model", DEFAULT_MODEL)

    def cloud_backup(self) -> tuple[str, str] | None:
        """The model that may take over local work, if the user allowed that."""
        if not self.db.get("cloud_fallback", False):
            return None
        return next(((b["provider"], b["model"]) for b in self.db.get("backup", []) or [] if not self.is_local(b["provider"])), None)

    def _order(self, job: str, prefer: tuple[str, str] | None = None) -> list[tuple[str, str]]:
        first = self.choice(job)
        allow_cloud = self.db.get("cloud_fallback", False) or not self.is_local(first[0])
        out = list(dict.fromkeys([c for c in (prefer, first) if c]))
        for b in self.db.get("backup", []) or []:
            c = (b["provider"], b["model"])
            if c not in out and (allow_cloud or self.is_local(c[0])):
                out.append(c)
        if self._spare(out):
            out.append((LOCAL, self.db.get("local_model", DEFAULT_MODEL)))
        return out

    def _spare(self, order: list[tuple[str, str]]) -> bool:
        """When every cloud model fails or stalls, this computer steps in. That sends nothing anywhere, so nobody has to allow it."""
        return self.db.get("local_last", True) and all(pid != LOCAL for pid, _ in order)

    def _prepare(self, messages: list[dict], local: bool) -> list[dict]:
        """Drops text marked private before it can reach a cloud model, then joins the leading system messages."""
        if not local and self.db.get("keep_private_local", True):
            messages = [{**m, "content": m["instead"]} if "instead" in m else m for m in messages if "instead" in m or not m.get("private")]
        messages = [{**m, "content": re.sub("[\ud800-\udfff]", "", m["content"])} if isinstance(m.get("content"), str) else m for m in messages]  # half an emoji would stop the whole request
        sys_text = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        rest = [{k: v for k, v in m.items() if k not in ("private", "instead")} for m in messages if m["role"] != "system"]
        return ([{"role": "system", "content": sys_text}] if sys_text else []) + rest

    def at_home(self) -> tuple[str, str]:
        return LOCAL, self.db.get("local_model", DEFAULT_MODEL) or DEFAULT_MODEL

    # ---- calls
    async def call(self, job: str, messages: list[dict], *, on_status=None, prefer: tuple[str, str] | None = None, stay: bool = False, **kw) -> Reply:
        """stay: what is sent must not leave this computer when the chosen model runs here, even if a cloud model may step in for other work."""
        last: ModelError | None = None
        said = 0
        if on_text := kw.get("on_text"):
            async def counting(t: str) -> None:
                nonlocal said
                said += len(t)
                await on_text(t)
            kw = {**kw, "on_text": counting}
        order = self._order(job, prefer)
        if stay and self.is_local(order[0][0]):
            order = [c for c in order if self.is_local(c[0])]
        spare = order[-1] if order[-1][0] == LOCAL and len(order) > 1 and order[-1] not in [self.choice(job), *((b["provider"], b["model"]) for b in self.db.get("backup", []) or [])] else None
        pictures = any(m.get("images") for m in messages)
        order = list(dict.fromkeys(x for c in order if (x := c if time.time() - self.gone.get(c, 0) > 3600 else (c[0], s[0]) if (s := self.stands.get(c)) and s[0] and time.time() - self.gone.get((c[0], s[0]), 0) > 3600
                                                        and (not pictures or SEES.search(s[0])) else None))) or order  # no need to ask again at every step
        for i, (pid, model) in enumerate(order):
            local = self.is_local(pid)
            try:
                limit = self.db.get("limits", {}).get(pid)
                if limit is not None and self.used_today().get(pid, 0) >= limit:
                    raise ModelError("limit", f"{self.label(pid)} has reached the daily limit you set ({limit:,} tokens).")
                rep = await self._once(pid, model, self._prepare(messages, local), on_status, kw, 6 if i + 1 < len(order) else None)
            except ModelError as e:
                if last is None or (pid, model) != spare:  # why the chosen model failed matters more than that there is no local one
                    last = ModelError(e.kind, self.keys.redact(str(e)).replace("this model", model, 1))
                if e.kind == "missing" and not local:
                    self.gone[pid, model] = time.time()
                elif e.kind == "slow":
                    self.gone[pid, model] = time.time() - 3000  # try it again in ten minutes
                if said and e.kind in ("rate", "network", "server"):  # half an answer is on the screen: starting again would repeat it
                    raise ModelError(e.kind, f"{last} The answer broke off in the middle. Send your message again.") from None
                if e.kind not in ModelError.BACKUP:
                    raise last from None
                if on_status and i + 1 < len(order):
                    await on_status(f"{model} is not available right now. Using {order[i + 1][1]} ({self.label(order[i + 1][0])}).")
                continue
            rep.provider = pid
            self._count(pid, rep)
            return rep
        raise last or ModelError("setup", "No model is set up for this job.")

    async def alone(self, pid: str, model: str, messages: list[dict], **kw) -> Reply:
        """This model and no other, also if it takes long."""
        limit = self.db.get("limits", {}).get(pid)
        if limit is not None and self.used_today().get(pid, 0) >= limit:
            raise ModelError("limit", f"{self.label(pid)} has reached the daily limit you set ({limit:,} tokens).")
        rep = await self._once(pid, model, self._prepare(messages, self.is_local(pid)), None, kw, None)
        rep.provider = pid
        self._count(pid, rep)
        return rep

    async def own_writer(self, but: str = "") -> str:
        """An installed model that writes Indian languages without a mistake, if the graphics card is free for it. It is private, and does not wait in the queue of a service."""
        size = lambda m: float(x[1]) if (x := re.search(r"(\d+(?:\.\d+)?)b\b", m, re.I)) else 0
        try:
            names = [m for m in await self.models(LOCAL) if re.search(r"gemma-?[3-9]", m, re.I) and 4 <= size(m) <= 14 and m != but]
            return max(names, key=size) if names and not gpu.low_memory() and await gpu.wait_until_free(self.ollama, max(names, key=size), None, 0.1) else ""
        except (ModelError, httpx.HTTPError):
            return ""

    async def writers(self, pid: str, but: str) -> list[str]:
        """The two models of this service that most likely write Indian languages well."""
        names = [m for m in await self.models(pid) if m != but and not re.search(r"(?<![\w.])[1-7](?:\.\d)?b\b|code|laguna|vision|guard|safety", m, re.I)]
        rank = lambda m: next((i for i, x in enumerate(WRITES) if x in m.lower()), 99)
        return sorted((m for m in names if rank(m) < 99), key=rank)[:2]

    async def _once(self, pid, model, messages, on_status, kw, patience) -> Reply:
        ad = self.adapter(pid)
        if pid == LOCAL:
            async with self._gpu:
                if self.db.get("gpu_wait", True) and not await gpu.wait_until_free(self.ollama, model, on_status, patience):
                    raise ModelError("busy", "Another program is using the graphics card.")
                self.used_local.add(model)
                said = 0
                if on_text := kw.get("on_text"):
                    async def counting(t: str) -> None:
                        nonlocal said
                        said += len(t)
                        await on_text(t)
                    kw = {**kw, "on_text": counting}
                try:
                    for wait in (3, 8, 12, None):  # Ollama starts a model again by itself after it was stopped, which takes a moment
                        try:
                            return await ad.chat(model, messages, **kw)
                        except ModelError as e:
                            if e.kind not in ("network", "server"):
                                raise
                            if wait is None or said:  # half an answer is already on the screen, so do not start it twice
                                raise ModelError(e.kind, "The local model stopped" + (" because this computer is low on memory. Close some programs or browser tabs, then try again."
                                                 if gpu.low_memory() else f" and did not come back. Check that Ollama is running, then try again. ({e})")) from e
                            if on_status:
                                await on_status("The local model stopped for a moment. Starting it again…")
                            await asyncio.sleep(wait)
                finally:
                    self.last_local = time.time()
        said = 0
        tell = kw.get("on_text")

        sister = ""

        async def other(heard) -> Reply:
            """The second request goes to another model of the same service, if one answers."""
            nonlocal sister
            sister = await self.stand_in(pid, model, any(m.get("images") for m in messages)) if patience else ""
            return await ad.chat(sister or model, messages, **{**kw, "on_text": heard})

        def ask(first: asyncio.Future, again: bool = False):
            """One request. Only the one that begins first is heard."""
            me = object()

            async def heard(t: str) -> None:
                nonlocal said
                if not first.done():
                    first.set_result(me)
                if first.result() is me:
                    said += len(t)
                    if tell and t:
                        await tell(t)
            return me, other(heard) if again else ad.chat(model, messages, **{**kw, "on_text": heard})
        for wait in (2, 6, None):
            try:
                rep, second = await self._in_time(ask, STALL if patience else None, self.label(pid))
                if second and sister:
                    self.gone[pid, model] = time.time() - 3000
                    if on_status:
                        await on_status(f"{model} does not answer right now. {sister} of the same service does.")
                return rep
            except ModelError as e:
                if wait is None or said or e.kind not in ("rate", "network", "server"):
                    raise
                await asyncio.sleep(wait)

    @staticmethod
    async def _in_time(ask, limit: float | None, label: str) -> tuple[Reply, bool]:
        """Waits for an answer. A request that has not begun after a few seconds is stuck in a queue of the service, so it is sent once more, and the one that begins first counts (40 seconds for one step of a search, while others took one). Gives up after the limit."""
        first, began = asyncio.get_running_loop().create_future(), time.monotonic()
        me, answer = ask(first)
        works, again_sent, original = {asyncio.ensure_future(answer): me}, False, me
        try:
            while True:
                for w in [w for w in works if w.done() and (w.cancelled() or w.exception()) and len(works) > 1 and not (first.done() and first.result() is works[w])]:
                    works.pop(w)  # the other one may still answer
                if first.done():
                    return await next(w for w, one in works.items() if one is first.result()), first.result() is not original
                if done := [w for w in works if w.done()]:
                    return done[0].result(), works[done[0]] is not original
                past = time.monotonic() - began
                if limit and past >= limit:
                    raise ModelError("slow", f"{label} is very slow right now: no answer after {limit:.0f} seconds. Try again later, or choose another model in Settings.")
                left = [x - past for x in (limit, None if again_sent else AGAIN) if x]
                await asyncio.wait({*works, first}, timeout=max(min(left), 0) if left else None, return_when=asyncio.FIRST_COMPLETED)
                if not again_sent and not first.done() and not any(w.done() for w in works) and time.monotonic() - began >= AGAIN:
                    again_sent = True
                    me, answer = ask(first, True)
                    works[asyncio.ensure_future(answer)] = me
        finally:
            for w in works:
                w.cancel()
            first.cancel()

    async def structured(self, job: str, messages: list[dict], schema: dict, **kw) -> tuple[dict, Reply]:
        """An answer that always fits the schema: forced by the model server where possible, then checked here, with one repair try."""
        hint = "Answer with one JSON object that fits this schema, and nothing else:\n" + json.dumps(schema, separators=(",", ":"))
        msgs = list(messages)
        if any(pid != LOCAL for pid, _ in self._order(job, kw.get("prefer"))):
            msgs = [{"role": "system", "content": hint}, *msgs]
        for attempt in range(3):
            rep = await self.call(job, msgs, schema=schema, **kw)
            try:
                v = extract_json(rep.text)
                check(v, schema)
                if not attempt and isinstance(a := v.get("answer"), str) and a.strip() and not re.search(r"\w", a):
                    raise ValueError("answer holds no words")
                return v, rep
            except ValueError as e:
                if attempt == 1 and rep.provider == LOCAL and not kw.get("stay") and (cloud := self.cloud_backup()):
                    kw["prefer"] = cloud
                elif attempt:
                    raise ModelError("format", f"{rep.model} could not answer in the needed format. Choose another model in Settings.") from e
                msgs = [*msgs, {"role": "assistant", "content": rep.text[:1500] or "(empty)"},
                        {"role": "user", "content": f"That did not fit the format: {e}. {hint}"}]
        raise AssertionError("unreachable")

    async def free_gpu(self) -> list[str]:
        """Unloads only the models Errand itself loaded."""
        gone = []
        for m in await self.ollama.loaded():
            if m["name"] in self.used_local:
                await self.ollama.unload(m["name"])
                gone.append(m["name"])
        self.used_local.clear()
        return gone

    async def close(self) -> None:
        await self.http.aclose()
