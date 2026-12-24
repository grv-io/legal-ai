"""The LangGraph version must behave exactly like the hand-written one."""

from types import SimpleNamespace

import pytest

pytest.importorskip("langgraph")

from legal_ai import graph, pipeline  # noqa: E402
from legal_ai.answer import Draft, Point  # noqa: E402
from legal_ai.law_picker import LawChoice  # noqa: E402


def good():
    return Point("Theft can bring up to 3 years in jail.", "BNS-303", "for a term which may extend to three years")


def bad():
    return Point("Theft can bring 40 years in jail.", "BNS-303", "for a term which may extend to three years")


CASES = {
    "good first time": lambda: [Draft(True, [good()])],
    "one bad point": lambda: [Draft(True, [good(), bad()])],
    "fixed on retry": lambda: [Draft(True, [bad()]), Draft(True, [good()])],
    "bad twice": lambda: [Draft(True, [bad()]), Draft(True, [bad()])],
    "found after widening": lambda: [Draft(False, []), Draft(True, [good()])],
    "never found": lambda: [Draft(False, []), Draft(False, [])],
}


@pytest.mark.parametrize("name", [*CASES, "no such section"])
def test_same_result_and_same_calls(name, monkeypatch):
    def run(module, call):
        replies, calls = CASES.get(name, list)(), []

        def fake_write(question, chunks, feedback=""):
            calls.append(("write", feedback))
            return replies.pop(0)

        class Searcher:
            def search(self, question, k, **options):
                calls.append(("search", k))
                missing = ["BNS-420"] if name == "no such section" else []
                return SimpleNamespace(chunks=[SimpleNamespace(section_id="BNS-303")], rephrased="",
                                       law=LawChoice(["BNS"], "date"), not_found=missing)

        monkeypatch.setattr(module, "write_answer", fake_write)
        answer = call(Searcher()).as_dict()
        answer.pop("trace")                     # only the hand-written version keeps a trace
        return answer, calls

    ours = run(pipeline, lambda s: pipeline.answer_question("q", s))
    theirs = run(graph, lambda s: graph.build_graph(s).invoke({"question": "q"})["answer"])
    assert ours == theirs
