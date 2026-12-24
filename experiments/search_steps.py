"""Score the search after each step, on the same questions.

Run:  .venv/Scripts/python experiments/search_steps.py dev
Settings were chosen on "dev". "test" is only for reporting.
"""

import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legal_ai.evalset import load_questions  # noqa: E402
from legal_ai.metrics import score_search  # noqa: E402
from legal_ai.search import Searcher  # noqa: E402

OFF = dict(law_filter=False, lookup=False, use_keywords=False, use_rephrase=False, use_rerank=False, companions=False)
STEPS = [
    ("nomic", "Step 3: vectors, nomic-embed-text", "nomic-embed-text", {}),
    ("vectors", "Step 3: vectors, qwen3-embedding", "qwen3-embedding:0.6b", {}),
    ("law", "Step 5: + right law, + lookup", "qwen3-embedding:0.6b", dict(law_filter=True, lookup=True)),
    ("keywords", "Step 6: + keyword search", "qwen3-embedding:0.6b", dict(law_filter=True, lookup=True, use_keywords=True)),
    ("rephrase", "Step 6: + legal rephrasing", "qwen3-embedding:0.6b", dict(law_filter=True, lookup=True, use_keywords=True, use_rephrase=True)),
    ("rephrase_only", "Step 6: rephrasing, no keywords", "qwen3-embedding:0.6b", dict(law_filter=True, lookup=True, use_rephrase=True)),
    ("rerank", "Step 6: + model re-orders", "qwen3-embedding:0.6b", dict(law_filter=True, lookup=True, use_keywords=True, use_rephrase=True, use_rerank=True)),
    ("companions", "Step 6: + matching punishment", "qwen3-embedding:0.6b", dict(law_filter=True, lookup=True, use_keywords=True, use_rephrase=True, use_rerank=True, companions=True)),
]


def main():
    split = sys.argv[1]
    only = sys.argv[2:]
    path = ROOT / f"results/search_{split}.json"
    report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    questions = load_questions(split, answerable=True)
    searchers = {}
    for key, label, model, extra in STEPS:
        if only and key not in only:
            continue
        searcher = searchers.setdefault(model, None) or Searcher(model=model)
        searchers[model] = searcher
        start = time.time()

        def search(q):
            found = searcher.search(q.question, k=10, today=date(2026, 12, 25), **{**OFF, **extra})
            return [c.section_id for c in found.chunks]

        scores = score_search(search, questions)
        seconds = round((time.time() - start) / len(questions), 2)
        report[key] = {"label": label, "seconds_per_question": seconds, **scores}
        o = scores["overall"]
        print(f"{label:36} MRR {o['mrr']:.3f}  @1 {o['recall@1']:5}  @3 {o['recall@3']:5}  @5 {o['recall@5']:5}  @10 {o['recall@10']:5}  {seconds}s", flush=True)
        path.write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
