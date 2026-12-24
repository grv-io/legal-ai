"""One question in, one checked answer out.

search -> write -> check -> (search wider and try once more) -> answer or "I don't know"
"""

from dataclasses import asdict, dataclass, field

from .answer import section_by_id, write_answer
from .check import check_answer

FIRST_K = 3         # sections given to the model, for each law that may apply
RETRY_K = 6

OUT_OF_SCOPE = ("I can't answer this from the two criminal codes I have (the BNS and the IPC). "
                "It may be covered by another law, or need a lawyer who knows the facts.")
CANNOT_PROVE = "I found related law, but couldn't prove an answer from it, so I'd rather not guess."


def missing_section_message(ids):
    names = ", ".join(i.replace("-", " ") for i in ids)
    return f"There is no section {names}. The BNS ends at section 358 and the IPC at section 511."


@dataclass
class Answer:
    question: str
    status: str                                     # "answered" or "refused"
    message: str = ""                               # why it was refused
    points: list = field(default_factory=list)      # only points that passed every check
    removed: list = field(default_factory=list)     # points that failed
    warnings: list = field(default_factory=list)    # cited sections that courts or the government changed
    law: list = field(default_factory=list)
    law_reason: str = ""
    sources: list = field(default_factory=list)     # section ids the model was given
    trace: list = field(default_factory=list)       # what happened, step by step

    def as_dict(self):
        return asdict(self)


def answer_question(question, searcher, offence_date=None, today=None, retry=True, check=True,
                    on_step=None, first_k=FIRST_K, **search_options):
    """on_step, if given, is called with each trace entry as it happens."""
    result = Answer(question, "refused")

    def log(step, detail):
        entry = {"step": step, "detail": detail}
        result.trace.append(entry)
        if on_step:
            on_step(entry)

    def search(k):
        found = searcher.search(question, k=k, per_law=True, offence_date=offence_date, today=today, **search_options)
        result.law, result.law_reason = found.law.acts, found.law.reason
        result.sources = [c.section_id for c in found.chunks]
        return found

    found = search(first_k)
    log("law", result.law_reason)
    if found.rephrased:
        log("rephrase", found.rephrased)
    if found.not_found:
        result.message = missing_section_message(found.not_found)
        log("refuse", result.message)
        return result
    log("search", ", ".join(result.sources))

    draft = write_answer(question, found.chunks)
    log("write", draft.plan)
    passed, feedback = review(draft, result, check, log)

    if retry and not passed:
        if draft.can_answer:                        # it tried, but the proof was wrong
            log("retry", "The points failed the checks. Asking again with the mistakes listed.")
        else:                                       # it found nothing useful in the sections
            log("retry", "The sections didn't cover it. Searching wider.")
            found = search(RETRY_K)
            log("search", ", ".join(result.sources))
        draft = write_answer(question, found.chunks, feedback)
        log("write", draft.plan)
        passed, _ = review(draft, result, check, log)

    if passed:
        result.status, result.points, result.warnings = "answered", passed, warnings_for(passed)
        return result
    result.message = CANNOT_PROVE if draft.can_answer else OUT_OF_SCOPE
    log("refuse", result.message)
    return result


def warnings_for(points):
    """Notes on the cited sections. Added by code, so the model can't forget them."""
    ids = dict.fromkeys(p.section for p in points)
    return [f"{i.replace('-', ' ')}: {note}" for i in ids for note in section_by_id(i).notes]


def review(draft, result, check, log):
    """Return the points that hold up, and the mistakes as text to send back to the model."""
    if not draft.can_answer:
        return [], ""
    if not check:
        return draft.points, ""
    passed = check_answer(draft.points, result.sources, result.question)
    failed = [p for p in draft.points if p.problems]
    result.removed.extend(failed)
    log("check", f"{len(passed)} of {len(draft.points)} points passed")
    return passed, "\n".join(problem for p in failed for problem in p.problems)
