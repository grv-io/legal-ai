"""Write an answer from the sections that search found, with proof for every point."""

from dataclasses import dataclass, field

from .acts import load_sections
from .llm import ask_json

MAX_SECTION_CHARS = 1900        # keeps eight sections inside the model's context

SYSTEM = """You explain Indian criminal law in plain English to someone with no legal training.
Use ONLY the sections given. Never use your own memory of the law.

Reply in JSON:
- "plan": one short sentence on what is asked and which section fits best.
- "can_answer": false if the sections don't cover it. That includes other laws (tax, traffic, divorce, drugs, consumer), court or police procedure (bail, FIR, chargesheet), predicting a case, and personal legal strategy.
- "points": 1 to 3 points, or none if can_answer is false. Each has:
  - "text": one plain sentence. Say "this could be", never that someone is guilty.
  - "section": the id of the one section that proves it, such as "BNS-303".
  - "quote": 5 to 25 words in a row, copied exactly from that section. Don't shorten it with "...".

The sections are listed best match first. Use the first one unless the story clearly doesn't fit it. Some sections only apply to special facts, such as a certain weapon, place, number of days or kind of case. Use them only if the story has those facts. When a punishment is asked, or the question asks what can happen to someone, give the longest jail term and the fine exactly as the section says."""

def schema_for(section_ids):
    """The shape of a reply. "section" can only be one of the ids we gave the model."""
    return {
        "type": "object",
        "properties": {
            "plan": {"type": "string", "maxLength": 300},
            "can_answer": {"type": "boolean"},
            "points": {
                "type": "array",
                "maxItems": 4,
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "maxLength": 400},
                        "section": {"type": "string", "enum": section_ids} if section_ids else {"type": "string"},
                        "quote": {"type": "string", "maxLength": 400},
                    },
                    "required": ["text", "section", "quote"],
                },
            },
        },
        "required": ["plan", "can_answer", "points"],
    }


@dataclass
class Point:
    text: str
    section: str
    quote: str
    problems: list = field(default_factory=list)    # filled in by check.py


@dataclass
class Draft:
    can_answer: bool
    points: list
    plan: str = ""


_sections = {}


def section_by_id(section_id):
    if not _sections:
        _sections.update({s.id: s for act in ("BNS", "IPC") for s in load_sections(act)})
    return _sections.get(section_id)


def source_text(chunk):
    """The whole section if it is short, or only the piece that search found."""
    section = section_by_id(chunk.section_id)
    text = section.text if len(section.text) <= MAX_SECTION_CHARS else chunk.text
    notes = "".join(f"\nNote: {n}" for n in section.notes)
    return f"[{section.id}] {section.title}\n{text}{notes}"


def build_prompt(question, chunks, feedback=""):
    sources = "\n\n".join(source_text(c) for c in chunks)
    prompt = f"Sections:\n\n{sources}\n\nQuestion: {question}"
    if feedback:
        prompt += f"\n\nYour last answer had these mistakes. Fix them:\n{feedback}"
    return prompt


def write_answer(question, chunks, feedback=""):
    """With sections from both laws, write one answer for each. Asked for both at once, the
    model often covered only one."""
    groups = {}
    for chunk in chunks:
        groups.setdefault(chunk.section_id.split("-")[0], []).append(chunk)
    drafts = [write_from(question, group, feedback) for group in groups.values()]
    return Draft(
        any(d.can_answer for d in drafts),
        [p for d in drafts if d.can_answer for p in d.points],
        " ".join(d.plan for d in drafts),
    )


def write_from(question, chunks, feedback):
    reply = ask_json(build_prompt(question, chunks, feedback), schema_for([c.section_id for c in chunks]), system=SYSTEM, max_tokens=700)
    if reply is None:
        return Draft(False, [], "The model's answer was cut off.")
    points = [Point(**p) for p in reply["points"]]
    return Draft(reply["can_answer"] and bool(points), points, reply["plan"])
