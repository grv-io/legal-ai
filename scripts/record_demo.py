"""Turn saved test answers into web/demo.json, so the page works without a model.

These are real answers from the full system, good and bad, taken from results/answers_full_test.json.

Run:  .venv/Scripts/python scripts/record_demo.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legal_ai.answer import section_by_id  # noqa: E402
from legal_ai.api import section_as_dict  # noqa: E402

rows = json.loads((ROOT / "results/answers_full_test.json").read_text(encoding="utf-8"))["rows"]
demo = []
for row in rows:
    cited = [section_by_id(i) for i in dict.fromkeys(p["section"] for p in row["points"])]
    answer = {k: row[k] for k in ("question", "status", "message", "points", "removed", "warnings", "law", "law_reason",
                                  "sources", "trace", "seconds")}
    events = [{"type": "step", **step} for step in row["trace"]]
    events.append({"type": "answer", **answer, "sections": [section_as_dict(s) for s in cited]})
    demo.append({"question": row["question"], "offence_date": None, "events": events})
path = ROOT / "web/demo.json"
path.write_text(json.dumps(demo, ensure_ascii=False), encoding="utf-8", newline="\n")
print(f"{len(demo)} recorded answers, {path.stat().st_size // 1000} KB")
