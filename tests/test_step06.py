"""Keyword search and merging two result lists."""

from legal_ai.chunk import Chunk
from legal_ai.fusion import fuse
from legal_ai.keyword_search import KeywordIndex, words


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


def test_fusion_rewards_being_high_in_both_lists():
    assert fuse([["a", "b", "c"], ["b", "c", "a"]])[0] == "b"


def test_fusion_keeps_items_found_by_only_one_search():
    assert set(fuse([["a"], ["b"]])) == {"a", "b"}
