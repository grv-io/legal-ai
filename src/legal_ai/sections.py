"""Small helpers for reading section numbers out of text."""

import re

# Matches "Section 318(4)", "section 498A", "Sec. 302".
SECTION = re.compile(r"\bsec(?:tion|\.)?\s*(\d+[A-Z]{0,2})((?:\(\w+\))*)", re.IGNORECASE)


def first_section(text):
    """Return the first section mentioned, e.g. '318(4)', or None."""
    match = SECTION.search(text)
    if not match:
        return None
    return match.group(1).upper() + match.group(2)


def main_number(section):
    """'318(4)' -> '318'. Lets us accept the right section without its sub-section."""
    return section.split("(")[0] if section else None
