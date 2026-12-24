"""Answer the test questions with three versions of the system and score them.

closed   the model alone, no documents
basic    vector search over both laws, answer from the top 5, nothing checked
full     right law, better search, checks, one retry, refuses when unsure

Run:  .venv/Scripts/python experiments/answers.py full dev
It saves after every question, so you can stop it and run it again to continue.
"""

import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legal_ai.answer import SYSTEM, Point, schema_for  # noqa: E402
from legal_ai.check import check_answer  # noqa: E402
from legal_ai.evalset import load_questions  # noqa: E402
from legal_ai.llm import ask_json  # noqa: E402
from legal_ai.pipeline import Answer, answer_question  # noqa: E402
from legal_ai.search import Searcher  # noqa: E402

TODAY = date(2026, 12, 25)
BASIC = dict(law_filter=False, lookup=False, use_keywords=False, use_rephrase=False, use_rerank=False,
             companions=False,
             retry=False, check=False)
CLOSED_SYSTEM = SYSTEM.replace(
    "Use ONLY the sections given. Never use your own memory of the law.",
    "The two criminal codes are the IPC (offences up to 30 June 2024) and the BNS (from 1 July 2024). "
    "No sections are given, so answer from memory and quote the section as you remember it.")


def closed_book(question):
    reply = ask_json(question, schema_for(None), system=CLOSED_SYSTEM, max_tokens=700) or {"can_answer": False, "points": []}
    points = [Point(**p) for p in reply["points"]] if reply["can_answer"] else []
    for p in points:
        p.section = p.section.replace(" ", "-")
    return Answer(question, "answered" if points else "refused", points=points, sources=[p.section for p in points])


def summarise(rows, questions):
    by_id = {q.id: q for q in questions}
    can = [r for r in rows if by_id[r["id"]].sections]
    cannot = [r for r in rows if not by_id[r["id"]].sections]
    answered = [r for r in can if r["status"] == "answered"]
    points = [p for r in rows for p in r["points"]]

    def share(part, whole):
        return round(100 * len(part) / len(whole), 1) if whole else None

    def cited(r):
        return {p["section"] for p in r["points"]}

    def is_wrong_law(r):
        q = by_id[r["id"]]
        return q.act and any(not c.startswith(q.act) for c in cited(r))

    return {
        "questions": len(rows),
        "answerable": len(can),
        "right_section_percent": share([r for r in can if cited(r) & set(by_id[r["id"]].sections)], can),
        "right_section_first_percent": share(
            [r for r in can if r["points"] and r["points"][0]["section"] in by_id[r["id"]].sections], can),
        "wrong_law_percent": share([r for r in answered if is_wrong_law(r)], answered),
        "wrongly_refused_percent": share([r for r in can if r["status"] == "refused"], can),
        "unanswerable": len(cannot),
        "correctly_refused_percent": share([r for r in cannot if r["status"] == "refused"], cannot),
        "points_shown": len(points),
        "points_without_proof_percent": share([p for p in points if p["problems"]], points),
        "seconds_per_question": round(sum(r["seconds"] for r in rows) / len(rows), 1),
    }


def main():
    version, split = sys.argv[1], sys.argv[2]
    limit = float(sys.argv[3]) if len(sys.argv) > 3 else float("inf")      # stop after this many seconds
    path = ROOT / f"results/answers_{version}_{split}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"] if path.exists() else []
    questions = load_questions(split)
    done = {r["id"] for r in rows}
    searcher = None if version == "closed" else Searcher()
    began = time.time()
    for q in questions:
        if q.id in done:
            continue
        if time.time() - began > limit:
            break
        start = time.time()
        if version == "closed":
            answer = closed_book(q.question)
        else:
            answer = answer_question(q.question, searcher, today=TODAY, **(BASIC if version == "basic" else {}))
        if version != "full":
            check_answer(answer.points, answer.sources, q.question)     # record the problems, but still show the points
        row = answer.as_dict() | {"id": q.id, "kind": q.kind, "seconds": round(time.time() - start, 1)}
        rows.append(row)
        report = {"summary": summarise(rows, questions), "rows": rows}
        path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        print(q.id, answer.status, [p.section for p in answer.points], "wanted", q.sections, f"{row['seconds']}s", flush=True)
    print(json.dumps(summarise(rows, questions), indent=1))


if __name__ == "__main__":
    main()
