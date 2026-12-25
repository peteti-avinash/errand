""""What about battery", "the cheapest of them", "ok which one will you choose", after a shortlist from shops: answered from the figures that the shops printed.
A new search took half a minute, came back with other phones, and forgot the list."""
import re

_FIGURE = {"battery": (r"(\d{4,5}) ?mAh", "mAh"), "ram": (r"(\d+) ?GB(?= ?(?:RAM|\+))", "GB RAM"), "storage": (r"(\d+) ?GB(?= ?(?:ROM|storage|SSD|\)))", "GB"), "power": (r"(\d{3,4}) ?W(?:atts?)?\b", "W")}
_WISH = {"battery": r"battery(?: life| backup| size| capacity)?|mah|charge", "ram": r"ram|memory", "storage": r"storage|space|rom", "power": r"power(?:ful)?|watts?|motor",
         "price": r"price|cheap(?:est|er)?|cost|low(?:est)? price|least expensive|budget", "stars": r"ratings?|rated|reviews?|stars|liked"}
_FILL = re.compile(r"\b(?:ok(?:ay)?|and|so|then|what|how|about|which|one|ones|phone|laptop|of|them|these|those|the|has|have|is|are|with|in|on|for|terms|best|better|biggest|largest|highest|most|more|good|longest|strongest|big|compare|sort|by|rank|matters?|to|me|my|i|want|need|"
                   r"now|please|among|from|list|lowest|least|it|its|a|wise|says?|show|me|does|do|go|going|based|only|first|important|care)\b|[^\w]+", re.I)
_CHOOSE = re.compile(r"^\W*(?:(?:ok(?:ay)?|so|then|and|now|but)\W+)*(?:which|what)(?:\s+(?:one|phone|laptop|of (?:them|these|those)))?\s+(?:(?:would|will|should|do|can)\s+)?(?:you|u|i|we)?\s*(?:would|will|should)?\s*(?:choose|pick|buy|recommend|suggest|go for|take|get|prefer)\b.{0,12}$", re.I)


def figures(text: str) -> dict:
    """What the shop prints about one product. A list cuts long descriptions off, so a figure can be missing."""
    out = {}
    for k, (rx, _) in _FIGURE.items():
        if m := next((m for m in re.finditer(rx, text, re.I) if not re.search(r"(?:up ?to|expandable)\W*$", text[:m.start()], re.I)), None):
            out[k] = int(m[1])
    return out


def wish(text: str) -> str:
    """"What about battery" gives "battery", "ok which one will you choose" gives "choose", and anything else nothing."""
    if len(text.split()) > 12 or re.match(r"^\W*what(?:['’]?s| is)\s+(?:an? )?\w+\W*$", text, re.I):  # "what is ram"
        return ""
    if _CHOOSE.match(text):
        return "choose"
    hits = [k for k, rx in _WISH.items() if re.search(rf"\b(?:{rx})\b", text, re.I)]
    return hits[0] if len(hits) == 1 and not _FILL.sub("", re.sub(rf"\b(?:{_WISH[hits[0]]})\b", " ", text, flags=re.I)) else ""


def offers(rows: list[dict]) -> str:
    """What can be asked about these: a mixer has no battery."""
    return ", ".join([*(k if k != "ram" else "RAM" for k in _FIGURE if sum(bool(x["fig"].get(k)) for x in rows) > 1), "ratings"]) + " or price"


def line(x: dict) -> str:
    return f"**{x['name']}**: {x['price']} on {x['site']}{', ' + x['also'] if x.get('also') else ''} · {f"{x['stars']:.1f} stars from {x['many']:,} buyers" if x['many'] else 'no ratings yet'}{' · ' + x['has'] if x.get('has') else ''}"


def _sorted(rows: list[dict], k: str) -> list[dict]:
    if k == "everyday":  # the list is in this order already
        return rows
    if k == "value":  # what is inside, against the price
        return sorted(rows, key=lambda x: -x.get("power", 0) / x["cost"] ** .8 if x["cost"] else 0)
    if k in ("price", "stars"):
        return sorted(rows, key=lambda x: (x["cost"], -x["score"])) if k == "price" else sorted(rows, key=lambda x: -x["score"])
    return sorted((x for x in rows if x["fig"].get(k)), key=lambda x: (-x["fig"][k], -x["score"]))


def again(text: str, last: dict) -> tuple[str, dict] | None:
    """last: {rows, by}. What is said, and what to remember: the wish and the order of the names."""
    k, rows = wish(text), last["rows"]
    if not k:
        return None
    if k == "choose":
        by = last.get("by") or "stars"
        order = _sorted(rows, by)
        x = order[0]
        why = {"stars": "buyers rate it best", "price": "it costs least", "value": "it has the most inside for its price", "everyday": "its processor, memory, storage and buyers' stars together are the best of the list"}.get(by) or f"it has the most {'battery' if by == 'battery' else by} of them ({x['fig'].get(by)} {_FIGURE[by][1]})"
        other = next((o for o in _sorted(rows, "stars") if o["name"] != x["name"]), None)
        liked = lambda o: f"{o['stars']:.1f} stars from {o['many']:,} buyers" if o["many"] else "no ratings yet"
        own = next((r for r in rows if last.get("asked") and r["name"] == last["asked"][1] and r["name"] != x["name"]), None)  # the list was filled up with others
        other = None if own else other
        return (f"I would take the **{x['name']}** at {x['price']} on {x['site']}: {why}{f' ({x["inside"]})' if by in ('value', 'everyday') and x.get('inside') else ''}, and it has {liked(x)}." +
                (f"\n\nIf it has to be one of the {last['asked'][0]}, take the **{own['name']}** at {own['price']} on {own['site']}." if own else "") +
                (f"\n\nIf that is not the one for you, look at the **{other['name']}** ({other['price']} on {other['site']}, {liked(other)})." if other else "") +
                "\n\nThat goes by the shops' figures and buyers' ratings. I have not tried any of them."), {**last, "order": [x["name"]] + ([other["name"]] if other else [])}
    order = _sorted(rows, k)
    if len(order) < 2:
        return None  # the shops print nothing about it, so a search has to
    top = order[:5]
    head = {"price": f"The cheapest is the **{top[0]['name']}** at {top[0]['price']}.", "stars": f"Buyers rate the **{top[0]['name']}** best."}.get(k)
    if not head:
        same = [x for x in order if x["fig"][k] == top[0]["fig"][k]]
        what = {"battery": "The biggest battery", "ram": "The most RAM", "storage": "The most storage", "power": "The most power"}[k]
        head = f"{what} is in the **{top[0]['name']}**: {top[0]['fig'][k]:,} {_FIGURE[k][1]}." + (f" {len(same) - 1} other{'s have' if len(same) > 2 else ' has'} the same, and buyers rate this one best." if len(same) > 1 else "")
    unknown = [x["name"] for x in rows if k in _FIGURE and not x["fig"].get(k)]
    return (head + "\n\n" + "\n".join(f"{i}. {line(x)}" for i, x in enumerate(top, 1)) +
            (f"\n\nThe shop's list does not show it for {', '.join(unknown[:3])}{f' and {len(unknown) - 3} more' if len(unknown) > 3 else ''}." if unknown else "")), {**last, "by": k, "order": [x["name"] for x in top]}
