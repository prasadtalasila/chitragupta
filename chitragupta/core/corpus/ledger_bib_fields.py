"""Encoding a `bib_reader.Reference`'s bibliographic fields into the two JSON ledger columns,
`bib_fields` and `collections`.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Type hint only: citation_gate must not require bibtexparser.
    from chitragupta.core.corpus.bib_reader import Reference


# An allowlist, so per-host export noise (`file`, `abstract`, timestamps) does not churn the
# ledger; title/year/doi have their own columns.
_BIB_FIELDS_KEPT = (
    "author",
    "editor",
    "journal",
    "journaltitle",
    "booktitle",
    "series",
    "volume",
    "number",
    "pages",
    "publisher",
    "institution",
    "school",
    "address",
    "location",
    "edition",
    "howpublished",
    "organization",
    "eprint",
    "eprinttype",
    "archiveprefix",
    "primaryclass",
)


def collections_json(ref: Reference) -> str | None:
    """None for none, so the column stays NULL as a pre-migration row's does."""
    return json.dumps(list(ref.collections)) if ref.collections else None


def bib_fields_json(ref: Reference) -> str | None:
    """None for none, so "no such fields" and "predates the column" read alike."""
    kept = {
        key: value
        for key, value in ref.fields.items()
        if key.lower() in _BIB_FIELDS_KEPT and str(value).strip()
    }
    # sort_keys, so an unchanged entry re-syncs byte-identical.
    return json.dumps(kept, sort_keys=True) if kept else None
