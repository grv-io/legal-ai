"""The whole flow, with the model replaced by fixed replies, so it runs in milliseconds."""

from types import SimpleNamespace

import pytest

from legal_ai import pipeline
from legal_ai.answer import Draft, Point
from legal_ai.law_picker import LawChoice

GOOD = Point("Theft can bring up to 3 years in jail.", "BNS-303", "for a term which may extend to three years")
BAD = Point("Theft can bring 40 years in jail.", "BNS-303", "for a term which may extend to three years")
NO = Draft(False, [], "not covered")


class FakeSearcher:
    def __init__(self, not_found=()):
        self.asked_for, self.not_found = [], list(not_found)

    def search(self, question, k, **options):
        self.asked_for.append(k)
        chunk = SimpleNamespace(section_id="BNS-303")
        return SimpleNamespace(chunks=[chunk], law=LawChoice(["BNS"], "date"), rephrased="", not_found=self.not_found)


@pytest.fixture
def run(monkeypatch):
    def start(*drafts, searcher=None, **options):
        replies, prompts = list(drafts), []

        def fake_write(question, chunks, feedback=""):
            prompts.append(feedback)
            return replies.pop(0)

        monkeypatch.setattr(pipeline, "write_answer", fake_write)
        searcher = searcher or FakeSearcher()
        return pipeline.answer_question("q", searcher, **options), searcher, prompts
    return start


def test_a_good_answer_needs_one_try(run):
    result, searcher, prompts = run(Draft(True, [GOOD]))
    assert result.status == "answered" and result.points == [GOOD] and len(prompts) == 1


def test_a_failed_check_is_retried_with_the_mistake_explained(run):
    result, _, prompts = run(Draft(True, [BAD]), Draft(True, [GOOD]))
    assert result.status == "answered" and "does not say 40 years" in prompts[1]


def test_nothing_found_means_searching_wider_then_refusing(run):
    result, searcher, _ = run(NO, NO)
    assert result.status == "refused" and searcher.asked_for == [pipeline.FIRST_K, pipeline.RETRY_K]


def test_two_bad_answers_are_never_shown(run):
    result, _, _ = run(Draft(True, [BAD]), Draft(True, [BAD]))
    assert result.status == "refused" and result.points == [] and len(result.removed) == 2


def test_only_the_bad_point_is_removed(run):
    result, _, _ = run(Draft(True, [GOOD, BAD]))
    assert result.points == [GOOD] and result.removed == [BAD]


def test_warnings_are_added_by_code(run):
    struck_down = Point("This was called adultery.", "IPC-497", "commits adultery with such woman")
    assert pipeline.warnings_for([struck_down, GOOD])[0].startswith("IPC 497:")


def test_a_section_that_does_not_exist_is_refused_without_the_model(run):
    result, _, prompts = run(searcher=FakeSearcher(not_found=["BNS-420"]))
    assert result.status == "refused" and "BNS 420" in result.message and prompts == []
