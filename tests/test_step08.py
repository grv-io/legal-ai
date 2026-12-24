"""The citation checker must catch each kind of false proof.

Many of these came from someone deliberately trying to fool an earlier version.
"""

import pytest

from legal_ai.answer import Point
from legal_ai.check import amounts, check_answer, check_point, claimed_amounts

THEFT = "imprisonment of either description for a term which may extend to three years"
ADULTERY = "imprisonment of either description for a term which may extend to five years"


def problems(text, section="IPC-379", quote=THEFT, question=""):
    return check_point(Point(text, section, quote), [section], question)


@pytest.mark.parametrize("text", [
    "Theft can bring up to 3 years in jail.",
    "Theft can bring up to three years in prison, or a fine, or both.",
    "Under IPC 379, this could be theft.",
    "This could be theft, because one person took it on 5 March 2024.",
])
def test_true_points_pass(text):
    assert problems(text) == []


@pytest.mark.parametrize("text", [
    "Theft can bring up to 12 years in jail.",
    "Theft can bring up to three months in jail.",             # right number, wrong unit
    "Theft can bring at least three years in jail.",           # a maximum called a minimum
    "Theft can bring at least three years.",                   # the full stop once hid this one
    "Theft can bring at least three years",
    "Theft can bring the death penalty.",
    "Theft can bring life imprisonment.",
    "Theft can bring a 3 crore fine.",
    "Theft can bring a fine of 2000 rupees.",
    "Theft is not punishable.",
    "This is murder under IPC 302.",
])
def test_false_claims_with_a_real_quote_are_caught(text):
    assert problems(text)


def test_a_number_from_the_question_is_not_proof_of_a_punishment():
    question = "Can I get 10 years in jail for stealing a phone worth 30,000 rupees?"
    assert problems("Theft can bring up to 10 years in jail.", question=question)
    assert problems("Taking a phone worth 30,000 rupees is theft.", question=question) == []
    assert problems("Taking a phone worth 30,000 rupees is theft.")


def test_real_strong_claims_pass():
    murder = "shall be punished with death or imprisonment for life"
    assert problems("Murder can bring the death penalty or life imprisonment.", "BNS-103", murder) == []


def test_section_that_was_not_given():
    assert "not one of the sections" in check_point(Point("x", "BNS-304", THEFT), ["BNS-303"])[0]


def test_section_that_does_not_exist():
    assert check_point(Point("x", "BNS-999", THEFT), ["BNS-999"])


def test_made_up_quote():
    assert "not in IPC-379" in problems("Theft.", quote="a term which may extend to thirty years")[0]


def test_our_own_notes_are_not_law():
    note = "struck down by the Supreme Court"
    assert problems("Adultery is no longer punished.", "IPC-497", note)


def test_a_quote_may_skip_words_but_not_change_their_order():
    assert problems("Theft.", quote="whoever commits theft ... either description ... three years") == []
    assert problems("Theft.", quote="three years ... whoever commits theft shall be punished")


def test_list_markers_do_not_matter():
    assert problems("Bribery.", "BNS-170", "Whoever gives a gratification to any person") == []


def test_short_quotes_prove_nothing():
    assert "too short" in problems("Theft.", quote="commits theft")[0]


def test_only_points_that_pass_are_kept():
    good, bad = Point("Theft.", "IPC-379", THEFT), Point("Theft.", "IPC-379", "words that are not in the law")
    assert check_answer([good, bad], ["IPC-379"]) == [good]


@pytest.mark.parametrize("text, expected", [
    ("up to seven years", {(7, "year")}), ("7 years", {(7, "year")}), ("five thousand rupees", {(5000, "rupee")}),
    ("Rs 25,000", {(25000, "rupee")}), ("Rs. 2 lakh", {(200_000, "rupee")}), ("₹500", {(500, "rupee")}),
    ("twenty-five", {(25, "")}), ("ten lakh rupees", {(1_000_000, "rupee")}), ("no numbers", set()),
])
def test_reading_amounts(text, expected):
    assert amounts(text) == expected


def test_numbers_that_are_not_claims():
    assert claimed_amounts("Under BNS 303 and section 304(2), since 1 July 2024, one person") == set()
    assert claimed_amounts("at least one year") == {(1, "year")}
