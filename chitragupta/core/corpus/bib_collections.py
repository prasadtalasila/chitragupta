"""Collection membership: slug paths, their names, and how they match. A bib without them has no
collections, which is not an error.

Slugs are frozen per collection id, so a rename keeps a recorded `scope.md` working; names may hold
`/` and are never split. Matching is subtree per segment (`a.b` selects `a.b.c`, not `a.bc`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import TypedDict

ITEM_SEPARATOR = ","
SEGMENT_SEPARATOR = "."
DISPLAY_JOINER = " / "
TABLE_NAME = "cg-collections"

_SEGMENT = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_SLUG_PATH = re.compile(rf"{_SEGMENT}(?:\.{_SEGMENT})*")


class CollectionEntry(TypedDict):
    slug: str
    display: str
    papers: int
    parsed: int


class UnknownCollection(ValueError):
    def __init__(self, wanted: str) -> None:
        self.wanted = wanted
        # `>` was the old `groups` nesting separator, so this scope predates slug paths.
        self.old_syntax = ">" in wanted
        super().__init__(f"no collection {wanted!r}")


class AmbiguousCollection(ValueError):
    def __init__(self, wanted: str, slugs: list[str]) -> None:
        self.wanted = wanted
        self.slugs = slugs
        super().__init__(f"{wanted!r} names {len(slugs)} collections")


def is_slug_path(value: str) -> bool:
    return bool(_SLUG_PATH.fullmatch(value))


def parse(value: str | None) -> tuple[str, ...]:
    """A malformed path is dropped, not repaired. Order is preserved, so a re-export writes the same
    JSON for an unchanged entry and the ledger does not churn.
    """
    if not value:
        return ()
    paths: list[str] = []
    for raw in value.split(ITEM_SEPARATOR):
        path = raw.strip()
        if is_slug_path(path) and path not in paths:
            paths.append(path)
    return tuple(paths)


def _with_ancestors(path: str) -> list[str]:
    segments = path.split(SEGMENT_SEPARATOR)
    return [SEGMENT_SEPARATOR.join(segments[:depth]) for depth in range(1, len(segments) + 1)]


def display_paths(names: dict[str, str], paths: Iterable[str]) -> dict[str, str]:
    """Every known slug path, ancestors included, mapped to its display path. A level the table has
    no row for shows its own slug segment.
    """
    known = {a for path in [*names, *paths] for a in _with_ancestors(path)}
    return {
        path: DISPLAY_JOINER.join(
            names.get(prefix, prefix.rsplit(SEGMENT_SEPARATOR, 1)[-1])
            for prefix in _with_ancestors(path)
        )
        for path in sorted(known)
    }


def matches(collections: "tuple[str, ...] | list[str]", wanted: str) -> bool:
    if not wanted:
        return False
    prefix = wanted + SEGMENT_SEPARATOR
    return any(path == wanted or path.startswith(prefix) for path in collections)


def _normalised_display(value: str) -> str:
    collapsed = re.sub(r"\s+", " ", value.strip())
    return re.sub(r" ?/ ?", "/", collapsed).casefold()


def resolve(wanted: str, names: dict[str, str], paths: Iterable[str]) -> str:
    """A display path is compared whole (case and spacing around `/` ignored), so a name holding `/`
    resolves. A typo raises rather than silently matching nothing.
    """
    shown = display_paths(names, paths)
    # Only a lower-case value is read as a slug, so `Medical` cannot quietly
    # become `medical` beside a `medical-1`. A `scope.md` note is cut only
    # after whitespace, so `C# projects` survives.
    head = re.split(r"\s+#", wanted.strip(), maxsplit=1)[0]
    if head == head.lower() and head in shown:
        return head
    target = _normalised_display(wanted)
    hits = [path for path, display in shown.items() if _normalised_display(display) == target]
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise AmbiguousCollection(wanted, hits)
    raise UnknownCollection(wanted)


def of_row(row) -> tuple[str, ...]:
    """A row from any schema version: NULL, a missing column, bad JSON or a tuple row all read as
    "none", since a ledger row should narrow a filter, never stop a search.
    """
    try:
        value = row["collections"]
    except (IndexError, KeyError, TypeError):
        return ()
    try:
        loaded = json.loads(value) if value else []
    except (TypeError, ValueError):
        return ()
    return tuple(str(p) for p in loaded) if isinstance(loaded, list) else ()


def _is_parsed(row) -> bool:
    try:
        return row["status"] == "parsed"
    except (IndexError, KeyError, TypeError):
        return False


def entries(rows, names: dict[str, str]) -> list[CollectionEntry]:
    """Counts include the subtree; empty named collections count 0. In slug order."""
    by_citekey = [of_row(row) for row in rows]
    parsed = [_is_parsed(row) for row in rows]
    shown = display_paths(names, [path for paths in by_citekey for path in paths])
    return [
        {
            "slug": path,
            "display": display,
            "papers": sum(matches(paths, path) for paths in by_citekey),
            "parsed": sum(matches(paths, path) and done for paths, done in zip(by_citekey, parsed)),
        }
        for path, display in shown.items()
    ]


def report(found: list[CollectionEntry]) -> list[str]:
    if not found:
        return [
            "No collections recorded.",
            "Collections come from the cg-collections field chitragupta-importer "
            "writes; see docs/IMPORT-CORPUS.md.",
        ]
    slug_width = max(len(entry["slug"]) for entry in found)
    display_width = max(len(entry["display"]) for entry in found)
    lines = [
        f"  {entry['slug']:<{slug_width}}  {entry['display']:<{display_width}}"
        f"  {entry['papers']} ({entry['parsed']} parsed)"
        for entry in found
    ]
    return lines + ["", f"  {len(found)} collection(s)."]
