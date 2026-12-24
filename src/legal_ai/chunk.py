"""Cut the law into pieces small enough to search.

Our way: one section, one piece. Long sections are split between paragraphs, and every
piece repeats the section number and title so it still makes sense on its own.
"""

import re
from dataclasses import dataclass

MAX_CHARS = 1800


@dataclass
class Chunk:
    id: str           # "BNS-103", or "BNS-303#2" for the second piece of a long section
    section_id: str
    text: str


def split_paragraphs(text, room):
    """Paragraphs, with any that are too long broken after a full stop or semicolon."""
    for paragraph in text.split("\n"):
        if len(paragraph) <= room:
            yield paragraph
        else:
            yield from re.split(r"(?<=[.;])\s", paragraph)


def chunk_section(section, max_chars=MAX_CHARS):
    header = f"{section.act} Section {section.number}: {section.title}"
    room = max_chars - len(header) - 1
    pieces, current = [], ""
    for paragraph in split_paragraphs(section.text, room):
        if current and len(current) + 1 + len(paragraph) > room:
            pieces.append(current)
            current = paragraph
        else:
            current = f"{current}\n{paragraph}" if current else paragraph
    pieces.append(current)
    return [
        Chunk(section.id if i == 0 else f"{section.id}#{i + 1}", section.id, f"{header}\n{piece}")
        for i, piece in enumerate(pieces)
    ]


def fixed_size_chunks(text, size):
    """The usual shortcut: cut every `size` characters, wherever that lands."""
    return [text[i:i + size] for i in range(0, len(text), size)]
