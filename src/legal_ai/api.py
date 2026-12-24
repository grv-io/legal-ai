"""The web API.

Run:  .venv/Scripts/python -m uvicorn legal_ai.api:app --app-dir src
"""

import asyncio
import json
import logging
import os
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .answer import section_by_id
from .embed import EMBED_MODEL
from .pipeline import answer_question
from .search import Searcher

WEB = Path(__file__).resolve().parents[2] / "web"
DATABASE_URL = os.getenv("DATABASE_URL", "")
QUESTIONS_PER_MINUTE = 6
MAX_WAITING = 8

log = logging.getLogger("legal_ai")

state = {}
recent = {}                             # address -> times of its last questions
one_at_a_time = threading.Lock()        # a laptop GPU can only run one answer at a time
waiting_room = threading.BoundedSemaphore(MAX_WAITING)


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
    model_config = ConfigDict(str_strip_whitespace=True)       # five spaces is not a question

    question: str = Field(min_length=5, max_length=600)
    offence_date: date | None = None


def check_rate(address, now=None):
    now = now or time.monotonic()
    for other in [a for a, times in recent.items() if now - times[-1] > 60]:
        del recent[other]               # forget visitors who have left
    times = recent.setdefault(address, deque())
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


class Cancelled(Exception):
    """The visitor closed the page."""


@app.post("/api/ask")
async def ask(body: Ask, request: Request):
    """Stream one JSON object per line: each step as it happens, then the answer.

    The work runs in its own thread. This function only passes messages on, so visitors who
    are waiting don't hold up the rest of the site.
    """
    check_rate(request.client.host if request.client else "unknown")
    if not waiting_room.acquire(blocking=False):
        raise HTTPException(503, "Too many people are asking right now. Please try again in a minute.")
    loop, events, gone = asyncio.get_running_loop(), asyncio.Queue(), threading.Event()

    def send(event):
        loop.call_soon_threadsafe(events.put_nowait, event)

    def on_step(entry):
        if gone.is_set():
            raise Cancelled
        send({"type": "step", **entry})

    def work():
        try:
            with one_at_a_time:
                if gone.is_set():
                    raise Cancelled
                start = time.monotonic()
                answer = answer_question(
                    body.question, state["searcher"],
                    offence_date=body.offence_date.isoformat() if body.offence_date else None,
                    on_step=on_step,
                )
                seconds = round(time.monotonic() - start, 1)
            cited = [section_by_id(i) for i in dict.fromkeys(p.section for p in answer.points)]
            send({"type": "answer", "seconds": seconds, **answer.as_dict(),
                  "sections": [section_as_dict(s) for s in cited]})
            save_log(answer, seconds)
        except Cancelled:
            pass
        except httpx.HTTPError:
            send({"type": "error", "message": "The language model isn't reachable. Is Ollama running?"})
        except Exception:
            log.exception("Could not answer a question")
            send({"type": "error", "message": "Something went wrong on our side."})
        finally:
            waiting_room.release()
            send(None)

    async def lines():
        try:
            while (event := await events.get()) is not None:
                yield json.dumps(event, ensure_ascii=False) + "\n"
        finally:
            gone.set()

    threading.Thread(target=work, daemon=True).start()
    return StreamingResponse(lines(), media_type="application/x-ndjson")


def save_log(answer, seconds):
    if "pool" in state:
        from .store import log_question
        log_question(state["pool"], answer, seconds)


if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
