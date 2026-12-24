"""The Section record every later step works with, and how it is saved."""

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"

# The BNS replaced the IPC on this date.
BNS_STARTS = "2024-07-01"
IPC_ENDS = "2024-06-30"

# A line starting with one of these begins a new paragraph; any other line continues the last one.
NEW_PARAGRAPH = re.compile(
    r"^(\((\d+|[a-z]{1,2}|[ivx]+)\)|Explanation|Illustration|Exception|Provided|"
    r"(First|Secondly|Thirdly|Fourthly|Fifthly|Sixthly|Seventhly|Eighthly|Ninthly|Tenthly|Eleventhly|Twelfthly)\b)"
)


@dataclass
class Section:
    act: str            # "BNS" or "IPC"
    number: str         # "103", "304A"
    title: str
    chapter: str        # "VI"
    chapter_title: str
    text: str
    page: int           # page in the source PDF, so anyone can check it
    valid_from: str | None = None   # None: from the start of the Act
    valid_to: str | None = None     # None: still in force
    notes: list[str] = field(default_factory=list)

    @property
    def id(self):
        return f"{self.act}-{self.number}"


def join_lines(lines):
    """Turn printed lines back into paragraphs."""
    paragraphs = []
    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue
        if paragraphs and not NEW_PARAGRAPH.match(line):
            paragraphs[-1] += " " + line
        else:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def section_path(act):
    return DATA / "sections" / f"{act.lower()}.jsonl"


def save_sections(act, sections):
    path = section_path(act)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.dumps({"id": s.id, **asdict(s)}, ensure_ascii=False) for s in sections]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")


def load_sections(act):
    sections = []
    for row in section_path(act).read_text(encoding="utf-8").splitlines():
        record = json.loads(row)
        record.pop("id")
        sections.append(Section(**record))
    return sections
