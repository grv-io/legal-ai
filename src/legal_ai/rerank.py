"""Let the language model re-order the search results.

Search compares a question with each chunk separately. Here the model reads the question and
the candidates together, which is slower but catches differences that search misses.
"""

from .llm import ask_json

PREVIEW_CHARS = 260

SYSTEM = """You are given a question about Indian criminal law and numbered sections of law.
Pick the sections that best answer the question, best first. Prefer the section that names this exact offence and its punishment over a general one.
Reply with JSON: {"best": [numbers]}. Give up to 5 numbers."""

SCHEMA = {
    "type": "object",
    "properties": {"best": {"type": "array", "items": {"type": "integer"}, "maxItems": 5}},
    "required": ["best"],
}


def build_prompt(question, chunks):
    listed = "\n\n".join(f"[{i}] {c.text[:PREVIEW_CHARS]}" for i, c in enumerate(chunks, start=1))
    return f"Sections:\n{listed}\n\nQuestion: {question}"


def rerank(question, chunks):
    """The model's picks first, then everything else in its old order. Nothing is lost."""
    reply = ask_json(build_prompt(question, chunks), SCHEMA, system=SYSTEM, max_tokens=60) or {"best": []}
    picks = [n - 1 for n in dict.fromkeys(reply["best"]) if 1 <= n <= len(chunks)]
    return [chunks[i] for i in picks] + [c for i, c in enumerate(chunks) if i not in picks]
