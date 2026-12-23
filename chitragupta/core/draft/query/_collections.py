"""The collection a query is held to. Its name is kept beside its slug, so a saved query can still
name it once it has left the `.bib`.
"""

import sqlite3
from typing import TypedDict

from chitragupta.core import collection_filter, ledger_paths, ledger_tables
from chitragupta.core.corpus import bib_collections, ledger
from chitragupta.core.ledger_citable import PARSED


class QueryCollection(TypedDict):
    slug: str
    name: str


def named(collection: str | None) -> QueryCollection | None:
    """Refused, as every `--collection` is, when it names none or several."""
    slug = collection_filter.resolve(collection)
    if slug is None:
        return None
    with ledger.reading() as con:
        names = ledger_tables.collection_names(con)
    return QueryCollection(slug=slug, name=bib_collections.display_paths(names, [slug])[slug])


def slug_of(collection: QueryCollection | None) -> str | None:
    return collection["slug"] if collection else None


def parsed_rows(slug: str | None) -> list[sqlite3.Row]:
    """Every parsed paper, or the collection's. A collection that is gone has none."""
    with ledger.reading() as con:
        rows = [row for row in ledger.all_items(con) if row["status"] == PARSED]
    if slug is None:
        return rows
    return [row for row in rows if bib_collections.matches(bib_collections.of_row(row), slug)]


def without_text(slug: str) -> int:
    files = [ledger_paths.parsed_file(row["parsed_path"]) for row in parsed_rows(slug)]
    return sum(path is None or not path.is_file() for path in files)
