"""Merge several ranked lists into one with reciprocal rank fusion (RRF)."""

RRF_K = 60


def fuse(rankings, weights=None, k=RRF_K):
    """Each list gives a section weight / (k + position). Add them up and sort.

    Positions are used instead of raw scores because the two searches score on
    different scales: cosine similarity stays under 1, BM25 can be 30.
    """
    weights = weights or [1] * len(rankings)
    totals = {}
    for ranking, weight in zip(rankings, weights):
        for position, item in enumerate(ranking, start=1):
            totals[item] = totals.get(item, 0) + weight / (k + position)
    return sorted(totals, key=lambda item: -totals[item])
