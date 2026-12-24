"""Switching between the local model and a hosted one."""

import httpx
import pytest

from legal_ai import llm


@pytest.fixture
def sent(monkeypatch):
    requests = []

    def reply(request):
        requests.append(request)
        body = {"message": {"content": "local"}, "choices": [{"message": {"content": "hosted"}}]}
        return httpx.Response(200, json=body)

    monkeypatch.setattr(llm, "CLIENT", httpx.Client(transport=httpx.MockTransport(reply)))
    return requests


def test_local_by_default(sent, monkeypatch):
    monkeypatch.setattr(llm, "HOSTED_URL", "")
    assert llm.ask("hi") == "local"
    assert "authorization" not in sent[0].headers


def test_hosted_when_configured(sent, monkeypatch):
    monkeypatch.setattr(llm, "HOSTED_URL", "https://example.com/v1")
    monkeypatch.setattr(llm, "HOSTED_KEY", "secret")
    assert llm.ask("hi", schema={"type": "object"}) == "hosted"
    assert sent[0].url == "https://example.com/v1/chat/completions"
    assert sent[0].headers["authorization"] == "Bearer secret"
    assert b"json_schema" in sent[0].content


def test_broken_json_becomes_none(sent, monkeypatch):
    monkeypatch.setattr(llm, "HOSTED_URL", "")
    assert llm.ask_json("hi", {"type": "object"}) is None
