"""Step 1: what goes wrong when law is cut every N characters?

Run:  .venv/Scripts/python experiments/step01_chunking.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legal_ai.acts import load_sections  # noqa: E402
from legal_ai.chunk import MAX_CHARS, chunk_section, fixed_size_chunks  # noqa: E402

SIZES = [500, 1000, 1500, 2000, 3000]


def measure_fixed(sections, size):
    """Join the whole Act, cut it blindly, then see what each piece contains."""
    whole, owner = "", []
    for section in sections:
        part = f"{section.number}. {section.text}\n"
        whole += part
        owner += [section.number] * len(part)
    pieces = fixed_size_chunks(whole, size)
    mixed = sum(len(set(owner[i * size:(i + 1) * size])) > 1 for i in range(len(pieces)))
    cut = {owner[i * size] for i in range(1, len(pieces)) if owner[i * size] == owner[i * size - 1]}
    return {
        "size": size, "pieces": len(pieces),
        "mixed_percent": round(100 * mixed / len(pieces), 1),
        "sections_cut_percent": round(100 * len(cut) / len(sections), 1),
    }


def main():
    out = {"max_chars": MAX_CHARS, "acts": {}}
    for act in ("BNS", "IPC"):
        sections = load_sections(act)
        chunks = [c for s in sections for c in chunk_section(s)]
        sizes = sorted(len(c.text) for c in chunks)
        out["acts"][act] = {
            "sections": len(sections), "chunks": len(chunks),
            "split_sections": sum(len(chunk_section(s)) > 1 for s in sections),
            "median_chars": sizes[len(sizes) // 2], "longest_chars": sizes[-1],
            "fixed": [measure_fixed(sections, size) for size in SIZES],
        }
    (ROOT / "results/step01_chunking.json").write_text(json.dumps(out, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
