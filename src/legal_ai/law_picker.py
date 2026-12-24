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
                day_before, day_after = earliest - timedelta(1), latest + timedelta(1)
            except (ValueError, OverflowError):     # a date that doesn't exist, such as 31 June
                return match.group(0)
            direction = DIRECTION.search(match.string[:match.start()] + " " + match.group(0).split()[0] + " ")
            word = direction[1] if direction else ""
            if word == "after":
                after.append(day_after)
            elif word == "since":
                after.append(earliest)
            elif word == "before":
                before.append(day_before)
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


# In "FIR in August 2024" or "born in 1990", the date is not when the offence happened.
OTHER_EVENT = re.compile(r"\b(born|birth|married|marriage|wedding|fir|reported|arrested|joined|retired)\b", re.I)


def split_dates(question, today=None):
    """Dates that may be the offence, and whether some dates belonged to another event."""
    clauses = re.split(r"(?<=[.;!?])\s+|,\s+(?!\d{4})|\s+(?:but|then)\s+", question)
    offence = " . ".join(c for c in clauses if not OTHER_EVENT.search(c))
    ranges = find_dates(offence, today)
    set_aside = len(find_dates(question, today)) > len(ranges)
    return ranges, set_aside


def pick_law(question, offence_date=None, today=None):
    """offence_date is an ISO date from the form on the page. It wins over the text."""
    if offence_date:
        d = date.fromisoformat(offence_date)
        ranges = [(d, d)]
    else:
        ranges, set_aside = split_dates(question, today)
        named = [act for act, pattern in NAMED.items() if pattern.search(question)]
        by_date = law_for(ranges) if ranges else None
        if len(named) == 1:
            if by_date and by_date.certain and by_date.acts != named:
                return LawChoice(by_date.acts, f"You named the {named[0]}, but the date decides the law. {by_date.reason}")
            return LawChoice(named, f"The question names the {named[0]}.")
        if not ranges and set_aside:
            return LawChoice(["BNS", "IPC"], "The date given may not be the day of the offence, so either law could apply.")
    if not ranges:
        return LawChoice(["BNS", "IPC"], "No date was given, so either law could apply.")
    return law_for(ranges)


def law_for(ranges):
    earliest, latest = min(r[0] for r in ranges), max(r[1] for r in ranges)
    if earliest >= CHANGE_DAY:
        return LawChoice(["BNS"], "It happened on or after 1 July 2024, when the BNS started.")
    if latest < CHANGE_DAY:
        return LawChoice(["IPC"], "It happened before 1 July 2024, when the IPC still applied.")
    return LawChoice(["BNS", "IPC"], "The dates given could fall on either side of 1 July 2024.")


# Section lookup. A number is written before or after the Act, alone or in a list:
# "IPC 379", "302 IPC", "u/s 302 and 304 of the IPC", "BNS sections 303, 305".
ACT = r"(?P<{0}>BNS|IPC|Indian Penal Code|Bharatiya Nyaya Sanhita)"
WORD = r"(?:u/s|under sections?|sections?|secs?\.?|s\.|§)"
# 498A, 498-A or "498 A" (only with a capital, so "IPC 379 a man..." is not 379A)
NUMBER = r"\d{1,3}(?:-?[a-z]{1,2}\b|\s(?-i:[A-Z]{1,2})\b)?(?:\s*\(\w+\))*(?![\d,]*\d)"
LIST = rf"{NUMBER}(?:\s*(?:,|and|&|/|or|read with|r/w)\s*{NUMBER})*"
# "Under IPC 3 men..." and "IPC 600 rupees" are not sections.
NOT_A_COUNT = r"(?!\s*(?:years?|months?|days?|rupees|rs|men|women|people|persons|boys|girls|times|lakhs?|thousand|crores?|%))"
LOOKUP = re.compile(
    rf"{WORD}?\s*(?P<before>{LIST})\s*(?:of|under|in)?\s*(?:the\s+)?{ACT.format('act1')}\b"
    rf"|\b{ACT.format('act2')}(?:[\s,:-]*{WORD}\s*|[\s-]+)(?P<after>{LIST}){NOT_A_COUNT}",
    re.I,
)


def named_sections(question):
    """Section ids written in the question: "IPC 379" or "section 304 of the BNS"."""
    ids = []
    for m in LOOKUP.finditer(question):
        name = (m["act1"] or m["act2"]).upper()
        act = "BNS" if name in ("BNS", "BHARATIYA NYAYA SANHITA") else "IPC"
        numbers = re.sub(r"\(\w+\)", " ", m["before"] or m["after"])
        for number in re.findall(r"\d{1,3}(?:[-\s]?[A-Z]{1,2}\b)?", re.sub(r"\b(and|or|read with|r/w)\b", ",", numbers, flags=re.I), re.I):
            ids.append(f"{act}-{re.sub(r'[-\s]', '', number).upper()}")
    return list(dict.fromkeys(ids))
