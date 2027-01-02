"""What chitragupta-importer writes into a bib besides the entries, and notices for a bib or config
still set up for the `groups` field, which is no longer read.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from chitragupta.core.corpus import bib_collections, bib_comments
from chitragupta.core import config, events
from chitragupta.core.citekey_safety import citekey_problem


@dataclass
class Tables:
    """The two tables, plus `{table: version}` for any version not known."""

    collection_names: dict[str, str] = field(default_factory=dict)
    declared_renames: dict[str, str] = field(default_factory=dict)
    unknown: dict[str, str] = field(default_factory=dict)

    def problems(self) -> dict[str, int]:
        """An unknown table version is a bib-integrity problem: its rows were read, but a column may
        now mean something this code does not know.
        """
        return {
            f"{name} table {version or '(no version)'} (this chitragupta reads "
            f"{bib_comments.KNOWN_VERSION})": 1
            for name, version in self.unknown.items()
        }


COLLECTIONS_FIELD = "cg-collections"
RENAMES_TABLE = "cg-renames"
# Looked for only so sync can say it is no longer read.
LEGACY_GROUPS_FIELD = "groups"


def _is_citekey(value: str) -> bool:
    return citekey_problem(value) is None


def _table(blocks, name, bib_name, unknown, valid_key, valid_value=None) -> dict[str, str]:
    table = bib_comments.read_tables(blocks, name, valid_key)
    if table is None:
        return {}
    if table.version != bib_comments.KNOWN_VERSION:
        unknown[name] = table.version
        events.report(
            f"  WARNING: {bib_name} has a {name} {table.version or '(no version)'} "
            f"table; this chitragupta reads {bib_comments.KNOWN_VERSION}. Read the "
            "first two fields of each row; upgrade chitragupta to read the rest."
        )
    rows = dict(table.rows)
    if valid_value is not None:
        rows = {key: value for key, value in table.rows if valid_value(value)}
    skipped = [*table.skipped, *(f"{k}\t{v}" for k, v in table.rows if k not in rows)]
    if skipped:
        events.report(
            f"  WARNING: {len(skipped)} row(s) of the {name} table skipped "
            f"(not a valid key): {skipped[0]!r}"
        )
    return rows


def _warn_legacy_collections(entries, bib_name) -> None:
    if config.LEGACY_COLLECTIONS_FIELD:
        events.report(
            "  config: [bib] collections_field is no longer read (collections now "
            "come from cg-collections); remove it from config.toml"
        )
    has_groups = any(e.get(LEGACY_GROUPS_FIELD) for e in entries)
    if has_groups and not any(e.get(COLLECTIONS_FIELD) for e in entries):
        events.report(
            f"  WARNING: {bib_name} has `groups` fields but no `cg-collections`: "
            "chitragupta no longer reads `groups`, so no paper is in a collection. "
            "Collections now come from chitragupta-importer (docs/IMPORT-CORPUS.md)."
        )


def collections(entry: dict) -> tuple[str, ...]:
    return bib_collections.parse(entry.get(COLLECTIONS_FIELD))


def read(raw_text: str, entries: list[dict], bib_name: str) -> Tables:
    _warn_legacy_collections(entries, bib_name)
    blocks = bib_comments.comment_blocks(raw_text)
    unknown: dict[str, str] = {}
    names = _table(
        blocks, bib_collections.TABLE_NAME, bib_name, unknown, bib_collections.is_slug_path
    )
    renames = _table(blocks, RENAMES_TABLE, bib_name, unknown, _is_citekey, _is_citekey)
    return Tables(names, renames, unknown)
