"""Search by words: BM25, written out so every part can be seen.

A chunk scores higher when it contains the question's words, when those words are rare in the
whole law, and when the chunk is short.
"""

import math
import re
from collections import Counter, defaultdict

import numpy as np

from .vector_search import best_per_section, only_acts

K1 = 1.5    # how quickly repeating a word stops helping
B = 0.75    # how much long chunks are held back

STOP_WORDS = set("""a an the of to in on at by for with from and or if is are was were be been being
do does did done has have had i me my we our you your he she him his her they them their it its this
that these those what which who whom when where how why can could will would shall should may might
not no as so than then there here under about into any some such also am im just get got""".split())

SUFFIXES = ("ations", "ation", "ingly", "edly", "ings", "ing", "ies", "ied", "es", "ed", "s")


def stem(word):
    """A rough way to make "robbed", "robbing" and "robs" the same word."""
    for suffix in SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[:-len(suffix)] + ("y" if suffix in ("ies", "ied") else "")
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "ls":
        word = word[:-1]            # robb -> rob
    return word[:-1] if len(word) > 4 and word.endswith("e") else word


def words(text):
    return [stem(w) for w in re.findall(r"[a-z]+|\d+[a-z]*", text.lower()) if w not in STOP_WORDS]


class KeywordIndex:
    def __init__(self, chunks):
        self.chunks = chunks
        counts = [Counter(words(c.text)) for c in chunks]
        lengths = np.array([sum(c.values()) for c in counts], dtype=float)
        self.length_penalty = K1 * (1 - B + B * lengths / lengths.mean())
        self.where = defaultdict(list)              # word -> [(chunk number, times it appears)]
        for i, count in enumerate(counts):
            for word, n in count.items():
                self.where[word].append((i, n))

    def rarity(self, word):
        """High for a word found in few chunks, near zero for one found everywhere."""
        found_in = len(self.where.get(word, ()))
        return math.log(1 + (len(self.chunks) - found_in + 0.5) / (found_in + 0.5))

    def scores(self, question):
        total = np.zeros(len(self.chunks))
        for word in set(words(question)):
            rarity = self.rarity(word)
            for i, n in self.where.get(word, ()):
                total[i] += rarity * n * (K1 + 1) / (n + self.length_penalty[i])
        return total

    def search(self, question, k=10, acts=None):
        scores = self.scores(question)
        scores = np.where(scores > 0, scores, -np.inf)      # no shared words, no result
        return best_per_section(self.chunks, only_acts(self.chunks, scores, acts), k)
