"""Keep the law, its vectors and a log of questions in Postgres.

PgVectorIndex has the same search() as the in-memory index, so the rest of the code
doesn't know or care which one it is using.
"""

import json

import psycopg

from .chunk import Chunk
from .embed import embed_query

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS chunks (
    id         text PRIMARY KEY,
    section_id text NOT NULL,
    act        text NOT NULL,
    text       text NOT NULL,
    embedding  vector({dim}) NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_act ON chunks (act);
CREATE TABLE IF NOT EXISTS questions (
    id         bigserial PRIMARY KEY,
    asked_at   timestamptz NOT NULL DEFAULT now(),
    status     text NOT NULL,
    seconds    real NOT NULL,
    law        text[] NOT NULL,
    sources    text[] NOT NULL,
    cited      text[] NOT NULL,
    trace      jsonb NOT NULL
);
"""


def to_sql(vector):
    """pgvector reads vectors written as "[0.1,0.2]"."""
    return "[" + ",".join(f"{x:.7g}" for x in vector) + "]"


def load(connection, chunks, vectors):
    """Create the tables and fill them. Safe to run again: it replaces the chunks."""
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute(SCHEMA.format(dim=vectors.shape[1]))
        cursor.execute("TRUNCATE chunks")
        cursor.executemany(
            "INSERT INTO chunks VALUES (%s, %s, %s, %s, %s)",
            [(c.id, c.section_id, c.section_id.split("-")[0], c.text, to_sql(v)) for c, v in zip(chunks, vectors)],
        )


class PgVectorIndex:
    def __init__(self, pool, model):
        self.pool, self.model = pool, model

    def search(self, text, k=10, acts=None):
        # <=> is cosine distance, so 1 - distance is cosine similarity.
        # DISTINCT ON keeps each section's closest chunk.
        query = """
            SELECT id, section_id, text, 1 - distance FROM (
                SELECT DISTINCT ON (section_id) id, section_id, text, embedding <=> %(v)s::vector AS distance
                FROM chunks WHERE act = ANY(%(acts)s)
                ORDER BY section_id, distance
            ) AS best ORDER BY distance LIMIT %(k)s"""
        values = {"v": to_sql(embed_query(text, self.model)), "acts": acts or ["BNS", "IPC"], "k": k}
        with self.pool.connection() as connection:
            rows = connection.execute(query, values).fetchall()
        return [(Chunk(id=i, section_id=s, text=t), score) for i, s, t, score in rows]


def log_question(pool, answer, seconds):
    """Record how the answer went. The question itself isn't kept: it may describe a real crime."""
    with pool.connection() as connection:
        connection.execute(
            "INSERT INTO questions (status, seconds, law, sources, cited, trace) VALUES (%s, %s, %s, %s, %s, %s)",
            (answer.status, seconds, answer.law, answer.sources, [p.section for p in answer.points],
             json.dumps([t["step"] for t in answer.trace])),
        )
