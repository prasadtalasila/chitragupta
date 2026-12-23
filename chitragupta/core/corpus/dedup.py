"""Flags likely repeat imports of one paper under two citekeys. Advisory only: it never blocks a
sync or removes anything, since a shared title is only a heuristic.
"""

import re
from collections import defaultdict

from chitragupta.core.corpus.bib_reader import Reference
from chitragupta.core.corpus.doi import bare_doi


def _normalize_title(title: str) -> str:
    text = re.sub(r"[{}]", "", title).lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    normalized = " ".join(text.split())
    # "Untitled" is bib_reader's placeholder; without this every untitled entry would be flagged as
    # a duplicate of every other.
    return "" if normalized == "untitled" else normalized


def _normalize_doi(doi: str) -> str:
    return bare_doi(doi).lower()


def find_duplicates(references: list[Reference]) -> list[list[Reference]]:
    """Same-key duplicates never reach here: `bib_reader.read_library` drops and reports them."""
    by_doi: dict[str, list[Reference]] = defaultdict(list)
    by_title: dict[str, list[Reference]] = defaultdict(list)
    for ref in references:
        if ref.doi:
            by_doi[_normalize_doi(ref.doi)].append(ref)
        if ref.title:
            normalized_title = _normalize_title(ref.title)
            if normalized_title:
                by_title[normalized_title].append(ref)

    seen_groups: set[frozenset[str]] = set()
    groups: list[list[Reference]] = []
    for bucket in (by_doi, by_title):
        for refs in bucket.values():
            distinct = {r.citekey: r for r in refs}
            if len(distinct) < 2:
                continue
            group_key = frozenset(distinct)
            if group_key in seen_groups:
                continue
            seen_groups.add(group_key)
            groups.append(list(distinct.values()))
    return groups
