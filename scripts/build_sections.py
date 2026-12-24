"""PDFs -> data/sections/bns.jsonl and ipc.jsonl.

Run scripts/fetch_acts.py first, then:
      .venv/Scripts/python scripts/build_sections.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legal_ai.acts import save_sections  # noqa: E402
from legal_ai.amend import apply_amendment  # noqa: E402
from legal_ai.parse_bns import parse_bns  # noqa: E402
from legal_ai.parse_ipc import parse_ipc  # noqa: E402


def main():
    amendment = json.loads((ROOT / "data/amendments/ipc_2018.json").read_text(encoding="utf-8"))
    acts = {
        "BNS": parse_bns(ROOT / "data/raw/bns-2023.pdf"),
        "IPC": apply_amendment(parse_ipc(ROOT / "data/raw/ipc-1860.pdf"), amendment),
    }
    notes = json.loads((ROOT / "data/notes.json").read_text(encoding="utf-8"))
    for act, sections in acts.items():
        for section in sections:
            if section.id in notes:
                section.notes.append(notes[section.id])
        save_sections(act, sections)
        print(f"{act}: {len(sections)} sections")


if __name__ == "__main__":
    main()
