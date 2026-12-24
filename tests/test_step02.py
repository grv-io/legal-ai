"""The answer key and the scoring code."""

from legal_ai.acts import load_sections
from legal_ai.evalset import load_questions
from legal_ai.metrics import recall_at, reciprocal_rank, score_search

QUESTIONS = load_questions()
SECTION_IDS = {s.id for act in ("BNS", "IPC") for s in load_sections(act)}


def test_there_are_110_different_questions():
    assert len({q.id for q in QUESTIONS}) == len({q.question for q in QUESTIONS}) == 110


def test_every_section_in_the_key_exists():
    for q in QUESTIONS:
        assert set(q.sections + q.also_ok) <= SECTION_IDS, q.id


def test_sections_match_the_law_that_applies():
    for q in QUESTIONS:
        if q.act and q.sections:
            assert {s.split("-")[0] for s in q.sections} == {q.act}, q.id
        if q.offence_date and q.act:
            assert (q.offence_date >= "2024-07-01") == (q.act == "BNS"), q.id


def test_date_pairs_stay_in_the_same_split():
    split = {}
    for q in QUESTIONS:
        if q.kind == "date_pair":
            assert split.setdefault(q.id[:-1], q.split) == q.split


def test_recall():
    assert recall_at(2, ["a", "b", "c"], ["c"]) == 0
    assert recall_at(3, ["a", "b", "c"], ["c", "x"]) == 0.5


def test_reciprocal_rank():
    assert reciprocal_rank(["a", "b", "c"], ["b"]) == 0.5
    assert reciprocal_rank(["a"], ["z"]) == 0


def test_a_perfect_search_scores_full_marks():
    one_section = [q for q in QUESTIONS if len(q.sections) == 1]
    result = score_search(lambda q: q.sections, one_section)["overall"]
    assert result["mrr"] == 1 and result["recall@1"] == 100
