""""Is WhatsApp down, or is it only me?": asked at the website itself and, where there is one, at the company's own page about outages."""
import asyncio
import re
import socket
import time

import httpx

from .browser.session import online
from .browser.sites import Reach

# name: (address, the company's own page about outages, if programs can read it)
_KNOWN = {"whatsapp": ("web.whatsapp.com", ""), "instagram": ("www.instagram.com", ""), "facebook": ("www.facebook.com", ""), "messenger": ("www.messenger.com", ""), "telegram": ("web.telegram.org", ""), "snapchat": ("www.snapchat.com", ""),
          "youtube": ("www.youtube.com", ""), "google": ("www.google.com", ""), "gmail": ("mail.google.com", ""), "google pay": ("pay.google.com", ""), "gemini": ("gemini.google.com", ""), "twitter": ("x.com", ""), "linkedin": ("www.linkedin.com", ""),
          "chatgpt": ("chatgpt.com", "status.openai.com"), "openai": ("openai.com", "status.openai.com"), "claude": ("claude.ai", "status.claude.com"), "github": ("github.com", "www.githubstatus.com"),
          "discord": ("discord.com", "discordstatus.com"), "zoom": ("zoom.us", "www.zoomstatus.com"), "reddit": ("www.reddit.com", "www.redditstatus.com"), "cloudflare": ("www.cloudflare.com", "www.cloudflarestatus.com"),
          "netflix": ("www.netflix.com", ""), "spotify": ("open.spotify.com", ""), "hotstar": ("www.hotstar.com", ""), "prime video": ("www.primevideo.com", ""), "amazon": ("www.amazon.in", ""), "flipkart": ("www.flipkart.com", ""),
          "swiggy": ("www.swiggy.com", ""), "zomato": ("www.zomato.com", ""), "uber": ("www.uber.com", ""), "ola": ("www.olacabs.com", ""), "paytm": ("paytm.com", ""), "phonepe": ("www.phonepe.com", ""), "irctc": ("www.irctc.co.in", ""),
          "jio": ("www.jio.com", ""), "airtel": ("www.airtel.in", ""), "microsoft teams": ("teams.microsoft.com", ""), "outlook": ("outlook.live.com", ""), "wikipedia": ("www.wikipedia.org", ""), "canva": ("www.canva.com", ""), "notion": ("www.notion.so", ""),
          "digilocker": ("www.digilocker.gov.in", ""), "nvidia": ("build.nvidia.com", "")}
_SPELT = {"whats app": "whatsapp", "watsapp": "whatsapp", "whatsap": "whatsapp", "insta": "instagram", "ig": "instagram", "fb": "facebook", "yt": "youtube", "you tube": "youtube", "gpay": "google pay", "chat gpt": "chatgpt", "gpt": "chatgpt",
          "teams": "microsoft teams", "jiohotstar": "hotstar", "jio hotstar": "hotstar", "phone pe": "phonepe", "phonepay": "phonepe", "prime": "prime video", "git hub": "github"}
_NAMED = {"whatsapp": "WhatsApp", "youtube": "YouTube", "chatgpt": "ChatGPT", "openai": "OpenAI", "github": "GitHub", "linkedin": "LinkedIn", "phonepe": "PhonePe", "irctc": "IRCTC", "nvidia": "NVIDIA", "google pay": "Google Pay", "microsoft teams": "Microsoft Teams", "digilocker": "DigiLocker", "prime video": "Prime Video"}
_WHAT = rf"({'|'.join(sorted(map(re.escape, (*_KNOWN, *_SPELT)), key=len, reverse=True))}|(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{{2,}})(?:\.com)?/?"
_STATE = r"(?:down|not (?:working|opening|loading|responding)|offline|having (?:an? )?(?:issues?|problems?|outage)|working|up|broken)"
_ONLY = r"(?:\s*,?\s*(?:right now|now|today|currently|again|or (?:is it )?(?:only|just) (?:for )?(?:me|my \w+)|for (?:everyone|others|all|me)(?: or (?:only|just) (?:for )?me)?|for anyone else|in india|server|servers))*"
_ASKS = re.compile(rf"^\W*(?:(?:hey|hi|ok|so|please|check if|can you check if|do you know if|why)\W+)*(?:(?:is|are|r)\s+(?:the\s+)?{_WHAT}(?:'s)?(?:\s+(?:website|site|app|servers?))?\s+{_STATE}|{_WHAT}(?:\s+(?:website|site|app|servers?))?\s*(?:is|are|s|'s)?\s+(?:down|not (?:working|opening|loading|responding)|offline)){_ONLY}\W*$", re.I)


