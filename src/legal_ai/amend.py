"""Apply an amending Act to parsed sections.

Every change must match exactly once. If the text isn't what we expect, we stop
instead of quietly producing a wrong version of the law.
"""

from legal_ai.acts import IPC_ENDS, Section


def apply_amendment(sections, amendment):
    by_number = {s.number: s for s in sections}
    note = f"Text as amended by the {amendment['act']}, in force from {amendment['valid_from']}."

    for change in amendment["replace"]:
        section = by_number[change["section"]]
        found = section.text.count(change["old"])
        if found != 1:
            raise ValueError(f"Section {section.number}: expected one match, found {found}")
        section.text = section.text.replace(change["old"], change["new"])
        if note not in section.notes:
            section.notes.append(note)

    for change in amendment["append"]:
        by_number[change["section"]].text += "\n" + change["text"]

    for new in amendment["insert"]:
        earlier = by_number[new["after"]]
        section = Section(
            act=earlier.act, number=new["number"], title=new["title"],
            chapter=earlier.chapter, chapter_title=earlier.chapter_title,
            text=new["text"], page=earlier.page,
            valid_from=amendment["valid_from"], valid_to=IPC_ENDS,
            notes=[f"Inserted by the {amendment['act']}."],
        )
        sections.insert(sections.index(earlier) + 1, section)
        by_number[section.number] = section
    return sections
