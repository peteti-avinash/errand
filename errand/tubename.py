"""Is a YouTube name free? A model said that it cannot know. The page youtube.com/@name says it at once."""
import re

import httpx

_N = r"[\"“'@]*(?P<n>[\w.\-]{3,30}(?:\s[\w.\-]{2,20}){0,2}?)[\"”']*"
_WAYS = [re.compile(rx, re.I) for rx in (
    rf"^\W*(?:is|check if|see if|check whether)\s+(?:the\s+)?(?:youtube|yt)\s+(?:channel\s+)?(?:name|handle|username|channel)\s+(?:called\s+)?{_N}\s+(?:is\s+)?(?:already\s+)?(?:taken|available|free|used|in use)\W*$",
    rf"^\W*(?:is|check if|see if|check whether)\s+(?:the\s+)?(?:name\s+|handle\s+)?{_N}\s+(?:is\s+)?(?:already\s+)?(?:taken|available|free|used|in use)\s+(?:on|as an?|for an?|in)\s+(?:youtube|yt)(?:\s+(?:channel\s*)?(?:name|handle|channel)?)?\W*$")]


def read(text: str) -> str:
    """The name that is asked about, as YouTube writes it after the @."""
    m = next((m for rx in _WAYS if (m := rx.match(" ".join(text.split())))), None)
    if not m or m.re is _WAYS[1] and not re.search(r"@|\btaken\b|\bin use\b|\b(?:name|handle)\b", text, re.I):
        return ""  # "is Sholay available on YouTube" is about a film
    return re.sub(r"\s+", "", m["n"]).strip(".-")


async def answer(name: str, transport=None) -> str:
    url = f"https://www.youtube.com/@{name}"
    async with httpx.AsyncClient(transport=transport, follow_redirects=True, timeout=10, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}) as h:
        r = await h.get(url)
    if r.status_code == 404:
        return f"**@{name}** looks free: there is nothing at youtube.com/@{name}. YouTube has the last word when you choose it, because names of closed channels stay blocked for a while."
    title = re.search(r"<title>(.*?)(?: - YouTube)?</title>", r.text, re.S)
    if r.status_code != 200 or not title or not title[1].strip() or title[1].strip().lower() == "youtube":
        return ""
    return f"**@{name}** is taken: it belongs to the channel “{title[1].strip()}” ([see it]({url})). Tell me another one, or ask for name ideas."
