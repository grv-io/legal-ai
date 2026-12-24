"""Print one section.

Run:  .venv/Scripts/python scripts/show_section.py BNS 103
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from legal_ai.acts import load_sections  # noqa: E402


def main():
    if len(sys.argv) != 3 or sys.argv[1].upper() not in ("BNS", "IPC"):
        sys.exit("Usage: show_section.py BNS 103")
    act, number = sys.argv[1].upper(), sys.argv[2].upper()
    section = next((s for s in load_sections(act) if s.number == number), None)
    if section is None:
        sys.exit(f"The {act} has no section {number}, or it was repealed.")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{act} {number}: {section.title}\nChapter {section.chapter}, {section.chapter_title}")
    print(f"In force: {section.valid_from or 'start of the Act'} to {section.valid_to or 'today'}\n")
    print(section.text)
    for note in section.notes:
        print(f"\nNote: {note}")


if __name__ == "__main__":
    main()
