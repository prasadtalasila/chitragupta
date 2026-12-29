"""The words a query is ranked on beyond those typed, and how they are shown.

`added_terms` is called once, and every ranking path, the CLI note and the `--log` record read that
result, so none can describe an addition that was not ranked. A word both sources would add is added
once, by the acronym.
"""

from typing import NamedTuple

from chitragupta.core import events
from chitragupta.core.corpus.retrieval import (
    expansion as retrieval_expansion,
    spelling as retrieval_spelling,
)

ACRONYM = "acronym"
SPELLING = "spelling"


class Added(NamedTuple):
    typed: str
    term: str
    source: str


def added_terms(
    typed: list[str], context: list[str], tokenize, tokenize_item, excluded
) -> list[Added]:
    """`context` (`--y-prev`'s prose) is never corrected: that would guess at a word nobody searched
    for. The tokenizers and `excluded` are passed in because `retrieval` imports this module.
    """
    words = typed + context
    if not words:
        return []
    added = [Added(a, t, ACRONYM) for a, t in retrieval_expansion.expand(words, tokenize)]
    taken = set(words) | {entry.term for entry in added}
    for word, correction in retrieval_spelling.correct(typed, tokenize_item, excluded):
        if correction not in taken:
            added.append(Added(word, correction, SPELLING))
    return added


def describe(added: list[Added]) -> str:
    """Shared by `retrieval.md`'s `expanded` column and the CLI note so they cannot drift: `dt ->
    digital twin`, `strucutral ~> structural`, `;` between entries.
    """
    grouped: dict[tuple[str, str], list[str]] = {}
    for entry in added:
        grouped.setdefault((entry.source, entry.typed), []).append(entry.term)
    arrow = {ACRONYM: "->", SPELLING: "~>"}
    return "; ".join(
        f"{typed} {arrow[source]} {' '.join(terms)}" for (source, typed), terms in grouped.items()
    )


def announce(added: list[Added]) -> str:
    """Notes, for stderr: a genre skill parses `retrieve`'s stdout as a contract. `added` is what
    `retrieval.query_terms` returned, never recomputed.
    """
    acronyms = [entry for entry in added if entry.source == ACRONYM]
    if acronyms:
        events.note(f"  [note] acronym expansion added: {describe(acronyms)}")
    for entry in added:
        if entry.source == SPELLING:
            events.note(f"  [note] spelling: searched '{entry.term}' for '{entry.typed}'")
    return describe(added)
