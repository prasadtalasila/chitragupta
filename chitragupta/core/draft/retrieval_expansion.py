"""Query-side acronym expansion for BM25 retrieval: an acronym's expansion joins the query at full
weight.

The vocabulary is `acronyms.py`'s, authored rather than derived, so ranking never depends on whether
the enrichment stage ran. Query side only: document-side expansion would rewrite the index on every
acronym-file edit. Off is structural: `expand` returns `[]` before loading anything.
"""

from typing import Callable

from chitragupta.core.draft import acronyms
from chitragupta.core import config


def expand(terms: list[str], tokenize: Callable[[str], list[str]]) -> list[tuple[str, str]]:
    """`(acronym, added term)` pairs, in query order. `tokenize` is passed in because `retrieval.py`
    imports this module, and so an expansion is tokenized exactly as the index was. A term already
    typed, or shared by two expansions, is added once.
    """
    if not config.ACRONYM_EXPANSION:
        return []
    vocabulary = {key.lower(): value for key, value in acronyms.load_vocabulary().items()}
    present = set(terms)
    added: list[tuple[str, str]] = []
    for term in terms:
        expansion = vocabulary.get(term)
        if expansion is None:
            continue
        for token in tokenize(expansion):
            if token in present:
                continue
            present.add(token)
            added.append((term, token))
    return added
