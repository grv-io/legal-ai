# Legal-AI

Answers questions about Indian criminal law, picks the IPC or the BNS from the offence
date, and shows the section behind every answer. Work in progress: step 0 of 11.

## Result so far
`qwen3:8b` with no documents, one question per offence for each law:

| Law | Correct section |
|---|---|
| IPC 1860 (old) | 8 of 12 |
| BNS 2023 (new) | 0 of 12 |

In 8 of the 12 BNS answers it gave the correct section from the old law.

## Run it
Needs Python 3.13 and [Ollama](https://ollama.com) with `qwen3:8b`. On Windows:

    py -3.13 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m pytest
    .venv\Scripts\python experiments\step00_no_documents.py --only theft

Without `--only` it runs every question and overwrites `results/step00.json`.
`experiments\step00_next_digit.py` saves how sure the model was of each digit.

The plan is in `docs/design.md`.

This project gives information about the law, not legal advice.
