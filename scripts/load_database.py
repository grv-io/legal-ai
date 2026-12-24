"""Put the law and its vectors into Postgres.

Run:  .venv/Scripts/python scripts/load_database.py postgresql://legal:legal@127.0.0.1:5433/legal
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import psycopg  # noqa: E402

from legal_ai.store import load  # noqa: E402
from legal_ai.vector_search import VectorIndex, load_chunks  # noqa: E402

chunks = load_chunks()
index = VectorIndex.build(chunks)
with psycopg.connect(sys.argv[1]) as connection:
    load(connection, chunks, index.vectors)
print(f"Loaded {len(chunks)} chunks.")
