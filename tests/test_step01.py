import json

import pytest

from legal_ai.acts import DATA, Section, join_lines, load_sections
from legal_ai.amend import apply_amendment
from legal_ai.chunk import MAX_CHARS, chunk_section, fixed_size_chunks

BNS = {s.number: s for s in load_sections("BNS")}
IPC = {s.number: s for s in load_sections("IPC")}
ALL = [*BNS.values(), *IPC.values()]


def make(text, number="1"):
    return Section("IPC", number, "Title", "I", "INTRODUCTION", text, 1)


def test_bns_has_every_section_in_order():
    assert list(BNS) == [str(n) for n in range(1, 359)]


def test_ipc_count_and_repealed_sections_left_out():
    # 566 entries in the contents, 16 of them repealed or omitted, plus 3 added in 2018.
    assert len(IPC) == 566 - 16 + 3
    assert not {"13", "56", "161", "478", "492"} & set(IPC)


def test_every_section_is_complete():
    for s in ALL:
        assert s.title and s.chapter and s.chapter_title and len(s.text) > 40, s.id


def test_titles_match_the_step_0_answer_key():
    truth = json.loads((DATA / "truth/step00.json").read_text(encoding="utf-8"))
    assert BNS["103"].title == "Punishment for murder"
    assert IPC["302"].title == "Punishment for murder"
    for item in truth["explain_section"]:
        exists = item["section"] in (BNS if item["law"] == "BNS" else IPC)
        assert exists == (item["truth"] is not None), item["id"]


def test_no_page_furniture_or_footnotes_in_the_text():
    for s in ALL:
        for junk in ("GAZETTE", "____", "Subs. by", "w.e.f", "CHAPTER ", "[", "*", "\xad"):
            assert junk not in s.text, f"{junk!r} in {s.id}"
        assert not any("\u0900" <= ch <= "\u097f" for ch in s.text), s.id   # no Hindi


def test_law_lines_starting_with_of_are_kept():
    # An early version mistook this line for a heading like "Of theft" and deleted it.
    assert "take charge or dispose of any property, or to execute any judicial process" in BNS["2"].text


def test_headings_do_not_stick_to_the_section_before():
    assert IPC["311"].text.endswith("fine.")
    for s in ALL:
        assert s.text[-1] in ".”\"'", f"{s.id} ends with {s.text[-30:]!r}"


def test_dates_split_the_two_laws():
    assert {s.valid_to for s in IPC.values()} == {"2024-06-30"}
    assert {s.valid_from for s in BNS.values()} == {"2024-07-01"}


def test_2018_amendment_was_applied():
    assert "not be less than ten years" in IPC["376"].text.split("\n")[0]
    assert IPC["376"].text.count("(3) Whoever") == 1
    assert "under sixteen years of age; or" not in IPC["376"].text
    assert IPC["376AB"].valid_from == "2018-04-21"
    order = list(IPC)
    assert order[order.index("376D") + 1:order.index("376E")] == ["376DA", "376DB"]


def test_amendment_stops_when_the_text_does_not_match():
    change = {"act": "Test Act", "valid_from": "2020-01-01", "append": [], "insert": [],
              "replace": [{"section": "1", "old": "seven years", "new": "ten years"}]}
    with pytest.raises(ValueError):
        apply_amendment([make("five years")], change)


def test_lines_join_into_paragraphs():
    lines = ["(1) Whoever commits", "murder shall be punished.", "Explanation.—Some", "text."]
    assert join_lines(lines) == "(1) Whoever commits murder shall be punished.\nExplanation.—Some text."


def test_chunks_fit_carry_their_heading_and_lose_nothing():
    for s in ALL:
        chunks = chunk_section(s)
        heading = f"{s.act} Section {s.number}: {s.title}\n"
        assert all(c.text.startswith(heading) and len(c.text) <= MAX_CHARS for c in chunks), s.id
        rebuilt = " ".join(c.text[len(heading):] for c in chunks)
        assert rebuilt.split() == s.text.split(), s.id


def test_chunk_ids_are_unique():
    ids = [c.id for s in ALL for c in chunk_section(s)]
    assert len(ids) == len(set(ids))


def test_fixed_size_chunks_cut_anywhere():
    assert fixed_size_chunks("abcdefg", 3) == ["abc", "def", "g"]
