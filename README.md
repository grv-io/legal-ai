# Legal-AI

[![tests](https://github.com/grv-io/legal-ai/actions/workflows/tests.yml/badge.svg)](https://github.com/grv-io/legal-ai/actions/workflows/tests.yml)

India replaced its criminal code on 1 July 2024. Older offences still fall under the IPC,
newer ones under the BNS, and language models mix the two up.

Describe what happened in everyday words. Legal-AI picks the law for that date, finds the
sections, and answers with an exact quote behind every point. If it can't prove an answer,
it says so.

**[Demo with recorded answers](https://grv-io.github.io/legal-ai/)** (real answers from the
test below, including the wrong ones)

## Results
67 questions kept apart from tuning, with one exception: the date rules were checked against
all 110 questions. 57 can be answered from the two codes and 10
can't. Everything runs on a laptop with `qwen3:8b`.

| | Model alone | Basic RAG | Full system |
|---|---|---|---|
| Cites the right section | 20.2% | 51.8% | 72.8% |
| Dated answers that cite the wrong law | 21.6% | 85.7% | 2.0% |
| Points without real proof | 98.9% | 7.1% | 0.0% |
| Refuses questions it can't answer | 40.0% | 90.0% | 90.0% |

The full system shows no unproven points because it removes them, so that row is by design.

**A right section is not a right answer.** Read one by one, 28 of 57 answers (49%) state
the key fact, such as the correct maximum jail term. Three cite the right section with the
wrong term. Don't rely on this for a real case.

### What each search step adds
Share of the needed sections found in the top 5:

| Search | Practice questions | Final questions |
|---|---|---|
| Vectors, `nomic-embed-text` | 45.9% | 34.2% |
| Vectors, `qwen3-embedding:0.6b` | 58.1% | 53.5% |
| + right law for the date, direct section lookup | 74.3% | 71.1% |
| + keyword search (BM25) | 67.6% | 67.5% |
| + story rephrased in legal words | 89.2% | 70.2% |
| + model re-orders the top 12 | 93.2% | 77.2% |
| + punishment section added to its definition | 97.3% | 78.1% |

- Rules were written after reading mistakes on the practice questions, so that column
  flatters the system. The final column is the one to trust.
- Keyword search didn't clearly help. With the raw story it lowered the score on both sets.
- Choosing the law takes plain date rules and no AI. It is one of the largest gains.
- The retry didn't rescue any answer. It ran on 7 of the 67 final questions and all 7 were still
  refused, 6 of them correctly.

## How it works
1. **Law:** date rules pick the IPC, the BNS, or both when the date is unclear.
2. **Search:** the story is rephrased in legal words, searched by meaning and by keywords,
   merged with rank fusion, and re-ordered by the model.
3. **Write:** the model writes 1 to 3 points for each law. It can only cite sections it was given.
4. **Check:** code confirms each quote is in the section, and that jail terms, fines and
   words like "death" or "at least" are there too. Points that fail are removed.
5. **Retry once, then refuse.**

`src/legal_ai/pipeline.py` is the hand-written flow. `graph.py` is the same flow in LangGraph,
and the tests check that both behave the same. More in [docs/design.md](docs/design.md).

## Known limits
- The test answers were written and cross-checked by language models that read the Acts. No
  lawyer has checked them.
- The checks prove that words are in the law, not that the section fits the story.
- State amendments, court procedure and other laws aren't covered. Notes on court rulings
  cover only a few major cases.
- An answer takes about 20 seconds on a laptop, one at a time.

## Run it
Needs Python 3.13 and [Ollama](https://ollama.com). On Windows:

    ollama pull qwen3:8b
    ollama pull qwen3-embedding:0.6b
    py -3.13 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m pytest
    .venv\Scripts\python -m uvicorn legal_ai.api:app --app-dir src

Then open http://127.0.0.1:8000. The first start embeds the law, which takes a minute or two.

**With Postgres and pgvector:** run `docker compose up -d`, then
`scripts\load_database.py postgresql://legal:legal@127.0.0.1:5433/legal`, and set
`DATABASE_URL` to the same address. Questions are never stored, only how each answer went.

**With a hosted model:** set `LLM_API_URL`, `LLM_API_KEY` and `LLM_MODEL` for any service with
the common chat completions format. This path is tested with a fake server only.

**Repeat the experiments:** `experiments\search_steps.py test` and
`experiments\answers.py full test`.

## Data
| Act | Sections | Source |
|---|---|---|
| BNS 2023 | 358 | Gazette of India, 25 December 2023 |
| IPC 1860 | 553 | India Code edition hosted by IIT Kanpur, with the 2018 amendments applied in code |

This project gives information about the law, not legal advice.
