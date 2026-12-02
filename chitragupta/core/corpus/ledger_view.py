"""What `corpus ledger` shows, as data: one of five views of the ledger.

Read-only, not `ledger.connect()`, which migrates and takes the write
lock: inspecting must not interfere with a running sync. Standard
library only, so the command keeps its bare-python3 rung.
"""

import sqlite3
from typing import Annotated, Literal, TypedDict

from chitragupta.core import collection_filter, config, ledger_tables, results
from chitragupta.core.corpus import bib_collections, ledger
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


class LedgerRow(TypedDict):
    citekey: str
    title: str | None
    status: str
    failure_kind: str | None
    item_type: str | None
    year: str | int | None
    doi: str | None
    pdf_path: str | None
    parsed_path: str | None
    parse_error: str | None
    last_synced: str | None


class LedgerItem(Envelope, results.Noted):
    view: Literal["item"]
    citekey: str
    row: LedgerRow | None


class LedgerItems(Envelope, results.Noted):
    view: Literal["items"]
    status: str | None
    collection: str | None
    rows: list[LedgerRow]


class LedgerCollections(Envelope, results.Noted):
    view: Literal["collections"]
    lines: list[Annotated[str, results.PRE_RENDERED]]
    collections: list[bib_collections.CollectionEntry]


class LedgerAbsent(Envelope, results.Noted):
    view: Literal["no_ledger"]
    message: str


LedgerPayload = LedgerSummary | LedgerItem | LedgerItems | LedgerCollections | LedgerAbsent

INVOCATION = Invocation(
    "corpus ledger",
    Flag("list_all", "--list"),
    Option("status", "--status"),
    Option("citekey", "--citekey"),
    Option("collection", "--collection"),
    Flag("collections", "--collections"),
)


@results.command(INVOCATION)
def build_ledger(
    *,
    citekey: str | None = None,
    status: str | None = None,
    collection: str | None = None,
    list_all: bool = False,
    collections: bool = False,
) -> LedgerPayload:
    """Raises UnreadableLedger (exit 3) and UsageRefused (a `collection`
    naming none or several, exit 2). No ledger, or one needing a sync, is
    the `no_ledger` view: a stage, not a fault, and the session-start
    hook reads a non-zero exit as "will not start"."""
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
        if collections:
            return _collections(con)
        if citekey:
            return _item(con, citekey)
        if status or list_all or collection:
            return _items(con, status, collection)
        return _summary(con)
    except sqlite3.Error as exc:
        # A damaged page the first read missed (#1066): the same refusal.
        raise ledger.UnreadableLedger(
            config.LEDGER_PATH, exc, exit_code=ledger.EXIT_UNREADABLE
        ) from exc
    finally:
        con.close()


def ledger_verdict(payload: LedgerPayload) -> int:
    """1 for a `--citekey` the ledger lacks, so scripts need not parse prose."""
    return 1 if payload["view"] == "item" and payload["row"] is None else 0


def _row(row: sqlite3.Row) -> LedgerRow:
    present = row.keys()
    found = {field: row[field] if field in present else None for field in ROW_FIELDS}
    return {"citekey": row["citekey"], "title": row["title"], **found}


def _item(con: sqlite3.Connection, citekey: str) -> LedgerItem:
    row = con.execute("SELECT * FROM items WHERE citekey = ?", (citekey,)).fetchone()
    return {"view": "item", "citekey": citekey, "row": None if row is None else _row(row)}


def _items(con: sqlite3.Connection, status: str | None, collection: str | None) -> LedgerItems:
    """The collection filter runs in Python: a value resolves through the
    name table, then matches a subtree. It resolves even when no row
    matched, since the empty view names the resolved slug."""
    rows = con.execute(
        "SELECT * FROM items WHERE (? IS NULL OR status = ?) ORDER BY citekey",
        (status, status),
    ).fetchall()
    if collection is not None:
        try:
            collection = collection_filter.slug_for(con, collection)
        except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection) as exc:
            raise UsageRefused("\n".join(collection_filter.refusal(exc))) from exc
        members = collection_filter.members(con, rows, collection)
        rows = [r for r in rows if r["citekey"] in members]
    return {
        "view": "items",
        "status": status,
        "collection": collection,
        "rows": [_row(row) for row in rows],
    }


def _collections(con: sqlite3.Connection) -> LedgerCollections:
    rows = con.execute("SELECT citekey, collections FROM items").fetchall()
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
    return {
        "view": "summary",
        "ledger": str(config.LEDGER_PATH),
        "bib_file": config.BIB_FILE_PATH.name,
        "total": total,
        "counts": {status: counts.get(status, 0) for status in STATUSES},
        "failures": failures,
    }
