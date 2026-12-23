"""The `draft style` finding for a draft's recorded glossary disagreeing with the acronym
vocabulary, which Vale never reads. It does not scan the draft body.
"""

from pathlib import Path

from chitragupta.core.draft import acronyms
from chitragupta.core.draft import dossier

RULE = "chitragupta.AcronymDrift"


def findings(draft: Path) -> list[dict]:
    """`line` is always 0: the mismatch is between two files. `[]` for a draft outside content/,
    which has no dossier.
    """
    try:
        glossary = dossier.glossary_terms(draft)
    except dossier.DossierError:
        return []
    stale = acronyms.stale_expansions(glossary)
    return [
        {
            "rule": RULE,
            "match": term,
            "line": 0,
            "message": (
                f"'{term}' is defined in this draft's glossary as "
                f"'{glossary_expansion}', but the current acronym "
                f"vocabulary defines it as '{vocabulary_expansion}' "
                "(WRITING-STANDARDS.md §9). Checked against the "
                "dossier's recorded glossary, not the draft's own prose."
            ),
            "severity": "suggestion",
            "count": 1,
        }
        for term, (glossary_expansion, vocabulary_expansion) in sorted(stale.items())
    ]
