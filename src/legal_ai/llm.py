"""The only file that talks to a language model.

Everything else calls ask(). By default that is a local model in Ollama. Set LLM_API_URL and
LLM_API_KEY to use any hosted service that speaks the common "chat completions" format.
"""

import json
import os

import httpx

# Not "localhost": on Windows that tries IPv6 first and wastes two seconds per call.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.getenv("LLM_MODEL", "qwen3:8b")
HOSTED_URL = os.getenv("LLM_API_URL", "")          # for example https://example.com/v1
HOSTED_KEY = os.getenv("LLM_API_KEY", "")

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


def build_hosted_request(question, system="", temperature=0.0, max_tokens=200, seed=7, schema=None):
    """The same request in the format most hosted services use."""
    ollama = build_request(question, system)
    body = {"model": MODEL, "messages": ollama["messages"], "temperature": temperature,
            "max_tokens": max_tokens, "seed": seed}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
    return body


def ask(question, **settings):
    """Send one question to the model and return its answer as text."""
    if HOSTED_URL:
        response = CLIENT.post(
            f"{HOSTED_URL}/chat/completions",
            json=build_hosted_request(question, **settings),
            headers={"Authorization": f"Bearer {HOSTED_KEY}"},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    response = CLIENT.post(
        f"{OLLAMA_URL}/api/chat",
        json=build_request(question, **settings),
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def unload():
    """Take the local model out of memory. Its server keeps old prompts and can grow to 16 GB."""
    CLIENT.post(f"{OLLAMA_URL}/api/generate", json={"model": MODEL, "keep_alive": 0})


def ask_json(question, schema, **settings):
    """Ask for an answer in a fixed JSON shape. Returns None if it was cut off or broken."""
    try:
        return json.loads(ask(question, schema=schema, **settings))
    except json.JSONDecodeError:
        return None
