"""Score a ranked list of section ids against the right ones."""


def recall_at(k, ranked, wanted):
    """Of the sections we needed, what share is in the first k results?"""
    return len(set(ranked[:k]) & set(wanted)) / len(wanted)


def reciprocal_rank(ranked, wanted):
    """1 if the first right result is on top, 1/2 if second, 1/3 if third, 0 if missing."""
    for position, section_id in enumerate(ranked, start=1):
        if section_id in wanted:
            return 1 / position
    return 0.0


def score_search(search, questions, ks=(1, 3, 5, 10)):
    """Run search(question) for every question and average the scores.

    search must return section ids, best first.
    """
    rows = []
    for q in questions:
        ranked = search(q)
        rows.append({
            "id": q.id,
            "kind": q.kind,
            "rr": reciprocal_rank(ranked, q.sections),
            **{f"recall@{k}": recall_at(k, ranked, q.sections) for k in ks},
            "top": ranked[:max(ks)],
        })
    return {"overall": average(rows), "by_kind": by_kind(rows), "rows": rows}


def average(rows):
    names = [name for name in rows[0] if name.startswith("recall@")]
    result = {"questions": len(rows), "mrr": round(sum(r["rr"] for r in rows) / len(rows), 3)}
    for name in names:
        result[name] = round(100 * sum(r[name] for r in rows) / len(rows), 1)
    return result


def by_kind(rows):
    kinds = {}
    for row in rows:
        kinds.setdefault(row["kind"], []).append(row)
    return {kind: average(group) for kind, group in kinds.items()}
