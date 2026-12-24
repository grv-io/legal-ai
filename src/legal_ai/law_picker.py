"""Decide which law applies, using plain date rules and no language model.

An offence is judged by the law in force on the day it happened. So we find the earliest and
latest day the question could mean. If both fall on the same side of 1 July 2024, the law is
certain. If not, we say we don't know and search both.
"""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from .acts import BNS_STARTS

CHANGE_DAY = date.fromisoformat(BNS_STARTS)
MONTHS = {name.lower(): n for n, name in enumerate(calendar.month_name) if name}
MONTHS |= {name.lower(): n for n, name in enumerate(calendar.month_abbr) if name} | {"sept": 9}
MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
YEAR = r"((?:18|19|20)\d\d)"

LONG_AGO = date(1860, 1, 1)
DIRECTION = re.compile(r"\b(after|since|before)\s+(?:the\s+)?(?:\S+\s+)?$")

NAMED = {
    "BNS": re.compile(r"\bBNS\b|Bharatiya Nyaya Sanhita|\bnew (?:criminal )?law\b|\bnew (?:penal )?code\b", re.I),
    "IPC": re.compile(r"\bIPC\b|Indian Penal Code|\bold (?:criminal )?law\b|\bold (?:penal )?code\b", re.I),
}


@dataclass
class LawChoice:
    acts: list[str]     # ["BNS"], ["IPC"], or both when we can't tell
    reason: str

    @property
    def certain(self):
        return len(self.acts) == 1


def month_range(year, month):
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def find_dates(text, today=None):
    """Every date in the text as (earliest, latest). "March 2024" becomes 1 to 31 March.

    "after March 2024" runs up to today, and "before March 2024" starts long ago.
    """
    today = today or date.today()
    text = text.lower()
    # "from May to August 2024" -> "from May 2024 to August 2024"
    text = re.sub(rf"\b{MONTH} (to|and|till|until|through|-) {MONTH} {YEAR}\b", r"\1 \4 \2 \3 \4", text)
    found, after, before = [], [], []

    def take(pattern, build):
        """Record matches and blank them out, so "5 March 2024" isn't read again as "2024"."""
        nonlocal text

        def use(match):
            try:
                earliest, latest = build(match)
            except ValueError:      # a date that doesn't exist, such as 31 June
                return match.group(0)
            direction = DIRECTION.search(match.string[:match.start()] + " " + match.group(0).split()[0] + " ")
            word = direction[1] if direction else ""
            if word == "after":
                after.append(latest + timedelta(1))
            elif word == "since":
                after.append(earliest)
            elif word == "before":
                before.append(earliest - timedelta(1))
            else:
                found.append((earliest, latest))
            return " "

        text = re.sub(pattern, use, text)

    def day(year, month, day_number):
        d = date(int(year), int(month), int(day_number))
        return d, d

    take(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", lambda m: day(m[1], m[2], m[3]))
    take(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", lambda m: day(m[3], m[2], m[1]))    # Indian order
    take(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? {MONTH},? {YEAR}\b", lambda m: day(m[3], MONTHS[m[2]], m[1]))
    take(rf"\b{MONTH} (\d{{1,2}})(?:st|nd|rd|th)?,? {YEAR}\b", lambda m: day(m[3], MONTHS[m[1]], m[2]))
    take(rf"\b{MONTH},?(?: of)? {YEAR}\b", lambda m: month_range(int(m[2]), MONTHS[m[1]]))
    take(rf"\b(?:in|during|since|of|year|before|after|by|late|early|mid)[ -]{YEAR}\b",
         lambda m: (date(int(m[1]), 1, 1), date(int(m[1]), 12, 31)))
    take(r"\btoday\b|\btonight\b", lambda m: (today, today))
    take(r"\byesterday\b|\blast night\b", lambda m: (today - timedelta(1), today - timedelta(1)))
    take(r"\blast week\b", lambda m: (today - timedelta(14), today))
    take(r"\blast month\b", lambda m: (today - timedelta(62), today))
    take(r"\blast year\b", lambda m: (date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)))
    if after and before and max(after) <= min(before):
        found.append((max(after), min(before)))         # "after 2023 but before May 2024"
    else:
        found += [(d, max(d, today)) for d in after] + [(LONG_AGO, d) for d in before]
    return found


def pick_law(question, offence_date=None, today=None):
    """offence_date is an ISO date from the form on the page. It wins over the text."""
    if offence_date:
        d = date.fromisoformat(offence_date)
        ranges = [(d, d)]
    else:
        named = [act for act, pattern in NAMED.items() if pattern.search(question)]
        if len(named) == 1:
            return LawChoice(named, f"The question names the {named[0]}.")
        ranges = find_dates(question, today)
    if not ranges:
        return LawChoice(["BNS", "IPC"], "No date was given, so either law could apply.")
    earliest, latest = min(r[0] for r in ranges), max(r[1] for r in ranges)
    if earliest >= CHANGE_DAY:
        return LawChoice(["BNS"], "It happened on or after 1 July 2024, when the BNS started.")
    if latest < CHANGE_DAY:
        return LawChoice(["IPC"], "It happened before 1 July 2024, when the IPC still applied.")
    return LawChoice(["BNS", "IPC"], "The dates given could fall on either side of 1 July 2024.")


SECTION = r"(?:section|sec\.?|s\.|§)?\s*(\d{1,3}[A-Z]{0,2})\b"
LOOKUP = re.compile(
    rf"\b(BNS|IPC)\b[\s,]*{SECTION}|(?:section|sec\.?|§)\s*(\d{{1,3}}[A-Z]{{0,2}})(?:\s*\(\w+\))*\s*(?:of|under|in)?\s*(?:the\s*)?\b(BNS|IPC)\b",
    re.I,
)


def named_sections(question):
    """Section ids written in the question: "IPC 379" or "section 304 of the BNS"."""
    ids = []
    for m in LOOKUP.finditer(question):
        act, number = (m[1], m[2]) if m[1] else (m[4], m[3])
        ids.append(f"{act.upper()}-{number.upper()}")
    return list(dict.fromkeys(ids))
