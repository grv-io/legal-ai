"""Keyword search and merging two result lists."""

import pytest

from legal_ai.acts import load_sections
from legal_ai.chunk import Chunk
from legal_ai.companions import add_companions, find_companions
from legal_ai.fusion import fuse
from legal_ai.keyword_search import KeywordIndex, words
from legal_ai.rephrase import add_old_words
from legal_ai.search import MAX_NAMED, Searcher


def index(*texts):
    return KeywordIndex([Chunk(str(i), str(i), t) for i, t in enumerate(texts)])


def test_word_forms_become_the_same():
    assert len(set(words("robbed robbing robs rob"))) == 1
    assert words("the theft of a car") == ["theft", "car"]


def test_rare_words_count_more():
    k = index("person theft", "person murder", "person fraud")
    assert k.rarity("murder") > k.rarity("person")


def test_search_finds_the_chunk_with_the_word():
    k = index("a person who steals", "a person who forges a document")
    assert k.search("forged document")[0][0].id == "1"


def test_no_shared_words_means_no_results():
    assert index("theft of property").search("divorce") == []


def test_definitions_find_their_punishment():
    pairs = find_companions(load_sections("IPC")) | find_companions(load_sections("BNS"))
    assert pairs["IPC-378"] == "IPC-379"        # theft
    assert pairs["IPC-300"] == "IPC-302"        # murder, not culpable homicide
    assert pairs["IPC-499"] == "IPC-500"        # defamation
    assert pairs["BNS-170"] == "BNS-173"        # bribery
    assert "BNS-303" not in pairs               # already includes its punishment


def test_companions_go_straight_after_their_definition():
    assert add_companions(["a", "b", "x"], {"a": "x"}) == ["a", "x", "b"]


def test_fusion_rewards_being_high_in_both_lists():
    assert fuse([["a", "b", "c"], ["b", "c", "a"]])[0] == "b"


def test_fusion_keeps_items_found_by_only_one_search():
    assert set(fuse([["a"], ["b"]])) == {"a", "b"}


def test_old_words_are_added_only_when_needed():
    assert add_old_words("Vandalism. Damaging a car.") == "Vandalism. Damaging a car. Mischief."
    assert add_old_words("Theft of a phone.") == "Theft of a phone."


class FakeVectors:
    """Always finds BNS 318, and remembers what it was asked."""
    def search(self, text, k=10, acts=None):
        self.asked = (text, acts)
        return [(Chunk("BNS-318", "BNS-318", "BNS Section 318: Cheating"), 1.0)]


@pytest.fixture(scope="module")
def searcher():
    return Searcher(vectors=FakeVectors())


def test_a_named_definition_brings_its_punishment(searcher):
    assert [c.section_id for c in searcher.search("Punishment under IPC 378?").chunks] == ["IPC-378", "IPC-379"]


def test_asking_what_replaced_a_section_searches_the_other_law(searcher):
    found = searcher.search("What is the BNS equivalent of IPC 420?")
    assert [c.section_id for c in found.chunks] == ["IPC-420", "BNS-318"]
    assert searcher.vectors.asked[1] == ["BNS"] and set(found.law.acts) == {"IPC", "BNS"}


def test_a_section_that_does_not_exist_is_reported(searcher):
    assert searcher.search("What does BNS 420 say?").not_found == ["BNS-420"]


def test_asking_for_hundreds_of_sections_is_capped(searcher):
    many = "IPC sections " + ", ".join(str(n) for n in range(300, 370))
    assert len(searcher.search(many).chunks) <= 2 * MAX_NAMED
