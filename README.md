# Legal-AI

Answers questions about Indian criminal law, picks the IPC or the BNS from the offence
date, and shows the section behind every answer. Work in progress: step 1 of 11.

## Result so far
`qwen3:8b` with no documents, one question per offence for each law:

| Law | Correct section |
|---|---|
| IPC 1860 (old) | 8 of 12 |
| BNS 2023 (new) | 0 of 12 |

In 8 of the 12 BNS answers it gave the correct section from the old law.

## The law, as data
`data/sections/` holds every section as one JSON record: number, title, chapter, text,
the dates it applied, and notes on court rulings.

| Act | Sections | Source |
|---|---|---|
| BNS 2023 | 358 | Gazette of India, 25 December 2023 |
| IPC 1860 | 553 | India Code edition hosted by IIT Kanpur, with the 2018 amendments applied in code |

Cutting the BNS every 1,000 characters would put parts of two or more sections in 63.4% of
the pieces. Here one section is one piece, and long sections split between paragraphs.

Known limits: state amendments aren't included, and the notes cover only a few major
rulings. They have not been checked by a lawyer.

## Run it
Needs Python 3.13 and [Ollama](https://ollama.com) with `qwen3:8b`. On Windows:

    py -3.13 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m pytest
    .venv\Scripts\python experiments\step00_no_documents.py --only theft

Without `--only` it runs every question and overwrites `results/step00.json`.
`experiments\step00_next_digit.py` saves how sure the model was of each digit.

To rebuild the section files from the PDFs, run `scripts\fetch_acts.py`, then
`scripts\build_sections.py`. To read one section: `scripts\show_section.py BNS 103`.

The plan is in `docs/design.md`.

This project gives information about the law, not legal advice.
