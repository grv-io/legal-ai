"""Turn text into vectors with a local embedding model."""

import os

import numpy as np

from .llm import CLIENT, OLLAMA_URL

EMBED_MODEL = os.getenv("EMBED_MODEL", "qwen3-embedding:0.6b")
BATCH = 32

# Each model was trained with its own hint in front of the text. Leaving it out lowers quality.
QUERY_HINT = {
    "nomic-embed-text": "search_query: ",
    "qwen3-embedding:0.6b": "Instruct: Given a question about Indian criminal law, retrieve the section of law that answers it\nQuery: ",
}
DOCUMENT_HINT = {"nomic-embed-text": "search_document: ", "qwen3-embedding:0.6b": ""}


# One question embeds in 0.1 s on the CPU. That leaves the graphics card to the language model.
ON_CPU = {"num_gpu": 0, "num_ctx": 1024}


def embed(texts, model=EMBED_MODEL, options=None):
    """One vector per text, each scaled to length 1."""
    vectors = []
    for start in range(0, len(texts), BATCH):
        response = CLIENT.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": model, "input": texts[start:start + BATCH], "options": options or {}},
        )
        response.raise_for_status()
        vectors.extend(response.json()["embeddings"])
    return normalise(np.array(vectors, dtype=np.float32))


def normalise(matrix):
    """Scale every row to length 1, so a dot product is the cosine similarity."""
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.maximum(lengths, 1e-12)


def embed_documents(texts, model=EMBED_MODEL):
    return embed([DOCUMENT_HINT.get(model, "") + t for t in texts], model)


def embed_query(text, model=EMBED_MODEL):
    return embed([QUERY_HINT.get(model, "") + text], model, ON_CPU)[0]
