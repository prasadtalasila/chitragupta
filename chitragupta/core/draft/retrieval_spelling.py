"""Query-side spelling correction for BM25 retrieval: a word the corpus has never seen also searches
the one corpus word a single typing slip away.

Add, never replace: the typed word stays. Only unseen words of five letters or more, with no digit;
candidates must occur in two or more papers, as the one-paper tail is mostly OCR noise. Off by
default: `dossier status` re-ranks recorded queries, so turning it on can show as drift. The
vocabulary never writes the cache.
"""

import sqlite3
import string

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import retrieval_cache
from chitragupta.core.ledger_citable import PARSED

MIN_LENGTH = 5
MIN_PAPERS = 2

# `(index, vocabulary)`, keyed on the index object's identity, as a file timestamp could miss two
# quick writes. One value, rebound whole.
_MEMO: tuple | None = None


def one_slip_variants(word: str) -> set[str]:
    splits = [(word[:i], word[i:]) for i in range(len(word) + 1)]
    letters = string.ascii_lowercase
    return (
        {a + b[1:] for a, b in splits if b}
        | {a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1}
        | {a + c + b[1:] for a, b in splits if b for c in letters}
        | {a + c + b for a, b in splits for c in letters}
    )


def _parsed_rows() -> list[sqlite3.Row]:
    """Read without a lock; none without a readable ledger, which the caller's own ledger read
    reports.
    """
    try:
        with ledger.reading() as con:
            return [row for row in ledger.all_items(con) if row["status"] == PARSED]
    except (ledger.NoLedger, sqlite3.Error):
        return []


def vocabulary(tokenize_item) -> dict[str, int]:
    """`tokenize_item` is passed in because `retrieval` imports this module."""
    global _MEMO
    index = retrieval_cache.read_only_index(_parsed_rows(), tokenize_item)
    memo = _MEMO
    if memo is not None and memo[0] is index:
        return memo[1]
    papers: dict[str, int] = {}
    for entry in index.values():
        for word in entry["term_freqs"]:
            papers[word] = papers.get(word, 0) + 1
    _MEMO = (index, papers)
    return papers


def correct(typed: list[str], tokenize_item, excluded: frozenset[str]) -> list[tuple[str, str]]:
    """`typed` is before acronym expansion. `excluded` is what was dropped on purpose, never added
    back.
    """
    if not config.SPELLING_CORRECTION:
        return []
    eligible = [w for w in dict.fromkeys(typed) if len(w) >= MIN_LENGTH and w.isalpha()]
    if not eligible:
        return []
    papers = vocabulary(tokenize_item)
    present = set(typed)
    added = []
    for word in eligible:
        if word in papers:
            continue
        found = [
            v
            for v in one_slip_variants(word)
            if papers.get(v, 0) >= MIN_PAPERS and v not in excluded
        ]
        if not found:
            continue
        best = min(found, key=lambda v: (-papers[v], v))
        if best not in present:
            present.add(best)
            added.append((word, best))
    return added
