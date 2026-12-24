"""The same flow as pipeline.py, built with LangGraph.

Each box is a function that reads the shared state and returns what it changed. The arrows,
including the loop back for a second try, are written down as data instead of if-statements.

Needs:  pip install -r requirements-langgraph.txt
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .answer import write_answer
from .check import check_answer
from .pipeline import CANNOT_PROVE, FIRST_K, OUT_OF_SCOPE, RETRY_K, Answer, missing_section_message, warnings_for


class State(TypedDict, total=False):
    question: str
    offence_date: str | None
    tries: int
    k: int
    found: object           # SearchResult
    draft: object           # Draft
    passed: list
    removed: list
    feedback: str
    answer: Answer


def build_graph(searcher, today=None):
    def search(state):
        k = state.get("k", FIRST_K)
        return {"found": searcher.search(state["question"], k=k, per_law=True, offence_date=state.get("offence_date"), today=today)}

    def write(state):
        draft = write_answer(state["question"], state["found"].chunks, state.get("feedback", ""))
        return {"draft": draft, "tries": state.get("tries", 0) + 1}

    def check(state):
        draft, given = state["draft"], [c.section_id for c in state["found"].chunks]
        if not draft.can_answer:
            return {"passed": [], "feedback": ""}
        passed = check_answer(draft.points, given, state["question"])
        failed = [p for p in draft.points if p.problems]
        return {"passed": passed, "removed": state.get("removed", []) + failed,
                "feedback": "\n".join(problem for p in failed for problem in p.problems)}

    def widen(state):
        return {"k": RETRY_K}

    def finish(state):
        found, passed = state["found"], state.get("passed", [])
        answer = Answer(state["question"], "answered" if passed else "refused", points=passed,
                        removed=state.get("removed", []), warnings=warnings_for(passed), law=found.law.acts, law_reason=found.law.reason,
                        sources=[c.section_id for c in found.chunks])
        if found.not_found:
            answer.message = missing_section_message(found.not_found)
        elif not passed:
            answer.message = CANNOT_PROVE if state["draft"].can_answer else OUT_OF_SCOPE
        return {"answer": answer}

    def after_search(state):
        return "finish" if state["found"].not_found else "write"

    def after_check(state):
        if state["passed"] or state["tries"] == 2:
            return "finish"
        return "write" if state["draft"].can_answer else "widen"

    graph = StateGraph(State)
    for step in (search, write, check, widen, finish):
        graph.add_node(step.__name__, step)
    graph.add_edge(START, "search")
    graph.add_conditional_edges("search", after_search, ["write", "finish"])
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", after_check, ["finish", "write", "widen"])
    graph.add_edge("widen", "search")
    graph.add_edge("finish", END)
    return graph.compile()
