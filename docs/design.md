# Legal-AI: design

25 Dec 2026.

## Why
Ask a language model about India's new criminal law and it may quote the old one, with
full confidence. This app answers questions on Indian criminal law, picks IPC or BNS from
the offence date, and proves every answer with the exact section.

## Done means
- A live demo that gives cited answers, or says "I don't know".
- A results table showing what each added part did to the scores, including failures.

## Scope
- **In:** BNS 2023, IPC 1860, IPC-BNS mapping, English questions.
- **Out of version 1:** court judgments, BNSS, BSA, Hindi, fine-tuning, user accounts.
- **Never:** claim "zero hallucination", give legal advice, copy commercial law books,
  or report a number we did not measure.

## How a question is answered
1. Understand: pull out the topic and offence date. No date: ask, or show both laws.
2. Pick the law in plain code: before 1 July 2024 is IPC, otherwise BNS. An offence that
   continues across that date is flagged, not guessed.
3. Search by meaning (vectors) and exact words (BM25).
4. Rerank and keep about 5 sections.
5. Too weak: rewrite the query and retry once, then say "I don't know".
6. Answer using only those sections.
7. Verify: code checks the section exists and fits the date; an LLM checks support.

## Approaches considered
| Approach | For | Against |
|---|---|---|
| **From scratch, LangGraph port at the end (chosen)** | Every part is visible and can be measured alone | More code |
| LangGraph from the start | Quick to set up | Hides the parts being compared |

## Stack
- Python 3.13 in a venv.
- `qwen3:8b` and `nomic-embed-text` on Ollama. One LLM interface, so a hosted free-tier
  model can replace the local one at deployment.
- NumPy index first, Postgres + pgvector from step 9. FastAPI, pytest.

## Steps
| # | Build |
|---|---|
| 0 | Setup, LLM with no documents |
| 1 | Law PDFs to clean, labelled sections |
| 2 | About 100 test questions |
| 3 | Embeddings and vector search |
| 4 | First cited answer (basic RAG) |
| 5 | Date and law picker |
| 6 | BM25, hybrid search, reranking |
| 7 | Retry loop, "I don't know" |
| 8 | Citation checker |
| 9 | FastAPI, Postgres/pgvector, tests |
| 10 | App web page, deploy |
| 11 | README, LangGraph port |

From step 4 the same test set runs after every change. Parts that do not help are
dropped and the reason is written down. Questions used for tuning are kept apart from
the ones used for final scores.

## Risks
- **PDF text is messy:** check section counts (IPC has inserted and repealed sections, so
  511 is not the number of entries) and read a sample by hand.
- **Mapping table errors:** spot-check against the Acts.
- **We write our own test answers:** ask a law student to check 20 to 30.
- **Local model is slow:** test on a small set first.
- **Free-tier limits change:** check them at step 10, and rate-limit the demo.
