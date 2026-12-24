"""The only file that talks to a language model.

Everything else calls ask(). Swapping the local model for a hosted one later
means changing this file and nothing else.
"""

import json
import os

import httpx

# Not "localhost": on Windows that tries IPv6 first and wastes two seconds per call.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.getenv("LLM_MODEL", "qwen3:8b")

# How much text the model can see at once: our prompt plus its answer.
CONTEXT_TOKENS = 6144

# Loading the model from disk can take a minute the first time.
TIMEOUT_SECONDS = 180

# One client for the whole program. Making a new one for every call costs half a second.
CLIENT = httpx.Client(timeout=TIMEOUT_SECONDS)


def build_request(question, system="", temperature=0.0, max_tokens=200, seed=7, schema=None):
    """Build the JSON body Ollama expects.

    With a schema, Ollama only lets the model write JSON of that shape.
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": question})
    body = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
            "seed": seed,
            "num_ctx": CONTEXT_TOKENS,
        },
    }
    if schema:
        body["format"] = schema
    return body


def ask(question, **settings):
    """Send one question to the model and return its answer as text."""
    response = CLIENT.post(
        f"{OLLAMA_URL}/api/chat",
        json=build_request(question, **settings),
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def ask_json(question, schema, **settings):
    """Ask for an answer in a fixed JSON shape. Returns None if it was cut off or broken."""
    try:
        return json.loads(ask(question, schema=schema, **settings))
    except json.JSONDecodeError:
        return None
