"""Search by meaning: compare the question's vector with every chunk's vector."""

import hashlib

import numpy as np

from .acts import DATA, load_sections
from .chunk import chunk_section
from .embed import EMBED_MODEL, embed_documents, embed_query


def load_chunks():
    """Every chunk of both Acts, in a fixed order."""
    return [c for act in ("BNS", "IPC") for s in load_sections(act) for c in chunk_section(s)]


def only_acts(chunks, scores, acts):
    """Push chunks from other Acts out of the running."""
    if acts is None:
        return scores
    allowed = np.array([c.section_id.split("-")[0] in acts for c in chunks])
    return np.where(allowed, scores, -np.inf)


def best_per_section(chunks, scores, k):
    """Best k sections. A long section has several chunks; its best chunk speaks for it."""
    results, seen = [], set()
    for i in np.argsort(-scores, kind="stable"):
        if not np.isfinite(scores[i]):
            break
        if chunks[i].section_id not in seen:
            seen.add(chunks[i].section_id)
            results.append((chunks[i], float(scores[i])))
            if len(results) == k:
                break
    return results


class VectorIndex:
    def __init__(self, chunks, vectors, model=EMBED_MODEL):
        self.chunks, self.vectors, self.model = chunks, vectors, model

    @classmethod
    def build(cls, chunks, model=EMBED_MODEL):
        """Embed all chunks once and keep the result on disk until the text changes."""
        fingerprint = hashlib.sha256("\n".join([model] + [c.text for c in chunks]).encode()).hexdigest()[:16]
        path = DATA / "cache" / f"{model.replace(':', '-')}-{fingerprint}.npy"
        if path.exists():
            return cls(chunks, np.load(path), model)
        vectors = embed_documents([c.text for c in chunks], model)
        path.parent.mkdir(exist_ok=True)
        np.save(path, vectors)
        return cls(chunks, vectors, model)

    def scores(self, question):
        """Cosine similarity with every chunk: one matrix multiplication."""
        return self.vectors @ embed_query(question, self.model)

    def search(self, question, k=10, acts=None):
        return best_per_section(self.chunks, only_acts(self.chunks, self.scores(question), acts), k)
