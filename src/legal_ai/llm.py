"""The only file that talks to a language model.

Everything else calls ask(). Swapping the local model for a hosted one later
means changing this file and nothing else.
"""

import os

import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("LLM_MODEL", "qwen3:8b")

# Loading the model from disk can take a minute the first time.
TIMEOUT_SECONDS = 180


def build_request(question, system="", temperature=0.0, max_tokens=200, seed=7):
    """Build the JSON body Ollama expects."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": question})
    return {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
            "seed": seed,
        },
    }


def ask(question, **settings):
    """Send one question to the model and return its answer as text."""
    response = httpx.post(
        f"{OLLAMA_URL}/api/chat",
        json=build_request(question, **settings),
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()
