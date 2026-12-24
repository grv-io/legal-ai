"""The full search. Every part can be switched off, so we can measure what each one adds."""

import re
from dataclasses import dataclass, field

from .acts import load_sections
from .companions import add_companions, find_companions
from .embed import EMBED_MODEL
from .fusion import fuse
from .keyword_search import KeywordIndex
from .law_picker import LawChoice, named_sections, pick_law
from .rephrase import rephrase
from .rerank import rerank
from .vector_search import VectorIndex, load_chunks

DEPTH = 50              # results taken from each search before merging
MAX_NAMED = 5           # sections looked up from one question
RERANK_DEPTH = 12       # results the model re-orders
USE_RERANK = True
OTHER_LAW = re.compile(r"\b(equivalent|correspond\w*|replac\w*|same as|(?:new|old) (?:law|code|section|number|version)|now called)\b", re.I)


@dataclass
class SearchResult:
    chunks: list                        # best first, one per section
    law: LawChoice
    rephrased: str = ""
    looked_up: list = field(default_factory=list)       # sections the question named
    not_found: list = field(default_factory=list)       # named, but not in the Act


class Searcher:
    """vectors and keywords can be any objects with search(text, k, acts)."""

    def __init__(self, chunks=None, model=EMBED_MODEL, vectors=None, keywords=None):
        chunks = chunks or load_chunks()
        self.first_chunk = {c.id: c for c in chunks if "#" not in c.id}
        self.companions = find_companions(load_sections("BNS")) | find_companions(load_sections("IPC"))
        self.vectors = vectors or VectorIndex.build(chunks, model)
        self.keywords = keywords or KeywordIndex(chunks)

    def search(self, question, k=5, offence_date=None, today=None,
               law_filter=True, lookup=True, use_keywords=True, use_rephrase=True, use_rerank=USE_RERANK,
               companions=True, per_law=False):
        """k results in total, or k for each possible law if per_law is set."""
        law = pick_law(question, offence_date, today)
        result = SearchResult([], law)

        if lookup and self.look_up(question, result):
            return result

        # (index, text to search with, weight when merging)
        searches = [(self.vectors, question, 2)]
        if use_rephrase:
            result.rephrased = rephrase(question)
            searches.append((self.vectors, result.rephrased, 2))
        if use_keywords:
            searches.append((self.keywords, result.rephrased or question, 1))

        # With two possible laws, each gets its own list, so one can't crowd out the other.
        groups = [[act] for act in law.acts] if law_filter else [None]
        lists = []
        for acts in groups:
            found = run_and_merge(searches, acts)
            if use_rerank:
                found = rerank(question, found[:RERANK_DEPTH]) + found[RERANK_DEPTH:]
            if companions:
                chunk_for = self.first_chunk | {c.section_id: c for c in found}
                found = [chunk_for[i] for i in add_companions([c.section_id for c in found], self.companions)]
            lists.append(found)
        result.chunks = take_turns(lists)[:k * len(lists) if per_law else k]
        return result


    def look_up(self, question, result):
        """Fill in the sections the question names. True if it named any."""
        named = named_sections(question)[:MAX_NAMED]
        result.looked_up = [n for n in named if n in self.first_chunk]
        result.not_found = [n for n in named if n not in self.first_chunk]
        if not named:
            return False
        acts = list(dict.fromkeys(n.split("-")[0] for n in result.looked_up))
        if acts:
            result.law = LawChoice(acts, "The question names the section.")
        ids = add_companions(result.looked_up, self.companions)
        chunks = [self.first_chunk[i] for i in ids]
        if len(acts) == 1 and OTHER_LAW.search(question):
            # "What replaced IPC 420?": use that section's own text to search the other law.
            other = "IPC" if acts == ["BNS"] else "BNS"
            chunks += [c for c, _ in self.vectors.search(chunks[0].text, 3, [other])]
            result.law = LawChoice([*acts, other], "The question compares the two laws.")
        result.chunks = chunks
        return True


def run_and_merge(searches, acts):
    rankings, chunk_for = [], {}
    for index, text, _ in searches:
        hits = [chunk for chunk, _ in index.search(text, DEPTH, acts)]
        rankings.append([c.section_id for c in hits])
        for chunk in hits:
            chunk_for.setdefault(chunk.section_id, chunk)
    return [chunk_for[i] for i in fuse(rankings, [weight for _, _, weight in searches])]


def take_turns(lists):
    """First of each list, then second of each, and so on."""
    longest = max(map(len, lists))
    return [items[i] for i in range(longest) for items in lists if i < len(items)]
