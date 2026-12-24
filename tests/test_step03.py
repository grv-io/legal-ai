"""Vector search, checked with tiny hand-made vectors so no model is needed."""

import numpy as np

from legal_ai.chunk import Chunk
from legal_ai.embed import normalise
from legal_ai.vector_search import best_per_section, load_chunks


def test_normalise_gives_length_one():
    unit = normalise(np.array([[3.0, 4.0], [0.0, 2.0]]))
    assert np.allclose(unit, [[0.6, 0.8], [0.0, 1.0]])


def test_dot_product_of_unit_vectors_is_cosine_similarity():
    same, opposite, unrelated = normalise(np.array([[2.0, 0], [-5.0, 0], [0, 1.0]]))
    assert same @ same == 1 and same @ opposite == -1 and same @ unrelated == 0


def test_a_long_section_appears_once_with_its_best_chunk():
    chunks = [Chunk("A", "A", ""), Chunk("A#2", "A", ""), Chunk("B", "B", "")]
    results = best_per_section(chunks, np.array([0.2, 0.9, 0.5]), k=5)
    assert [(c.id, s) for c, s in results] == [("A#2", 0.9), ("B", 0.5)]


def test_chunks_marked_as_impossible_are_left_out():
    chunks = [Chunk("A", "A", ""), Chunk("B", "B", "")]
    assert len(best_per_section(chunks, np.array([0.2, -np.inf]), k=5)) == 1


def test_every_chunk_is_loaded():
    assert len(load_chunks()) == 1031
