"""Check every point of an answer against the law, using plain code.

A model can't be trusted to check its own work, but these questions have exact answers:
1. Is the cited section one of the sections we gave the model?
2. Do the quoted words really appear in that section?
3. Is every jail term, fine and number in the point also in that section?
4. If it says "death", "life", "at least" or "not an offence", does the section say so too?
5. Does it name a different section from the one it cites?

This proves the words are real. It can't prove that the section fits the story.
"""

import re

from .answer import section_by_id

ONES = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100_000, "lakhs": 100_000, "crore": 10_000_000}
UNITS = {"year": "year", "month": "month", "day": "day", "hour": "hour", "rupee": "rupee"}
MIN_QUOTE_WORDS = 4

PUNISHMENT = re.compile(r"\b(jail|prison|imprison|punish|sentence|term)", re.I)
# (what the point says, what the section must then say, name for the message)
STRONG_CLAIMS = [
    (r"death (?:penalty|sentence)|(?:punish|sentence)\w* (?:with|to|by) death|put to death|hanged|, death\b|\bor death\b",
     r"with death|death, or", "the death penalty"),
    (r"life (?:imprisonment|sentence|term)|imprisonment for life|(?:jail|prison)\w* for life|life in (?:jail|prison)",
     r"imprisonment for life|life imprisonment|natural life", "life imprisonment"),
    (r"\bnot (?:a |an )?(?:punishable|crime|offence|illegal)|\bno punishment|\bisn't (?:a |an )?(?:crime|offence)",
     r"nothing is an offence|exception|is not (?:an offence|punishable|said)|no offence", "that this is no offence"),
]


def plain(text):
    """Lower case, no punctuation or list markers like "(i)", so only the words are compared."""
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"\((?:\d+|[a-z]|[ivx]+)\)", " ", text)
    return " ".join(re.findall(r"[a-z0-9']+", text))


def amounts(text):
    """Every number with its unit: "three years" is (3, "year"), "Rs 5,000" is (5000, "rupee").

    A number with no unit we know gets the unit "".
    """
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())
    text = re.sub(r"(?:\brs\.?|₹|\binr)\s*(\d+(?:\s+(?:thousand|lakhs?|crore))?)", r"\1 rupees", text)
    tokens = re.findall(r"[a-z]+|\d+", text) + ["."]
    found, total, current, active = set(), 0, 0, False
    for token in tokens:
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
            found.add((total + current, UNITS.get(token.rstrip("s"), "")))
            total, current, active = 0, 0, False
    return found


def numbers(text):
    return {n for n, _ in amounts(text)}


def claimed_amounts(text):
    """Amounts that matter in a point: not section numbers, dates, or "one" as an ordinary word."""
    text = re.sub(r"\b(?:BNS|IPC)[- ]?\d+[A-Z]*(?:\(\w+\))*|\bsections?\s+\d+[A-Z]*(?:\(\w+\))*", " ", text, flags=re.I)
    months = "january|february|march|april|may|june|july|august|september|october|november|december"
    text = re.sub(rf"\b(?:\d{{1,2}} )?(?:{months}) \d{{4}}\b", " ", text, flags=re.I)
    text = re.sub(r"\b(?:in|since|before|after|of|the year) (?:19|20)\d\d\b(?!\s*(?:rupees|rs))", " ", text, flags=re.I)
    return {(n, unit) for n, unit in amounts(text) if not (n == 1 and unit == "")}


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


def missing_amounts(text, law_text, question):
    """Amounts in the point that neither the law nor (where that makes sense) the question has."""
    in_law, in_question = amounts(law_text), amounts(question)
    talks_of_punishment = bool(PUNISHMENT.search(text))
    talks_of_fine = bool(re.search(r"\bfine", text, re.I))
    missing = []
    for number, unit in claimed_amounts(text):
        if (number, unit) in in_law or (unit == "" and number in {n for n, _ in in_law}):
            continue
        # "They took a phone worth 30,000 rupees" may repeat the question. A punishment may not.
        from_story = number in {n for n, _ in in_question}
        is_penalty = (unit in ("year", "month", "day", "hour") and talks_of_punishment) or \
                     (unit in ("rupee", "") and talks_of_fine)
        if from_story and not is_penalty:
            continue
        missing.append(f"{number} {unit}s" if unit else str(number))
    return sorted(missing)


def unsupported_minimum(text, law_text):
    """"At least three years" is only true if the law sets three years as a minimum."""
    pattern = r"(?:at least|minimum(?: of)?|not (?:be )?less than|no less than)\s+((?:\w+\s+){1,4})"
    said = {a for m in re.finditer(pattern, text, re.I) for a in amounts(m[1]) if a[1]}
    in_law = {a for m in re.finditer(pattern, law_text, re.I) for a in amounts(m[1]) if a[1]}
    return said - in_law


def other_sections_named(text, section):
    named = re.findall(r"\b(?:BNS|IPC|sections?)[- ]*(?:section )?(\d+[A-Z]{0,2})\b", text, flags=re.I)
    return [n for n in named if n.upper() != section.number and not re.search(rf"\b{n}\b", section.text, re.I)]


def check_point(point, allowed_ids, question=""):
    """Return a list of problems. An empty list means every check passed."""
    section = section_by_id(point.section)
    if point.section not in allowed_ids or section is None:
        return [f"{point.section} is not one of the sections given."]
    problems = []
    law_text = f"{section.title}\n{section.text}"           # our own notes don't count as law
    if len(plain(point.quote).split()) < MIN_QUOTE_WORDS:
        problems.append(f"The quote from {point.section} is too short to prove anything.")
    elif not quote_is_real(point.quote, plain(law_text)):
        problems.append(f'These words are not in {point.section}: "{point.quote}"')
    for amount in missing_amounts(point.text, law_text, question):
        problems.append(f"{point.section} does not say {amount}.")
    for number, unit in unsupported_minimum(point.text, law_text):
        problems.append(f"{point.section} does not set {number} {unit}s as a minimum.")
    for said, needed, name in STRONG_CLAIMS:
        if re.search(said, point.text, re.I) and not re.search(needed, law_text, re.I):
            problems.append(f"{point.section} does not mention {name}.")
    for number in other_sections_named(point.text, section):
        problems.append(f"The point names section {number} but cites {point.section}.")
    return problems


def check_answer(points, allowed_ids, question=""):
    """Record problems on each point and return the points that passed."""
    for point in points:
        point.problems = check_point(point, allowed_ids, question)
    return [p for p in points if not p.problems]
