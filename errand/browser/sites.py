"""Which web addresses the agent may reach."""
import asyncio
import ipaddress
import re
import socket
import time
from urllib.parse import urlsplit

import tldextract

_psl = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)
ENGINES = {"Google": "https://www.google.com/search?q=%s", "DuckDuckGo": "https://duckduckgo.com/?q=%s", "Bing": "https://www.bing.com/search?q=%s", "Brave Search": "https://search.brave.com/search?q=%s",
           "Yahoo": "https://search.yahoo.com/search?p=%s"}
SEARCH = {"duckduckgo.com", "www.duckduckgo.com", "html.duckduckgo.com", "lite.duckduckgo.com", "bing.com", "www.bing.com", "search.brave.com",
          "www.ecosia.org", "www.startpage.com", "search.yahoo.com", "kagi.com"}


def host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def site_of(url_or_host: str) -> str:
    """The registrable name: shop.example.co.in -> example.co.in"""
    h = host_of(url_or_host) if "//" in url_or_host else url_or_host.lower().rstrip(".")
    try:
        ipaddress.ip_address(h)
        return h
    except ValueError:
        pass
    r = _psl(h)
    return f"{r.domain}.{r.suffix}" if r.domain and r.suffix else ".".join(h.split(".")[-2:])


def is_search(url: str) -> bool:
    """A search engine's own pages. Google's other services (mail, documents) show other people's text, so they don't count."""
    h = host_of(url)
    return h in SEARCH or (re.fullmatch(r"(www\.)?google\.[a-z]{2,3}(\.[a-z]{2})?", h) is not None
                           and urlsplit(url).path in ("", "/", "/search", "/url", "/webhp"))


def named(site: str, said: str) -> bool:
    """Did the user name this site: "amazon.in", or just "amazon"?"""
    said = said.lower()
    label = site.split(".")[0]
    return site in said or (len(label) > 2 and re.search(rf"(?<![a-z0-9]){re.escape(label)}(?![a-z0-9])", said) is not None)


class Reach:
    """Blocks this computer, the home network and anything that isn't a normal web page."""

    def __init__(self, test_hosts: set[str] | None = None):
        self.test_hosts = test_hosts or set()
        self._seen: dict[str, tuple[float, str | None]] = {}

    async def blocked(self, url: str) -> str | None:
        u = urlsplit(url)
        if u.scheme in ("about", "data", "blob"):
            return None
        if u.scheme not in ("http", "https", "ws", "wss"):
            return f"{u.scheme or 'unknown'} addresses are blocked"
        h = (u.hostname or "").lower().rstrip(".")
        if h in self.test_hosts:
            return None
        if not h or h == "localhost" or h.endswith((".localhost", ".local", ".lan", ".internal", ".home.arpa")):
            return "addresses on this computer or home network are blocked"
        t, why = self._seen.get(h, (0.0, None))
        if time.time() - t < 300:
            return why
        try:
            ips = {ipaddress.ip_address(h.strip("[]"))}
        except ValueError:
            try:
                rows = await asyncio.get_running_loop().getaddrinfo(h, None, type=socket.SOCK_STREAM)
                ips = {ipaddress.ip_address(r[4][0].split("%")[0]) for r in rows}
            except OSError:
                return None  # Chrome will show its own "site not found" page
        why = None if all(i.is_global for i in ips) else "addresses on this computer or home network are blocked"
        self._seen[h] = (time.time(), why)
        return why


# A second net under Reach: Chrome itself can't find these names, whatever kind of request asks for them.
RESOLVER = [f"MAP {p} ~NOTFOUND" for p in ("localhost", "*.localhost", "*.local", "*.lan", "*.internal", "*.home.arpa", "0.0.0.0", "::1", "127.*", "10.*",
                                         "192.168.*", "169.254.*", *(f"172.{n}.*" for n in range(16, 32)))]
