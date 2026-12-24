"""Turn the India Code copy of the IPC into Section records.

The contents pages list every section, so they tell us what to look for. The body is
11pt with 9pt illustrations. Footnote marks are 7pt digits and are dropped by size.
"""

import re

from legal_ai.acts import IPC_ENDS, Section, join_lines
from legal_ai.pdf_text import read_lines

FIRST_BODY_PAGE = 15
# The PDF sets chapter titles in small capitals, which lose their spaces when read.
CHAPTER_TITLES = {
    "I": "INTRODUCTION",
    "II": "GENERAL EXPLANATIONS",
    "III": "OF PUNISHMENTS",
    "IV": "GENERAL EXCEPTIONS",
    "V": "OF ABETMENT",
    "VA": "CRIMINAL CONSPIRACY",
    "VI": "OF OFFENCES AGAINST THE STATE",
    "VII": "OF OFFENCES RELATING TO THE ARMY, NAVY AND AIR FORCE",
    "VIII": "OF OFFENCES AGAINST THE PUBLIC TRANQUILLITY",
    "IX": "OF OFFENCES BY OR RELATING TO PUBLIC SERVANTS",
    "IXA": "OF OFFENCES RELATING TO ELECTIONS",
    "X": "OF CONTEMPTS OF THE LAWFUL AUTHORITY OF PUBLIC SERVANTS",
    "XI": "OF FALSE EVIDENCE AND OFFENCES AGAINST PUBLIC JUSTICE",
    "XII": "OF OFFENCES RELATING TO COIN AND GOVERNMENT STAMPS",
    "XIII": "OF OFFENCES RELATING TO WEIGHTS AND MEASURES",
    "XIV": "OF OFFENCES AFFECTING THE PUBLIC HEALTH, SAFETY, CONVENIENCE, DECENCY AND MORALS",
    "XV": "OF OFFENCES RELATING TO RELIGION",
    "XVI": "OF OFFENCES AFFECTING THE HUMAN BODY",
    "XVII": "OF OFFENCES AGAINST PROPERTY",
    "XVIII": "OF OFFENCES RELATING TO DOCUMENTS AND TO PROPERTY MARKS",
    "XIX": "OF THE CRIMINAL BREACH OF CONTRACTS OF SERVICE",
    "XX": "OF OFFENCES RELATING TO MARRIAGE",
    "XXA": "OF CRUELTY BY HUSBAND OR RELATIVES OF HUSBAND",
    "XXI": "OF DEFAMATION",
    "XXII": "OF CRIMINAL INTIMIDATION, INSULT AND ANNOYANCE",
    "XXIII": "OF ATTEMPTS TO COMMIT OFFENCES",
}
ENTRY = re.compile(r"^(\d+[A-Z]{0,2})\.\s*(.*)")
CHAPTER = re.compile(r"^CHAPTER\s+([IVXL]+[A-Z]?)$")
# "Of Theft". A capital O is required: indented law text can also begin with "of".
SUBHEADING = re.compile(r"^(Of\s+[A-Za-z ,.-]+|Sexual offences)$")
AFTER_TITLE = re.compile(r"\.\s*[—–-]+\s*")
GONE = re.compile(r"\[(Repealed|Omitted)", re.IGNORECASE)


def clean(text):
    """Remove the brackets and stars that mark old amendments."""
    text = re.sub(r"\*[\s*]*", " ", text)
    return re.sub(r"\s+", " ", text.replace("[", "").replace("]", "").replace("\xad", "")).strip()


def read_contents(lines):
    """Return [(number, title, is_repealed), ...] from the contents pages."""
    entries = []
    for line in lines:
        text = re.sub(r"\s+", " ", line.text).strip()
        if line.page >= FIRST_BODY_PAGE or line.size > 9.7:
            continue
        found = ENTRY.match(text)
        if found:
            entries.append([found.group(1), found.group(2)])
        elif entries and not text.isupper() and not SUBHEADING.match(text):
            entries[-1][1] += " " + text
    return [(n, t.replace("\xad", "").strip().rstrip(".").strip(), bool(GONE.search(t))) for n, t in entries]


def without_footnotes(lines):
    """Drop each page's footnotes: the last block of small print that starts with '1.'"""
    kept = []
    for page in sorted({l.page for l in lines}):
        on_page = [l for l in lines if l.page == page and l.y > 60]
        starts = [i for i, l in enumerate(on_page)
                  if l.size < 10.5 and re.match(r"^1\.(\s|$)", l.text.strip())]
        kept += on_page[:starts[-1]] if starts else on_page
    return kept


def parse_ipc(path):
    lines = read_lines(path, min_size=7.5)
    contents = read_contents(lines)
    body = without_footnotes([l for l in lines if l.page >= FIRST_BODY_PAGE])

    sections, buffer, position = [], [], 0
    chapter, reading_title, keep = "", False, False

    def close():
        if keep:
            text = join_lines(buffer)
            # "Punishment for murder.—Whoever commits..." -> keep what follows the title
            text = AFTER_TITLE.split(text, maxsplit=1)[-1]
            if text[0].islower():   # section 115 breaks its title in two
                text = AFTER_TITLE.split(text, maxsplit=1)[-1]
            sections[-1].text = text
        buffer.clear()

    for line in body:
        text = clean(line.text)
        if not text:
            continue
        heading = CHAPTER.match(text)
        if heading:
            chapter, reading_title = heading.group(1), True
            continue
        if reading_title and text.isupper():
            continue
        if SUBHEADING.match(text) and line.x > 130:
            continue

        if position < len(contents):
            number, title, repealed = contents[position]
            # The full stop is missing or misplaced in a few places: "17 “Government”", "174A .Non-"
            start = re.match(rf"^{number}\s*\.?\s*(?=to \d|[^\w\s]|[A-Z])", text)
            if start and chapter:
                close()
                reading_title, keep = False, not repealed
                position += 1
                if keep:
                    sections.append(Section(
                        act="IPC", number=number, title=title, chapter=chapter,
                        chapter_title=CHAPTER_TITLES[chapter], text="", page=line.page,
                        valid_to=IPC_ENDS,
                    ))
                text = text[start.end():]
        buffer.append(text)
    close()
    if position != len(contents):
        raise ValueError(f"Stopped at section {contents[position][0]}: not found in the body")
    return sections
