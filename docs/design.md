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
- **In:** BNS 2023, IPC 1860, English questions.
- **Out of version 1:** court judgments, BNSS, BSA, Hindi, an IPC to BNS
  conversion table, fine-tuning, user accounts.
- **Never:** claim "zero hallucination", give legal advice, copy commercial law books,
  or report a number we did not measure.

## How a question is answered
1. Pick the law in plain code: before 1 July 2024 is IPC, otherwise BNS. If the date is
   missing or could fall on either side, both laws are searched and the page says so.
2. If the question names a section, look it up directly. If it doesn't exist, say so.
3. Rephrase the story in legal words, then search by meaning (vectors) and by exact words
   (BM25), and merge the lists.
4. The model re-orders the top 12. Code adds the punishment section that belongs to a
   definition.
5. The model writes 1 to 3 points, each with a section and an exact quote.
6. Code checks each point: the section was given, the quote is really in it, and every
   number is in the law or in the question. Points that fail are removed.
7. If nothing is left, try once more: with the mistakes listed, or with a wider search.
   After that, say "I don't know".

## Approaches considered
| Approach | For | Against |
|---|---|---|
| **From scratch, LangGraph port at the end (chosen)** | Every part is visible and can be measured alone | More code |
| LangGraph from the start | Quick to set up | Hides the parts being compared |

## Stack
- Python 3.13 in a venv.
- `qwen3:8b` and `qwen3-embedding:0.6b` on Ollama. One LLM interface, so a hosted model
  can replace the local one. `nomic-embed-text` was tried first and scored lower.
- NumPy index by default, Postgres + pgvector when `DATABASE_URL` is set. FastAPI, pytest.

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
- **A real quote can support a wrong conclusion:** the checks prove the words exist, not
  that they fit the story. Measured separately by reading the answers.
- **We write our own test answers:** ask a law student to check 20 to 30.
- **Local model is slow:** test on a small set first.
- **Hosting a model costs money:** the public page replays recorded answers instead.