def read(text: str) -> dict | None:
    """What is asked about: its name, its address and its own page about outages."""
    if len(text) > 120 or not (m := _ASKS.match(text)):
        return None
    what = (m[1] or m[2]).casefold()
    what = _SPELT.get(what, what)
    if what in _KNOWN:
        return {"name": _NAMED.get(what, what.capitalize()), "host": _KNOWN[what][0], "own": _KNOWN[what][1]}
    host = re.sub(r"^https?://", "", what)
    return {"name": host, "host": host, "own": ""}


async def at_door(host: str) -> str:
    """Is there a computer at that address that takes calls? "open", "shut", or "nowhere" if nobody knows the address."""
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(host, 443), 5)
        w.close()
        return "open"
    except socket.gaierror:
        return "nowhere"
    except (OSError, TimeoutError):
        return "shut"


async def answer(q: dict, transport=None, net=online, knock=at_door) -> str:
    """Empty if that address may not be asked, such as one inside the home network."""
    if not transport and await Reach(set()).blocked(f"https://{q['host']}/"):
        return ""

    async def site() -> tuple[int, float]:
        t = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=8, transport=transport, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (compatible; errand/1.0)"}) as c, c.stream("GET", f"https://{q['host']}/") as r:
                return r.status_code, time.monotonic() - t
        except httpx.HTTPError:
            return 0, time.monotonic() - t

    async def own() -> tuple[str, str]:
        if not q["own"]:
            return "", ""
        try:
            async with httpx.AsyncClient(timeout=6, transport=transport, follow_redirects=True) as c:
                s = (await c.get(f"https://{q['own']}/api/v2/status.json")).json()["status"]
                return str(s["indicator"]), str(s["description"])[:120]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return "", ""
    (code, took), (sign, words), up = await asyncio.gather(site(), own(), net())
    name, page = q["name"], f"own page about outages](https://{q['own']})"
    if not code and not up:
        return "Your own internet connection does not work right now, so nothing opens, not only that. Check the Wi-Fi or the router first."
    if sign and sign != "none":
        return f"**{name} has a problem.** [Its {page} says: “{words}”. The website itself {'still answers' if 0 < code < 500 else 'does not answer'} from your computer."
    if code >= 500:
        return f"**{name} seems to be down**, not only for you: its website answers with an error of its own ({code})."
    if not code:
        door = await knock(q["host"])
        if door == "nowhere":
            return f"There is no website at {q['host']}. Check how it is spelled."
        if door == "open":  # a railway website, for example, talks to browsers only
            return f"I can't tell. The computer behind **{name}** can be reached, but it did not answer my quick check, and some websites refuse programs. Open {q['host']} to see whether it works."
        return f"**{name} does not answer** from your computer, though your internet works. It is probably down for others too, or your network blocks it. To tell which, try it with mobile data."
    return (f"**{name} is up**: its website answered your computer in {max(took, .1):.1f} seconds" + (f", and [its {page} says “{words}”" if words else "") + ". So it is not down for everyone. "
            "If only the app fails: close it and open it again, switch between Wi-Fi and mobile data, then update it. One part of it can still have a problem that the website does not show.")
