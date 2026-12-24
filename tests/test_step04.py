"""Writing an answer, with the model's reply faked."""

import pytest

from legal_ai import answer
from legal_ai.vector_search import load_chunks

CHUNKS = {c.id: c for c in load_chunks()}


@pytest.fixture
def asked(monkeypatch):
    calls = []

    def fake(prompt, schema, **settings):
        ids = schema["properties"]["points"]["items"]["properties"]["section"]["enum"]
        calls.append(ids)
        return {"plan": "p", "can_answer": True, "points": [{"text": "t", "section": ids[0], "quote": "q"}]}

    monkeypatch.setattr(answer, "ask_json", fake)
    return calls


def test_the_model_can_only_cite_sections_it_was_given(asked):
    answer.write_answer("q", [CHUNKS["BNS-303"], CHUNKS["BNS-304"]])
    assert asked == [["BNS-303", "BNS-304"]]


def test_two_laws_get_an_answer_each(asked):
    draft = answer.write_answer("q", [CHUNKS["BNS-303"], CHUNKS["IPC-378"], CHUNKS["BNS-304"]])
    assert asked == [["BNS-303", "BNS-304"], ["IPC-378"]]
    assert [p.section for p in draft.points] == ["BNS-303", "IPC-378"]


def test_a_reply_that_was_cut_off_is_not_an_answer(monkeypatch):
    monkeypatch.setattr(answer, "ask_json", lambda *a, **k: None)
    assert answer.write_answer("q", [CHUNKS["BNS-303"]]).can_answer is False


def test_eight_full_sections_fit_in_the_models_context():
    from legal_ai.llm import CONTEXT_TOKENS
    longest = sorted(CHUNKS.values(), key=lambda c: -len(answer.source_text(c)))[:8]
    prompt = answer.SYSTEM + answer.build_prompt("x" * 600, longest)
    assert len(prompt) / 4 + 700 < CONTEXT_TOKENS       # about 4 characters per token
