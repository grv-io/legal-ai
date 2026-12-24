from legal_ai.llm import build_request
from legal_ai.sections import first_section, main_number


def test_reads_section_with_subsection():
    assert first_section("Section 318(4) covers cheating.") == "318(4)"


def test_reads_section_with_letter():
    assert first_section("It is section 498a of the IPC") == "498A"


def test_takes_the_first_section_only():
    assert first_section("Section 103, earlier Section 302") == "103"


def test_no_section_gives_none():
    assert first_section("I am not sure.") is None
    assert main_number(None) is None


def test_year_is_not_a_section():
    assert first_section("Bharatiya Nyaya Sanhita, 2023") is None


def test_main_number_drops_subsection_but_keeps_letter():
    assert main_number("303(2)") == "303"
    assert main_number("304A") != main_number("304")


def test_system_message_comes_first():
    messages = build_request("hi", system="be brief")["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]


def test_no_system_message_by_default():
    assert len(build_request("hi")["messages"]) == 1
