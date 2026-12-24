"""Fetch the punishment that goes with a definition.

The law often defines an offence in one section ("Theft") and punishes it in another
("Punishment for theft"). Search may find only the first, so we add the second by rule.
"""

import re

from .keyword_search import words

LOOK_AHEAD = 10     # the punishment is at most this many sections after the definition


def is_punishment_for(title, definition_title):
    if not re.match(r"punishment for ", title, re.I):
        return False
    name = definition_title.split(". ")[0]          # "Murder. When culpable homicide is not murder"
    return set(words(name)) <= set(words(title)) - {"punishment"}


def punishment_section(sections, position):
    """The section that punishes the offence defined at this position, or None."""
    definition = sections[position]
    if re.search(r"shall (also )?be punish|shall be liable to", definition.text):
        return None                                 # it already states a punishment
    for later in sections[position + 1:position + 1 + LOOK_AHEAD]:
        if is_punishment_for(later.title, definition.title):
            return later
    return None


def find_companions(sections):
    """{definition id: punishment id} for one Act, worked out once."""
    pairs = {}
    not_offences = {"IPC-479"}         # defines a property mark; using a false one is IPC 481
    for i, section in enumerate(sections):
        punishment = punishment_section(sections, i)
        if punishment and section.id not in not_offences:
            pairs[section.id] = punishment.id
    return pairs


def add_companions(ids, pairs):
    """Put each punishment straight after its definition."""
    result = []
    for section_id in ids:
        for wanted in (section_id, pairs.get(section_id)):
            if wanted and wanted not in result:
                result.append(wanted)
    return result
