"""The web API.

Run:  .venv/Scripts/python -m uvicorn legal_ai.api:app --app-dir src
"""

import json
import os
import queue
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .answer import section_by_id
from .embed import EMBED_MODEL
from .pipeline import answer_question
from .search import Searcher

WEB = Path(__file__).resolve().parents[2] / "web"
DATABASE_URL = os.getenv("DATABASE_URL", "")
QUESTIONS_PER_MINUTE = 6

state = {}
recent = defaultdict(deque)             # address -> times of its last questions
one_at_a_time = threading.Lock()        # a laptop GPU can only run one answer at a time


@asynccontextmanager
async def lifespan(app):
    """Load the index once at startup, not on every request."""
    if DATABASE_URL:
        from psycopg_pool import ConnectionPool

        from .store import PgVectorIndex
        state["pool"] = ConnectionPool(DATABASE_URL, min_size=1, max_size=4, open=True)
        state["searcher"] = Searcher(vectors=PgVectorIndex(state["pool"], EMBED_MODEL))
    else:
        state["searcher"] = Searcher()
    yield
    if "pool" in state:
        state.pop("pool").close()


app = FastAPI(title="Legal-AI", lifespan=lifespan)


class Ask(BaseModel):
    question: str = Field(min_length=5, max_length=600)
    offence_date: date | None = None


def check_rate(address, now=None):
    now = now or time.monotonic()
    times = recent[address]
    while times and now - times[0] > 60:
        times.popleft()
    if len(times) >= QUESTIONS_PER_MINUTE:
        raise HTTPException(429, "Too many questions. Please wait a minute.")
    times.append(now)


def section_as_dict(section):
    return {"id": section.id, "act": section.act, "number": section.number, "title": section.title,
            "text": section.text, "page": section.page, "valid_from": section.valid_from,
            "valid_to": section.valid_to, "notes": section.notes}


@app.get("/api/health")
def health():
    return {"ok": True, "database": bool(DATABASE_URL)}


@app.get("/api/section/{section_id}")
def get_section(section_id: str):
    section = section_by_id(section_id.upper())
    if section is None:
        raise HTTPException(404, "There is no such section.")
    return section_as_dict(section)


@app.post("/api/ask")
def ask(body: Ask, request: Request):
    """Stream one JSON object per line: each step as it happens, then the answer."""
    check_rate(request.client.host if request.client else "unknown")
    events = queue.Queue()

    def work():
        try:
            with one_at_a_time:
                start = time.monotonic()
                answer = answer_question(
                    body.question, state["searcher"],
                    offence_date=body.offence_date.isoformat() if body.offence_date else None,
                    on_step=lambda entry: events.put({"type": "step", **entry}),
                )
                seconds = round(time.monotonic() - start, 1)
            cited = [section_by_id(i) for i in dict.fromkeys(p.section for p in answer.points)]
            events.put({"type": "answer", "seconds": seconds, **answer.as_dict(),
                        "sections": [section_as_dict(s) for s in cited]})
            save_log(answer, seconds)
        except httpx.HTTPError:
            events.put({"type": "error", "message": "The language model isn't reachable. Is Ollama running?"})
        except Exception:
            events.put({"type": "error", "message": "Something went wrong on our side."})
            raise
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()
    lines = (json.dumps(event, ensure_ascii=False) + "\n" for event in iter(events.get, None))
    return StreamingResponse(lines, media_type="application/x-ndjson")


def save_log(answer, seconds):
    if "pool" in state:
        from .store import log_question
        log_question(state["pool"], answer, seconds)


if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
