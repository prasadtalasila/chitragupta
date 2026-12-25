"""What `corpus ledger` shows, as data. Read-only, not `ledger.connect()`, which migrates and takes
the write lock: inspecting must not interfere with a running sync. Standard library only, so the
command keeps its bare-python3 rung.
"""

import json
import sqlite3
from dataclasses import dataclass
from typing import Annotated, Literal, TypedDict

from chitragupta.core import collection_filter, config, ledger_citable, ledger_tables, results
from chitragupta.core.corpus import bib_collections, bib_names, ledger, ledger_find
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option
from chitragupta.core.refusals import UsageRefused

STATUSES = ("parsed", "no_pdf", "discovered", "parse_failed")

ROW_FIELDS = (
    "status",
    "failure_kind",
    "item_type",
    "year",
    "doi",
    "pdf_path",
    "parsed_path",
    "parse_error",
    "last_synced",
)


# Every column, and whether a draft may cite the row, decided where the gate decides it.
_COLUMNS = f"*, {ledger_citable.CITABLE} AS citable"


class LedgerFailures(TypedDict):
    deterministic: int
    transient: int


class LedgerSummary(Envelope, results.Noted):
    view: Literal["summary"]
    ledger: str
    bib_file: str
    total: int
    counts: dict[str, int]
    failures: LedgerFailures
    last_synced: str | None


class LedgerRow(TypedDict):
    citekey: str
    title: str | None
    authors: list[str]
    status: str
    failure_kind: str | None
    item_type: str | None
    year: str | int | None
    doi: str | None
    pdf_path: str | None
    parsed_path: str | None
    parse_error: str | None
    last_synced: str | None
    citable: bool


class LedgerItem(Envelope, results.Noted):
    view: Literal["item"]
    citekey: str
    row: LedgerRow | None


class LedgerItems(Envelope, results.Noted):
    view: Literal["items"]
    status: str | None
    collection: str | None
    find: str | None
    field: str
    author: str | None
    sort: str
    desc: bool
    rows: list[LedgerRow]


class LedgerFound(Envelope, results.Noted):
    view: Literal["found"]
    find: str
    limit: int
    citekeys: list[LedgerRow]
    authors: list[ledger_find.FoundAuthor]
    titles: list[LedgerRow]
    counts: ledger_find.FoundCounts


class LedgerCollections(Envelope, results.Noted):
    view: Literal["collections"]
    lines: list[Annotated[str, results.PRE_RENDERED]]
    collections: list[bib_collections.CollectionEntry]


class LedgerAbsent(Envelope, results.Noted):
    view: Literal["no_ledger"]
    message: str


LedgerPayload = (
    LedgerSummary | LedgerItem | LedgerItems | LedgerFound | LedgerCollections | LedgerAbsent
)

INVOCATION = Invocation(
    "corpus ledger",
    Flag("list_all", "--list"),
    Option("status", "--status"),
    Option("citekey", "--citekey"),
    Option("collection", "--collection"),
    Flag("collections", "--collections"),
    Option("find", "--find"),
    Option("field", "--in", default="all"),
    Option("author", "--author"),
    Option("sort", "--sort"),
    Flag("desc", "--desc"),
    Flag("grouped", "--grouped"),
    Option("limit", "--limit", kind="int", default=ledger_find.DEFAULT_LIMIT),
)


@results.command(INVOCATION)
def build_ledger(  # pylint: disable=too-many-arguments
    *,
    citekey: str | None = None,
    status: str | None = None,
    collection: str | None = None,
    list_all: bool = False,
    collections: bool = False,
    find: str | None = None,
    field: str = "all",
    author: str | None = None,
    sort: str | None = None,
    desc: bool = False,
    grouped: bool = False,
    limit: int = ledger_find.DEFAULT_LIMIT,
) -> LedgerPayload:
    """Raises UnreadableLedger and UsageRefused (a `collection` naming none or several, or a search
    option out of bounds). No ledger, or one needing a sync, is the `no_ledger` view, not a fault:
    the session-start hook reads a non-zero exit as "will not start".
    """
    search = _Search(find, field, author, sort, desc, grouped, limit)
    search.check()
    try:
        con = ledger.read_connection()
    except ledger.UnreadableLedger as exc:
        exc.exit_code = ledger.EXIT_UNREADABLE
        raise
    except ledger.NoLedger as exc:
        return {"view": "no_ledger", "message": str(exc)}
    # Columns by name, so adding one cannot shift the output.
    con.row_factory = sqlite3.Row
    try:
        with ledger.unreadable_refused():
            if collections:
                return _collections(con)
            if citekey:
                return _item(con, citekey)
            if status or list_all or collection or search.lists():
                return _items(con, status, collection, search)
            return _summary(con)
    finally:
        con.close()


def ledger_verdict(payload: LedgerPayload) -> int:
    """1 for a `--citekey` the ledger lacks, so scripts need not parse prose."""
    return 1 if payload["view"] == "item" and payload["row"] is None else 0


