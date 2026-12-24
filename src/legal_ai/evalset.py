"""Load the test questions.

The questions are split in two. "dev" questions are for trying ideas and choosing settings.
"test" questions are only for the final score, so we can't tune our way to a good number.
"""

import json
from dataclasses import dataclass, field

from .acts import DATA

PATH = DATA / "eval" / "questions.json"


@dataclass
class Question:
    id: str
    kind: str                   # everyday, direct, number, date_pair, no_date, out_of_scope
    split: str                  # dev or test
    question: str
    offence_date: str | None
    act: str | None             # the law that applies, None if we can't know
    sections: list[str]         # the sections a good answer must cite
    also_ok: list[str] = field(default_factory=list)
    key_fact: str = ""


def load_questions(split=None, answerable=None):
    rows = [Question(**row) for row in json.loads(PATH.read_text(encoding="utf-8"))]
    if split:
        rows = [q for q in rows if q.split == split]
    if answerable is not None:
        rows = [q for q in rows if bool(q.sections) == answerable]
    return rows
