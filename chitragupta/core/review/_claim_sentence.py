"""The sentence a citation sits in, with its citation markup tidied away: what
`citation_provenance.claims()` quotes and scores.
"""

import re

from chitragupta.core.draft import citation_gate
from chitragupta.core import sentences


_PARENTHETICAL_CITE = re.compile(r"\[@[^\]]+\]|\\citep?\{[^}]*\}")


# Narrative `\citet` is a noun phrase inside the grammar, so it becomes `[...]` rather than nothing
# (#570), and not author-year text: the claim is scored by word overlap with the cited paper, which
# contains its authors' names. Only `\citet`: `\textcite`, `\citealt` and bare `@key` are a known
# gap.
_NARRATIVE_CITE = re.compile(r"\\citet\{[^}]*\}")


def sentence_around(text: str, citekey: str) -> str:
    """Membership uses `citation_gate`'s extractor, not a substring test, which would also match a
    suffixed sibling `{citekey}a`.
    """
    for part in sentences.split(text):
        if citekey in citation_gate.extract_citekeys_from_line(part):
            return _tidy(part)
    return _tidy(text)


def _tidy(text: str) -> str:
    stripped = _PARENTHETICAL_CITE.sub("", _NARRATIVE_CITE.sub("[...]", text))
    # `\s++` (possessive): `\s+` backtracks quadratically on long whitespace (Sonar S8786).
    stripped = re.sub(r"\s++([.,;:!?)])", r"\1", stripped)
    stripped = re.sub(r"\(\s+", "(", stripped)
    return re.sub(r"\s{2,}", " ", stripped).strip(" ,;:")
