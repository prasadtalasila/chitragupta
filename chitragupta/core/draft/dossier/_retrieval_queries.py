"""What `retrieval.md` was searched for: the distinct queries a draft ran, paired with the
collection or origin each was scoped to.
"""

from pathlib import Path

from chitragupta.core.draft.dossier_files import RETRIEVAL_MD, _REVISION_MARKER_MODE
from chitragupta.core.draft.dossier_rows import raw_cells, unescaped


def _retrieval_rows(dossier: Path) -> list[list[str]]:
    """Twelve cells: date, mode, query, asked, results, chars, collection, origin, expanded, k1, b,
    section. An integer `chars` cell tells a logged call from the header rows. Older widths are
    padded with empty cells, which is why every column is appended at the *end*. **Ten is
    deliberately not accepted**: nothing ever wrote a `k1` without `b`, so a ten-cell row is torn.
    """
    path = dossier / RETRIEVAL_MD
    if not path.is_file():
        return []
    rows: list[list[str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        # Split on unescaped pipes only.
        cells = [cell.strip() for cell in raw_cells(line)]
        if len(cells) not in (6, 7, 8, 9, 11, 12):
            continue
        try:
            int(cells[5])
        except ValueError:
            continue
        cells += [""] * (12 - len(cells))
        rows.append(cells)
    return rows


def recorded_queries(dossier: Path) -> list[str]:
    """First seen first. Skips `mark_revision` boundary rows, whose third cell is a label. Ignores
    collection; drift reads `recorded_queries_with_collection` instead.
    """
    seen: dict[str, None] = {}
    for cells in _retrieval_rows(dossier):
        if cells[1] == _REVISION_MARKER_MODE:
            continue
        # Unescape the pipe so the ranker sees the query as typed.
        query = unescaped(cells[2]).strip()
        if query:
            seen[query] = None
    return list(seen)


def recorded_queries_with_collection(dossier: Path) -> list[tuple[str, str]]:
    """First seen first. Empty collection means corpus-wide. Deduplicated on the *pair*, or a scoped
    call would silently widen.
    """
    seen: dict[tuple[str, str], None] = {}
    for cells in _retrieval_rows(dossier):
        if cells[1] == _REVISION_MARKER_MODE:
            continue
        query = unescaped(cells[2]).strip()
        if not query:
            continue
        collection = unescaped(cells[6]).strip()
        seen[(query, collection)] = None
    return list(seen)


def recorded_queries_with_origin(dossier: Path) -> list[tuple[str, str]]:
    """First seen first. An empty origin is neither declared nor extended, so callers must treat it
    as out of scope, not compliance.
    """
    return [(query, origin) for query, origin, _ in recorded_queries_with_evidence(dossier)]


def _returned_something(cell: str) -> bool:
    """An unreadable (hand-edited) cell reads as **True**: reading a typo as "returned nothing"
    would manufacture a finding.
    """
    try:
        return int(cell) > 0
    except ValueError:
        return True


def recorded_queries_with_evidence(dossier: Path) -> list[tuple[str, str, bool]]:
    """First seen first. **Binary, not a count**: an unattended check must not optimise a continuous
    score. **Folded before deduplicating**, so a query that returned nothing and later something
    reads as evidence retrieved.
    """
    seen: dict[tuple[str, str], bool] = {}
    for cells in _retrieval_rows(dossier):
        if cells[1] == _REVISION_MARKER_MODE:
            continue
        query = unescaped(cells[2]).strip()
        if not query:
            continue
        origin = unescaped(cells[7]).strip()
        key = (query, origin)
        seen[key] = seen.get(key, False) or _returned_something(cells[4])
    return [(query, origin, evidence) for (query, origin), evidence in seen.items()]


def recorded_queries_with_section(dossier: Path) -> dict[str, str]:
    """The section each query's last call named, for the calls that named one."""
    found: dict[str, str] = {}
    for cells in _retrieval_rows(dossier):
        section = unescaped(cells[11]).strip()
        if cells[1] != _REVISION_MARKER_MODE and section:
            found[unescaped(cells[2]).strip()] = section
    return found
