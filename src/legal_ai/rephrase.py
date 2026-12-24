"""Turn an everyday story into the words the law uses.

People write "smashed my car's windscreen". The law says "mischief" and "damage to property".
"""

from functools import lru_cache

from .llm import ask

SYSTEM = """You help search Indian criminal law. Rewrite the user's story as search text for a penal code.
Name the most likely offence the way a section title would, then its key legal elements.
Leave out names, dates and the question itself. Give at most 25 words and nothing else.
Example story: My flatmate took my laptop from my room and sold it.
Example answer: Theft in a dwelling house. Dishonestly taking movable property out of a person's possession without consent."""

# Modern word -> the code's own word. This list was first put in the prompt, and search got
# worse: the small model started using the listed words for everything. Code only adds a word
# when it is needed.
OLD_WORDS = {
    "vandal": "Mischief.",
    "incite": "Abetment, instigating a person.",
    "encourag": "Abetment, instigating a person.",
    "perjur": "False evidence.",
    "fraud": "Cheating.",
    "scam": "Cheating.",
    "blackmail": "Extortion.",
    "hiding an offender": "Harbouring offender.",
    "embezzle": "Criminal breach of trust.",
    "trespass": "House-trespass.",
}


def add_old_words(text):
    extra = [word for modern, word in OLD_WORDS.items() if modern in text.lower()]
    return " ".join([text, *dict.fromkeys(extra)])


@lru_cache(maxsize=2000)
def rephrase(question):
    return add_old_words(ask(question, system=SYSTEM, max_tokens=60))
