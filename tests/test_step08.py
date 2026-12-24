"""The citation checker must catch each kind of false proof."""

import pytest

from legal_ai.answer import Point
from legal_ai.check import check_answer, check_point, claimed_numbers, numbers

GIVEN = ["BNS-303", "BNS-103"]
QUOTE = "imprisonment of either description for a term which may extend to three years"


def test_a_good_point_passes():
    assert check_point(Point("Theft can bring up to 3 years in jail.", "BNS-303", QUOTE), GIVEN) == []


def test_section_that_was_not_given():
    assert "not one of the sections" in check_point(Point("x", "BNS-304", QUOTE), GIVEN)[0]


def test_section_that_does_not_exist():
    assert check_point(Point("x", "BNS-999", QUOTE), GIVEN + ["BNS-999"])


def test_made_up_quote():
    bad = Point("Theft.", "BNS-303", "imprisonment for a term which may extend to thirty years")
    assert "not in BNS-303" in check_point(bad, GIVEN)[0]


def test_real_quote_with_a_wrong_number_in_the_text():
    bad = Point("Theft can bring up to 12 years in jail.", "BNS-303", QUOTE)
    assert "number 12" in check_point(bad, GIVEN)[0]


def test_numbers_from_the_question_are_allowed():
    point = Point("Stealing a phone worth 30,000 rupees is theft.", "BNS-303", QUOTE)
    assert check_point(point, GIVEN) and check_point(point, GIVEN, "They took my phone, it cost 30,000") == []


def test_list_markers_do_not_matter():
    point = Point("Bribery.", "BNS-170", "Whoever gives a gratification to any person")     # the law has "Whoever (i) gives"
    assert check_point(point, ["BNS-170"]) == []


def test_a_quote_may_skip_words_but_not_change_their_order():
    skipped = "whoever commits theft ... imprisonment of either description ... three years"
    assert check_point(Point("Theft.", "BNS-303", skipped), GIVEN) == []
    swapped = "three years ... whoever commits theft shall be punished with imprisonment"
    assert check_point(Point("Theft.", "BNS-103", swapped), GIVEN)


def test_short_quotes_prove_nothing():
    assert "too short" in check_point(Point("Theft.", "BNS-303", "commits theft"), GIVEN)[0]


def test_only_points_that_pass_are_kept():
    good, bad = Point("Theft.", "BNS-303", QUOTE), Point("Theft.", "BNS-303", "words that are not in the law")
    assert check_answer([good, bad], GIVEN) == [good]


@pytest.mark.parametrize("text, expected", [
    ("up to seven years", {7}), ("7 years", {7}), ("five thousand rupees", {5000}), ("Rs 25,000", {25000}),
    ("one hundred and fifty", {100, 50}), ("ten lakh rupees", {1_000_000}), ("twenty-five", {25}), ("no numbers", set()),
])
def test_reading_numbers(text, expected):
    assert numbers(text) == expected


def test_numbers_that_are_not_claims():
    assert claimed_numbers("Under BNS 303 and section 304(2), since 1 July 2024, one person") == set()
    assert claimed_numbers("at least one year") == {1}
