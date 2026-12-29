"""Read-only ledger access for the overlap index. Not `ledger.connect()`, which writes and so breaks
the index's "no writer lock" contract.
"""

import sqlite3

from chitragupta.core.corpus import ledger
from chitragupta.core import ledger_paths


def _ledger_connect_ro() -> sqlite3.Connection | None:
    # A ledger needing a sync, or one SQLite will not read, is raised: this feeds the verbatim
    # check, where `None` would be a silent pass.
    try:
        return ledger.read_connection()
    except (ledger.StaleLedger, ledger.UnreadableLedger):
        raise
    except ledger.NoLedger:
        return None


def _present_path(parsed_path: str) -> str | None:
    """`None` unless it is inside `content/parsed/` and on disk. The column is data, and every
    overlap consumer reaches `parsed_path` through here, so this is the one confinement gate.
    """
    parsed = ledger_paths.parsed_file(parsed_path)
    return str(parsed) if parsed is not None and parsed.exists() else None


def ledger_item(citekey: str) -> "tuple[str, str] | None":
    con = _ledger_connect_ro()
    if con is None:
        return None
    try:
        row = con.execute(
            "SELECT pdf_hash, parsed_path FROM items "
            "WHERE citekey = ? AND status = 'parsed' "
            "AND pdf_hash IS NOT NULL AND parsed_path IS NOT NULL",
            (citekey,),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        return None
    pdf_hash, parsed_path = row
    present = _present_path(parsed_path)
    return None if present is None else (pdf_hash, present)


def _ledger_items() -> list[tuple[str, str, str]]:
    """A deleted file is skipped, not fingerprinted as empty."""
    con = _ledger_connect_ro()
    if con is None:
        return []
    try:
        rows = con.execute(
            "SELECT citekey, pdf_hash, parsed_path FROM items "
            "WHERE status = 'parsed' AND pdf_hash IS NOT NULL AND parsed_path IS NOT NULL"
        ).fetchall()
    finally:
        con.close()
    return [(ck, h, present) for ck, h, p in rows if (present := _present_path(p))]


def parsed_reach() -> tuple[int, list[str]]:
    """`(parsed rows, citekeys of those whose text is not on disk)`: `_ledger_items` skips the
    second silently, so a scan must ask, or it reads a corpus it never saw as clean.
    """
    con = _ledger_connect_ro()
    if con is None:
        return 0, []
    try:
        rows = con.execute(
            "SELECT citekey, parsed_path FROM items "
            "WHERE status = 'parsed' AND pdf_hash IS NOT NULL AND parsed_path IS NOT NULL "
            "ORDER BY citekey"
        ).fetchall()
    finally:
        con.close()
    return len(rows), [ck for ck, p in rows if _present_path(p) is None]
