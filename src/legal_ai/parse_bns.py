"""Turn the Gazette of India copy of the BNS into Section records.

The law is printed in 10pt. Section titles sit in the margin in 8pt, level with the
first line of their section, so a title is matched to a section by height on the page.
"""

import re

from legal_ai.acts import BNS_STARTS, Section, join_lines
from legal_ai.pdf_text import read_lines

LAST_SECTION = 358
ACT_TITLE_HEIGHT = 290
CHAPTER = re.compile(r"^CHAPTER\s+([IVXL]+)$")
# "Of theft". A capital O is required: indented law text can also begin with "of".
SUBHEADING = re.compile(r"^(Of\s+[A-Za-z ,.-]+|of abetment)$")
# Four chapter titles are set in mixed sizes or split oddly in the PDF, so they are given here.
CHAPTER_TITLES = {
    "I": "PRELIMINARY",
    "VIII": "OF OFFENCES RELATING TO THE ARMY, NAVY AND AIR FORCE",
    "XV": "OF OFFENCES AFFECTING THE PUBLIC HEALTH, SAFETY, CONVENIENCE, DECENCY AND MORALS",
    "XX": "REPEAL AND SAVINGS",
}
OTHER_ACT = re.compile(r"^\d+ of \d{4}\.?$")   # margin notes such as "45 of 1860."


def margin_titles(lines):
    """Group small margin lines into titles: {page: [(height, title), ...]}."""
    titles, last = {}, None
    for line in lines:
        text = re.sub(r"\s+", " ", line.text).strip()
        in_margin = line.size < 8.5 and line.y > 20 and (line.x < 115 or line.x > 480)
        if not in_margin or OTHER_ACT.match(text):
            continue
        follows = last and last.page == line.page and 0 < last.y - line.y < 13
        if follows and not titles[line.page][-1][1].endswith("."):
            titles[line.page][-1][1] += " " + text
        else:
            titles.setdefault(line.page, []).append([line.y, text])
        last = line
    return titles


def parse_bns(path):
    lines = read_lines(path)
    titles = margin_titles(lines)
    # Page 1 opens with the Gazette masthead, in Hindi and English. The Act starts below it.
    body = [l for l in lines
            if l.size > 8.5 and 20 < l.y < (ACT_TITLE_HEIGHT if l.page == 1 else 762)]

    sections, buffer = [], []
    chapter, chapter_title, reading_title = "", "", False

    def close():
        if sections:
            sections[-1].text = join_lines(buffer)
        buffer.clear()

    for line in body:
        text = re.sub(r"\s+", " ", line.text).strip()

        heading = CHAPTER.match(text)
        if heading:
            chapter, chapter_title, reading_title = heading.group(1), "", True
            continue
        if reading_title and text.isupper():
            chapter_title = f"{chapter_title} {text}".strip()
            continue
        if SUBHEADING.match(text) and line.x > 130:
            continue   # "Of theft": groups sections, belongs to none of them

        expected = len(sections) + 1
        start = re.match(rf"^{expected}\.\s*(.*)", text)
        if start and chapter and expected <= LAST_SECTION and line.x > 130:
            close()
            reading_title = False
            height, title = min(titles[line.page], key=lambda t: abs(t[0] - line.y))
            if abs(height - line.y) > 14:
                raise ValueError(f"No margin title level with section {expected}")
            sections.append(Section(
                act="BNS", number=str(expected), title=title.rstrip("."),
                chapter=chapter, chapter_title=CHAPTER_TITLES.get(chapter, chapter_title), text="",
                page=line.page, valid_from=BNS_STARTS,
            ))
            text = start.group(1)
        if sections:
            if text.startswith("———"):   # rule after the last section
                break
            buffer.append(text)
    close()
    return sections
