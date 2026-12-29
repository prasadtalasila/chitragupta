"""The one rule for reading words off text, and its two named settings. `vocabulary_digest` versions
both BM25 caches, so an edit here needs no hand bump.

The verbatim tier keeps every word, reads letters outside a-z and versions its own caches, so it
deliberately does not borrow `WORD`; `tests/core/corpus/test_tokens.py` pins that on ASCII text it
splits where these do.
"""

import hashlib
import re
from typing import NamedTuple

# Applied to already-lowercased text: on raw text it splits "Configuration" into "onfiguration".
WORD = re.compile(r"[a-z0-9]+")


class Rule(NamedTuple):
    """`stopwords` are dropped whatever their length."""

    floor: int
    stopwords: frozenset[str]


CORE_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "on",
        "in",
        "for",
        "and",
        "to",
        "with",
        "is",
        "are",
        "be",
        "this",
        "that",
        "as",
        "by",
        "from",
        "at",
    }
)

# What BM25 indexes and ranks on, documents and queries alike. Floor 2: "AI", "DT", "5G" are
# content words.
INDEX = Rule(floor=2, stopwords=CORE_STOPWORDS)

# Question words that out-compete the subject terms. Dropped from queries only, so not in INDEX's
# digest.
INTERROGATIVES = frozenset(
    {
        "what",
        "why",
        "how",
        "who",
        "whom",
        "whose",
        "which",
        "when",
        "where",
        "can",
        "could",
        "would",
        "should",
        "will",
        "shall",
        "does",
        "did",
    }
)

# Claim-matching words: stricter than INDEX and never looser, or a match could rest on a word
# retrieval could not rank by.
DISTINCTIVE = Rule(
    floor=3,
    stopwords=CORE_STOPWORDS
    | {
        "it",
        "its",
        "can",
        "has",
        "have",
        "was",
        "were",
        "which",
        "such",
        "these",
        "those",
        "their",
        "than",
        "then",
        "but",
        "not",
        "also",
    },
)


def words(text: str, rule: Rule) -> list[str]:
    # This runs over every document on a rebuild.
    floor, stopwords = rule
    return [w for w in WORD.findall(text.lower()) if len(w) >= floor and w not in stopwords]


def vocabulary_digest(rule: Rule) -> str:
    """Moves whenever `rule` would split text differently. Stopwords are sorted: frozenset order
    follows PYTHONHASHSEED and would invalidate the caches every run.
    """
    spelled = repr((WORD.pattern, rule.floor, sorted(rule.stopwords)))
    return hashlib.sha256(spelled.encode("utf-8")).hexdigest()[:8]


def index_version(schema: int) -> str:
    """`schema` is hand-bumped, for non-vocabulary changes."""
    return f"{schema}-{vocabulary_digest(INDEX)}"
