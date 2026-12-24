"""Check every point of an answer against the law, using plain code.

A model can't be trusted to check its own work, but these three questions have exact answers:
1. Is the cited section one of the sections we gave the model?
2. Do the quoted words really appear in that section?
3. Does every number in the point appear in that section, or in the user's own question?
"""

import re

from .answer import section_by_id

ONES = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100_000}
MIN_QUOTE_WORDS = 4


def plain(text):
    """Lower case, no punctuation or list markers like "(i)", so only the words are compared."""
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"\((?:\d+|[a-z]|[ivx]+)\)", " ", text)
    return " ".join(re.findall(r"[a-z0-9']+", text))


def numbers(text):
    """Every number in the text, whether written as "7", "seven" or "five thousand"."""
    found, total, current, active = set(), 0, 0, False
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())
    for token in re.findall(r"[a-z]+|\d+", text) + ["."]:
        if token.isdigit():
            current, active = current + int(token), True
        elif token in ONES:
            current, active = current + ONES[token], True
        elif token in TENS:
            current, active = current + TENS[token], True
        elif token in SCALES and active:
            if token == "hundred":
                current *= 100
            else:
                total, current = total + current * SCALES[token], 0
        elif active:
            found.add(total + current)
            total, current, active = 0, 0, False
    return found


def claimed_numbers(text):
    """Numbers that matter in a point: leave out section numbers, dates and the word "one"."""
    text = re.sub(r"\b(?:BNS|IPC)[- ]?\d+[A-Z]*|\bsections?\s+\d+[A-Z]*(?:\(\w+\))*", " ", text, flags=re.I)
    text = re.sub(r"\b(?:\d{1,2} )?(?:january|february|march|april|may|june|july|august|september|october|november|december) \d{4}\b|\b(?:19|20)\d\d\b", " ", text, flags=re.I)
    text = re.sub(r"\bone\b(?! (?:year|month|day|lakh|hundred|thousand))", " ", text, flags=re.I)
    return numbers(text)


def quote_is_real(quote, law):
    """Every part of the quote must be in the law, in the same order. "..." may skip words."""
    position = 0
    for part in re.split(r"\.\.\.+|…", quote):
        part = plain(part)
        if not part:
            continue
        found = law.find(part, position)
        if found == -1:
            return False
        position = found + len(part)
    return True


def check_point(point, allowed_ids, question=""):
    """Return a list of problems. An empty list means every check passed."""
    section = section_by_id(point.section)
    if point.section not in allowed_ids or section is None:
        return [f"{point.section} is not one of the sections given."]
    problems = []
    law = plain(section.text + " " + section.title + " " + " ".join(section.notes))
    if len(plain(point.quote).split()) < MIN_QUOTE_WORDS:
        problems.append(f"The quote from {point.section} is too short to prove anything.")
    elif not quote_is_real(point.quote, law):
        problems.append(f'These words are not in {point.section}: "{point.quote}"')
    missing = claimed_numbers(point.text) - numbers(law) - numbers(question)
    if missing:
        listed = ", ".join(str(n) for n in sorted(missing))
        problems.append(f"{point.section} does not contain the number {listed}.")
    return problems


def check_answer(points, allowed_ids, question=""):
    """Record problems on each point and return the points that passed."""
    for point in points:
        point.problems = check_point(point, allowed_ids, question)
    return [p for p in points if not p.problems]
