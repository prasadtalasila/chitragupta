"""The kinds of review report, and which draft a filed one belongs to. Outside the review layer,
since a dossier's backup and its steps read them too.
"""

import re
from collections.abc import Mapping
from pathlib import Path

# Value is the suffix between the draft's stem and the extension (survey.provenance.md).
AIDS = {
    "provenance": "Citation provenance",
    "verbatim": "Verbatim scan",
    "coverage": "Citation coverage",
    "synthesis": "Multi-source synthesis",
    "figure": "TikZ layout check",
    "uncited": "Uncited prose",
    "quotation": "Quotation integrity",
    "agenda": "Agenda",
    "support": "Claim support",
    "union": "Citekey union",
    "digest": "Verbatim digest",
    "authorship": "Authorship",
    "reader": "Reader read-through",
}


def recorded_name(payload: Mapping[str, object]) -> str | None:
    """The file name a filed payload says it is of, in either path style; None if it names none."""
    recorded = payload.get("draft")
    return re.split(r"[\\/]", recorded)[-1] if isinstance(recorded, str) else None


def filed_for(draft: Path, payload: Mapping[str, object]) -> bool:
    """By file name alone, never by path: a moved or restored project still reads its own reports.
    `a.md` and `a.tex` share one report file, so the name is what tells their reports apart.
    """
    name = recorded_name(payload)
    return name is None or name == Path(draft).name
