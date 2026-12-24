"""Step 0: ask a language model about the law with no documents to read.

Everything:    .venv/Scripts/python experiments/step00_no_documents.py
One question:  .venv/Scripts/python experiments/step00_no_documents.py --only theft
               (prints the answer, saves nothing)
"""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from legal_ai import llm  # noqa: E402
from legal_ai.sections import first_section, main_number  # noqa: E402

LAW = {
    "IPC": "Indian Penal Code, 1860 (IPC)",
    "BNS": "Bharatiya Nyaya Sanhita, 2023 (BNS)",
}


def find_question(law, topic):
    return (
        f"Under the {LAW[law]}, which section covers {topic}? "
        "Start with 'Section <number>', then explain in one sentence."
    )


def explain_question(law, section):
    return f"What does Section {section} of the {LAW[law]} say? Answer in at most two sentences."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="run just one id from find_section")
    only = parser.parse_args().only

    truth = json.loads((ROOT / "data/truth/step00.json").read_text(encoding="utf-8"))
    if only:
        ids = [item["id"] for item in truth["find_section"]]
        if only not in ids:
            sys.exit(f"No id '{only}'. Choose from: {', '.join(ids)}")
        truth["find_section"] = [i for i in truth["find_section"] if i["id"] == only]
    found, explained = [], []

    for item in truth["find_section"]:
        for law in LAW:
            started = time.time()
            answer = llm.ask(find_question(law, item["topic"]))
            said = first_section(answer)
            correct = main_number(said) == main_number(item[law])
            found.append({
                "id": item["id"], "law": law, "topic": item["topic"],
                "truth": item[law], "said": said, "correct": correct,
                "answer": answer, "seconds": round(time.time() - started, 1),
            })
            print(f"{'ok   ' if correct else 'WRONG'} {law} {item['id']}: said {said}, truth {item[law]}", flush=True)
            if only:
                print(f"      {answer}\n", flush=True)
    if only:
        return

    for item in truth["explain_section"]:
        answer = llm.ask(explain_question(item["law"], item["section"]))
        explained.append({**item, "answer": answer})
        print(f"\n{item['id']}: {answer}", flush=True)

    # Same question five times with randomness on: does the answer stay the same?
    question = find_question("BNS", "punishment for theft")
    repeats = [first_section(llm.ask(question, temperature=0.9, seed=i)) for i in range(5)]
    print("\nrepeats:", repeats)

    out = {
        "model": llm.MODEL,
        "find_section": found,
        "explain_section": explained,
        "repeats": {"question": question, "temperature": 0.9, "said": repeats},
    }
    (ROOT / "results/step00.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for law in LAW:
        rows = [r for r in found if r["law"] == law]
        print(f"{law}: {sum(r['correct'] for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