def _authors(row: sqlite3.Row) -> list[str]:
    fields = row["bib_fields"] if "bib_fields" in row.keys() else None
    names, _truncated = bib_names.split_authors(json.loads(fields or "{}").get("author", ""))
    return [bib_names.full_name(name) for name in names]


def _row(row: sqlite3.Row) -> LedgerRow:
    present = row.keys()
    found = {field: row[field] if field in present else None for field in ROW_FIELDS}
    found["citable"] = bool(row["citable"])
    return {"citekey": row["citekey"], "title": row["title"], "authors": _authors(row), **found}


def _item(con: sqlite3.Connection, citekey: str) -> LedgerItem:
    row = con.execute(f"SELECT {_COLUMNS} FROM items WHERE citekey = ?", (citekey,)).fetchone()
    return {"view": "item", "citekey": citekey, "row": None if row is None else _row(row)}


@dataclass(frozen=True)
class _Search:  # pylint: disable=too-many-instance-attributes
    find: str | None
    field: str
    author: str | None
    sort: str | None
    desc: bool
    grouped: bool
    limit: int

    def check(self) -> None:
        if self.field not in ledger_find.FIELDS:
            raise UsageRefused(f"--in must be one of {', '.join(ledger_find.FIELDS)}.")
        if self.sort is not None and self.sort not in ledger_find.SORTS:
            raise UsageRefused(f"--sort must be one of {', '.join(ledger_find.SORTS)}.")
        if self.grouped and self.find is None:
            raise UsageRefused("--grouped needs --find.")
        if self.grouped and (self.sort is not None or self.desc):
            raise UsageRefused("--grouped ranks each group itself: drop --sort and --desc.")
        if self.limit < 1:
            raise UsageRefused("--limit must be 1 or more.")

    def lists(self) -> bool:
        return any(v is not None for v in (self.find, self.author, self.sort)) or self.desc

    def apply(self, rows: list[LedgerRow]) -> list[LedgerRow]:
        if self.author is not None:
            rows = ledger_find.by_author(rows, self.author)
        if self.find is not None:
            rows = ledger_find.find(rows, self.find, self.field)
        sort = ledger_find.resolved_sort(self.sort, self.find)
        return ledger_find.ordered(rows, sort, self.desc, self.find)


def _filtered(
    con: sqlite3.Connection, status: str | None, collection: str | None
) -> tuple[list[sqlite3.Row], str | None]:
    """The collection filter runs in Python: a value resolves through the name table, then matches a
    subtree. It resolves even when no row matched, since the empty view names the resolved slug.
    """
    rows = con.execute(
        f"SELECT {_COLUMNS} FROM items WHERE (? IS NULL OR status = ?) ORDER BY citekey",
        (status, status),
    ).fetchall()
    if collection is None:
        return rows, None
    try:
        collection = collection_filter.slug_for(con, collection)
    except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection) as exc:
        raise UsageRefused("\n".join(collection_filter.refusal(exc))) from exc
    members = collection_filter.members(con, rows, collection)
    return [r for r in rows if r["citekey"] in members], collection


def _items(
    con: sqlite3.Connection, status: str | None, collection: str | None, search: _Search
) -> LedgerItems | LedgerFound:
    found, collection = _filtered(con, status, collection)
    rows = [_row(row) for row in found]
    if search.grouped:
        if search.author is not None:
            rows = ledger_find.by_author(rows, search.author)
        groups = ledger_find.grouped(rows, search.find, search.limit)
        return {"view": "found", "find": search.find, "limit": search.limit, **groups}
    return {
        "view": "items",
        "status": status,
        "collection": collection,
        "find": search.find,
        "field": search.field,
        "author": search.author,
        "sort": ledger_find.resolved_sort(search.sort, search.find),
        "desc": search.desc,
        "rows": search.apply(rows),
    }


def _collections(con: sqlite3.Connection) -> LedgerCollections:
    rows = con.execute("SELECT citekey, collections, status FROM items").fetchall()
    found = bib_collections.entries(rows, ledger_tables.collection_names(con))
    return {"view": "collections", "lines": bib_collections.report(found), "collections": found}


def _summary(con: sqlite3.Connection) -> LedgerSummary:
    counts = dict(con.execute("SELECT status, count(*) FROM items GROUP BY status"))
    total = sum(counts.values())
    failures: LedgerFailures = {"deterministic": 0, "transient": 0}
    if total:
        try:
            kinds = ledger.failure_counts(con)
            failures = {"deterministic": kinds["deterministic"], "transient": kinds["transient"]}
        except sqlite3.OperationalError:
            # Predates failure_kind; read-only, so sync migrates it.
            pass
    (last_synced,) = con.execute("SELECT MAX(last_synced) FROM items").fetchone()
    return {
        "view": "summary",
        "ledger": str(config.LEDGER_PATH),
        "bib_file": config.BIB_FILE_PATH.name,
        "total": total,
        "counts": {status: counts.get(status, 0) for status in STATUSES},
        "failures": failures,
        "last_synced": last_synced,
    }
