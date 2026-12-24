"""The API, and the Postgres index when a database is available.

The database tests run only if TEST_DATABASE_URL is set. GitHub Actions sets it.
"""

import json
import os

import numpy as np
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from legal_ai import api, store
from legal_ai.answer import Point
from legal_ai.chunk import Chunk
from legal_ai.embed import normalise
from legal_ai.pipeline import Answer
from legal_ai.vector_search import VectorIndex

POINT = Point("Theft can bring up to 3 years in jail.", "BNS-303", "which may extend to three years")


@pytest.fixture
def client(monkeypatch):
    def fake_answer(question, searcher, on_step=None, **options):
        on_step({"step": "law", "detail": "date"})
        return Answer(question, "answered", points=[POINT], law=["BNS"], sources=["BNS-303"])

    monkeypatch.setattr(api, "Searcher", lambda **options: object())
    monkeypatch.setattr(api, "answer_question", fake_answer)
    api.recent.clear()
    with TestClient(api.app) as c:
        yield c


def test_ask_streams_steps_then_the_answer(client):
    reply = client.post("/api/ask", json={"question": "Someone stole my phone"})
    events = [json.loads(line) for line in reply.text.splitlines()]
    assert [e["type"] for e in events] == ["step", "answer"]
    assert events[-1]["sections"][0]["id"] == "BNS-303"


@pytest.mark.parametrize("body", [{"question": "hi"}, {"question": "     "}, {"question": "x" * 601}, {},
                                  {"question": "Someone stole my phone", "offence_date": "31-31-2024"}])
def test_bad_input_is_refused(client, body):
    assert client.post("/api/ask", json=body).status_code == 422


def test_section_page(client):
    assert client.get("/api/section/bns-103").json()["title"] == "Punishment for murder"
    assert client.get("/api/section/bns-999").status_code == 404


def test_model_errors_are_reported_in_plain_words(client, monkeypatch):
    def broken(*args, **options):
        raise api.httpx.ConnectError("down")
    monkeypatch.setattr(api, "answer_question", broken)
    event = json.loads(client.post("/api/ask", json={"question": "Someone stole my phone"}).text)
    assert event["type"] == "error" and "Ollama" in event["message"]


def test_too_many_questions():
    api.recent.clear()
    for _ in range(api.QUESTIONS_PER_MINUTE):
        api.check_rate("1.2.3.4", now=100)
    with pytest.raises(HTTPException):
        api.check_rate("1.2.3.4", now=101)
    api.check_rate("1.2.3.4", now=200)          # a minute later it's fine again
    api.check_rate("5.6.7.8", now=201)          # others aren't affected
    api.check_rate("9.9.9.9", now=300)
    assert list(api.recent) == ["9.9.9.9"]      # old visitors are forgotten


def test_a_full_waiting_room_says_try_again(client):
    for _ in range(api.MAX_WAITING):
        api.waiting_room.acquire()
    try:
        assert client.post("/api/ask", json={"question": "Someone stole my phone"}).status_code == 503
        assert client.get("/api/health").status_code == 200
    finally:
        for _ in range(api.MAX_WAITING):
            api.waiting_room.release()


def test_the_place_in_the_waiting_room_is_given_back(client):
    for i in range(api.MAX_WAITING + 2):
        api.recent.clear()
        assert client.post("/api/ask", json={"question": "Someone stole my phone"}).status_code == 200


needs_database = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="no database")


@pytest.fixture
def pool(monkeypatch):
    from psycopg_pool import ConnectionPool
    with ConnectionPool(os.environ["TEST_DATABASE_URL"], open=True) as p:
        yield p


@needs_database
def test_postgres_and_numpy_agree(pool, monkeypatch):
    random = np.random.default_rng(1)
    chunks = [Chunk(f"{'BNS' if i % 2 else 'IPC'}-{i // 3}#{i}", f"{'BNS' if i % 2 else 'IPC'}-{i // 3}", f"text {i}") for i in range(300)]
    vectors = normalise(random.normal(size=(300, 1024)).astype(np.float32))
    query = normalise(random.normal(size=(1, 1024)).astype(np.float32))[0]
    monkeypatch.setattr(store, "embed_query", lambda text, model: query)
    monkeypatch.setattr("legal_ai.vector_search.embed_query", lambda text, model: query)
    with pool.connection() as connection:
        store.load(connection, chunks, vectors)
        store.load(connection, chunks, vectors)         # loading twice must not double the rows
    for acts in (None, ["BNS"], ["IPC"]):
        ours = VectorIndex(chunks, vectors).search("q", 20, acts)
        theirs = store.PgVectorIndex(pool, "m").search("q", 20, acts)
        assert [c.id for c, _ in ours] == [c.id for c, _ in theirs]
        assert np.allclose([s for _, s in ours], [s for _, s in theirs], atol=1e-4)


@needs_database
def test_the_log_does_not_keep_the_question(pool):
    store.log_question(pool, Answer("my secret story", "answered", points=[POINT], law=["BNS"], sources=["BNS-303"]), 1.5)
    with pool.connection() as connection:
        row = connection.execute("SELECT questions::text, cited FROM questions ORDER BY id DESC LIMIT 1").fetchone()
    assert "secret" not in row[0] and row[1] == ["BNS-303"]
