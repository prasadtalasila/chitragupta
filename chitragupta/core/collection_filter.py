"""`--collection`, resolved once against the ledger and applied the same way by every command.

A value naming no collection, or several, is refused rather than returning nothing, which would read
as "no such paper".
"""

from __future__ import annotations

import sqlite3

from chitragupta.core.corpus import bib_collections, ledger
from chitragupta.core import ledger_tables
from chitragupta.core.refusals import UsageRefused


def _known(con: sqlite3.Connection) -> tuple[dict[str, str], list[str]]:
    paths = [
        path
        for (value,) in con.execute("SELECT collections FROM items")
        for path in bib_collections.of_row({"collections": value})
    ]
    return ledger_tables.collection_names(con), paths


def slug_for(con: sqlite3.Connection, collection: str) -> str:
    return bib_collections.resolve(collection, *_known(con))


def display_of(con: sqlite3.Connection, slug: str) -> str:
    """The display path of a slug the ledger has, or the slug itself where that names several."""
    shown = bib_collections.display_paths(*_known(con))[slug]
    try:
        return shown if slug_for(con, shown) == slug else slug
    except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection):
        return slug


def members(con: sqlite3.Connection, items, collection: str | None) -> set[str] | None:
    """None for no filter. Raises as `slug_for` does."""
    if collection is None:
        return None
    slug = slug_for(con, collection)
    return {
        item["citekey"]
        for item in items
        if bib_collections.matches(bib_collections.of_row(item), slug)
    }


def refusal(exc: ValueError) -> list[str]:
    if isinstance(exc, bib_collections.AmbiguousCollection):
        return [f"{exc.wanted!r} names {len(exc.slugs)} collections; pass one slug path:"] + [
            f"  {slug}" for slug in exc.slugs
        ]
    lines = [f"no collection {exc.wanted!r}; run `chitragupta corpus ledger --collections`"]
    if getattr(exc, "old_syntax", False):
        lines.append(
            "collection paths are now slug paths (digital-twin.dt-platforms) or display "
            "paths with '/' (\"Digital Twin/DT Platforms\")"
        )
    return lines


def resolve(collection: str | None) -> str | None:
    """Resolved before the search so `--log` records the slug actually used."""
    if collection is None:
        return None
    try:
        with ledger.reading() as con:
            return slug_for(con, collection)
    except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection) as exc:
        raise UsageRefused("\n".join(refusal(exc))) from exc
