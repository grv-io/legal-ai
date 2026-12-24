"""Picking the law from the date."""

from datetime import date

import pytest

from legal_ai.law_picker import find_dates, named_sections, pick_law

TODAY = date(2026, 12, 25)


@pytest.mark.parametrize("question, acts", [
    ("He hit me on 30 June 2024.", ["IPC"]),
    ("He hit me on 1 July 2024.", ["BNS"]),
    ("He hit me on 01/07/2024.", ["BNS"]),                  # Indian order: 1 July, not 7 January
    ("It happened on July 1st, 2024", ["BNS"]),
    ("It happened in March 2024", ["IPC"]),
    ("It happened in 2023", ["IPC"]),
    ("It happened in 2024", ["BNS", "IPC"]),                # could be either side
    ("My phone was stolen yesterday", ["BNS"]),
    ("My phone was stolen", ["BNS", "IPC"]),
    ("What does IPC 302 say?", ["IPC"]),
    ("What is theft under the new law?", ["BNS"]),
    ("Compare IPC and BNS on theft", ["BNS", "IPC"]),
    ("It went on from May 2024 to August 2024", ["BNS", "IPC"]),
    ("It went on from May to August 2024", ["BNS", "IPC"]),
    ("It happened between January and March 2024", ["IPC"]),
    ("It happened after 2023", ["BNS", "IPC"]),
    ("It happened after June 2024", ["BNS"]),
    ("It happened before 2025", ["BNS", "IPC"]),
    ("It happened before 1 July 2024", ["IPC"]),
    ("It happened after 2023 but before May 2024", ["IPC"]),
    ("He has been doing this since March 2024", ["BNS", "IPC"]),    # still going on
    ("He has been doing this since March 2025", ["BNS"]),
    ("It went on from January 2025 until March 2025", ["BNS"]),
    ("He owes me 2023 rupees", ["BNS", "IPC"]),             # a number, not a year
])
def test_law_for_question(question, acts):
    assert pick_law(question, today=TODAY).acts == acts


def test_date_from_the_form_wins_over_the_text():
    assert pick_law("What does IPC 302 say?", offence_date="2025-01-01").acts == ["BNS"]


def test_impossible_dates_are_ignored():
    assert find_dates("on 31 June 2024 at 5", TODAY) == [(date(2024, 6, 1), date(2024, 6, 30))]


def test_section_lookup():
    assert named_sections("What does BNS section 304 cover?") == ["BNS-304"]
    assert named_sections("Explain section 304A of the IPC") == ["IPC-304A"]
    assert named_sections("Explain ipc 498a") == ["IPC-498A"]
    assert named_sections("What happened in 1999?") == []


@pytest.mark.parametrize("question, ids", [
    ("Explain IPC 498-A", ["IPC-498A"]),
    ("Explain IPC 498 A", ["IPC-498A"]),
    ("IPC 379 a man took my phone", ["IPC-379"]),
    ("What is 302 IPC?", ["IPC-302"]),
    ("booked u/s 302 IPC", ["IPC-302"]),
    ("sec 302 and 304 IPC", ["IPC-302", "IPC-304"]),
    ("IPC sections 302, 307", ["IPC-302", "IPC-307"]),
    ("IPC 302 and 307", ["IPC-302", "IPC-307"]),
    ("ipc-302", ["IPC-302"]),
    ("section 302 of the Indian Penal Code", ["IPC-302"]),
    ("What does BNS 106(2) say?", ["BNS-106"]),
    ("What does BNS section 420 say?", ["BNS-420"]),
    ("Under the BNS, 3 men robbed me", []),
    ("under IPC 50,000 rupees was taken", []),
    ("Under IPC 600 rupees fine", []),
])
def test_ways_people_write_sections(question, ids):
    assert named_sections(question) == ids


@pytest.mark.parametrize("question, acts", [
    ("I was born in 1990. Someone stole my phone.", ["BNS", "IPC"]),
    ("My phone was stolen, FIR in August 2024", ["BNS", "IPC"]),
    ("He hit me in May 2024, FIR in August 2024", ["IPC"]),
    ("Is this murder under IPC, it was in August 2025?", ["BNS"]),      # the date beats the name
])
def test_dates_that_are_not_the_offence(question, acts):
    assert pick_law(question, today=TODAY).acts == acts


def test_absurd_dates_do_not_crash():
    assert pick_law("after 9999-12-31", today=TODAY).acts == ["BNS", "IPC"]
