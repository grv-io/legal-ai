"""Step 0: look at how sure the model is about each digit it writes.

A language model scores every possible next token. We save the real scores for a
few section numbers, to compare how sure it was with how right it was.

Run:  .venv/Scripts/python experiments/step00_next_digit.py
"""

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from legal_ai import llm  # noqa: E402
from step00_no_documents import find_question  # noqa: E402

CASES = [
    ("BNS", "punishment for theft", "303(2)"),
    ("BNS", "punishment for extortion", "308(2)"),
    ("BNS", "punishment for defamation", "356(2)"),
    ("IPC", "punishment for murder", "302"),
]


def main():
    out = []
    for law, topic, truth in CASES:
        body = llm.build_request(find_question(law, topic), max_tokens=8)
        body |= {"logprobs": True, "top_logprobs": 10}
        reply = httpx.post(f"{llm.OLLAMA_URL}/api/chat", json=body, timeout=llm.TIMEOUT_SECONDS)
        reply.raise_for_status()
        digits = []
        for token in reply.json()["logprobs"]:
            if token["token"].isdigit():
                digits.append([
                    {"digit": t["token"], "logprob": round(t["logprob"], 4)}
                    for t in token["top_logprobs"] if t["token"].isdigit()
                ])
            elif digits:
                break  # the number has ended
        out.append({"law": law, "topic": topic, "truth": truth, "digits": digits})
        print(law, topic, "->", "".join(d[0]["digit"] for d in digits))
    (ROOT / "results/step00_digits.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
