"""Dates in plain words. Small models get these wrong, and a wrong date means a wrong booking."""
import datetime as dt
import re

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_m = (r"\b(jan(?=\b|uary)|feb(?=\b|ruary)|mar(?=\b|ch)|apr(?=\b|il)|may(?=\b)|jun(?=\b|e\b)|jul(?=\b|y)|aug(?=\b|ust)|sep(?=\b|t)|oct(?=\b|ober)|"
      r"nov(?=\b|ember)|dec(?=\b|ember))[a-z]*\.?")


def calendar(today: dt.date | None = None) -> str:
    """The next two weeks, so the model can look a day up instead of working it out."""
    t = today or dt.date.today()
    names = {0: " (today)", 1: " (tomorrow)"}
    return "Calendar: " + ", ".join(f"{(d := t + dt.timedelta(i)):%a} {d.isoformat()}{names.get(i, '')}" for i in range(14))


_PLAN = re.compile(r"\b(?:plan|schedule|time ?table|routine|roadmap)\b", re.I)


def days_before(text: str, today: dt.date | None = None) -> str:
    """"I have an exam on 2 January, make a study plan": every day until then by name. A model that counted them itself planned until 5 January."""
    t = today or dt.date.today()
    if not _PLAN.search(text):
        return ""
    ahead = sorted(d for x in mentioned(text, t) if 2 <= ((d := dt.date.fromisoformat(x)) - t).days <= 31)
    if not ahead or (len(ahead) > 1 and (ahead[-1] - ahead[0]).days != 7):
        return ""
    n = (ahead[0] - t).days
    return (f"From today until the day before {ahead[0]:%A, %-d %B} there are {n} days: " + ", ".join(f"{t + dt.timedelta(i):%a %-d %b}" for i in range(n)) +
            f". If the plan is for the time until then, it has exactly these days, each one once and in this order, and what is to be learned or done is spread over them. The day itself, {ahead[0]:%A}, comes after the last of them. Write only the finished plan, with no corrections in it.")


_PARTS = {"early morning": "04:00 to 07:00", "morning": "05:00 to 12:00", "afternoon": "12:00 to 17:00", "evening": "17:00 to 21:00", "night": "20:00 to 04:00"}


def part_of_day(text: str) -> str:
    """"Trains tomorrow morning" was answered with the ones at two at night."""
    m = re.search(r"\b(early morning|morning|afternoon|evening|night)\b", text, re.I)
    return f" The {m[1].lower()} means {_PARTS[m[1].lower()]}: leave out what is at another time of the day." if m and re.search(r"\b(?:trains?|bus(?:es)?|flights?|shows?|movies?|slots?|appointments?|classes|timings?)\b", text, re.I) else ""


def when(text: str) -> bool:
    """Is a date part of this? The calendar goes along only then: on every step it cost tokens and distracted small models."""
    return bool(mentioned(text)) or re.search(r"\b(weekends?|(?:next|this|last|coming) (?:week|month)|in (?:\d+|a few|two|three) (?:days?|weeks?)|\d\d?[/.]\d\d?[/.]\d{2,4})\b", text, re.I) is not None


def mentioned(text: str, today: dt.date | None = None) -> set[str]:
    """Every date the text could mean, as YYYY-MM-DD. "Next Friday" gives both Fridays, since people mean either."""
    t, now, out = text.lower(), today or dt.date.today(), set()

    def add(day, month, year=None) -> None:
        for y in [int(year)] if year else [now.year, now.year + 1]:
            try:
                d = dt.date(y, int(month), int(day))
            except ValueError:
                continue
            if year or d >= now:
                out.add(d.isoformat())
                return
    for m in re.finditer(r"\b(\d{4})-(\d\d?)-(\d\d?)\b", t):
        add(m[3], m[2], m[1])
    for m in re.finditer(rf"\b(\d\d?)(?:st|nd|rd|th)?(?: of)? ?{_m}(?:,? (\d{{4}}))?", t):
        add(m[1], MONTHS.index(m[2]) + 1, m[3])
    for m in re.finditer(rf"{_m} (\d\d?)(?:st|nd|rd|th)?\b(?!:)(?:,? (\d{{4}}))?", t):
        add(m[2], MONTHS.index(m[1]) + 1, m[3])
    for word, n in (("day after tomorrow", 2), ("tomorrow", 1), ("today", 0), ("tonight", 0)):
        if re.search(rf"\b{word}\b", t):
            out.add((now + dt.timedelta(n)).isoformat())
    for i, name in enumerate(DAYS):
        if re.search(rf"\b{name}s?\b", t):
            first = now + dt.timedelta((i - now.weekday()) % 7)
            out |= {(first + dt.timedelta(7 * k)).isoformat() for k in (0, 1)}
    return out


_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
_LOOSE = re.compile(rf",?\s*\(?(?:\b(?:for|in|from|of|on|dated|during|as of)\s+)(?:the\s+)?(?:\d{{1,2}}(?:st|nd|rd|th)?\s+)?(?:{_MONTH}(?:\s+\d{{1,2}}(?:st|nd|rd|th)?\b)?(?:,?\s+20\d\d)?|20\d\d(?:-\d\d-\d\d)?)\b\)?")


def undated(steps: list[str], said: str) -> list[str]:
    """Drops dates from a plan when the user gave none. Knowing today's date, small models like to add it, and then look for something that isn't there."""
    if when(said) or re.search(_m, said.lower()) or re.search(r"\b(?:19|20)\d\d\b", said):
        return steps
    return [_LOOSE.sub("", s) for s in steps]
