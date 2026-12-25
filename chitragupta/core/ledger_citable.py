"""Which ledger rows a draft may cite: the second half of the citekey invariant.

A row proves the key was in the human's `.bib`, and a key the last sync found gone from it is no
longer citable though its row is kept; only `status = 'parsed'` proves a real parse of a real PDF.
Every reader deciding citability reads it here, so the definition cannot drift.
"""

import sqlite3

from chitragupta.core.corpus import ledger

# Only `mark_parsed` writes it.
PARSED = "parsed"
# What a refusal names in place of a row's status when the key has left the bib.
STALE = "stale"


# Stale keys are read in the same statement as the rows, through no helper that turns a failed read
# into "none": a stale read that failed must raise, never pass the key.
_NOT_STALE = "citekey NOT IN (SELECT citekey FROM stale_citekeys)"


# A row's citability as one SQL expression over `items`, for a reader that lists rows rather than
# keys; `citable_citekeys` is the same test.
CITABLE = f"(status = '{PARSED}' AND {_NOT_STALE})"


def citability(con: sqlite3.Connection) -> tuple[set[str], dict[str, str]]:
    """The citable keys, and why each other key with a row is not: its status, or `STALE`. One
    statement, so a sync committing in between can never mislabel a key.
    """
    rows = con.execute(f"SELECT citekey, status, {CITABLE}, NOT {_NOT_STALE} FROM items").fetchall()
    citable = {key for key, _, ok, _ in rows if ok}
    return citable, {key: STALE if stale else status for key, status, ok, stale in rows if not ok}


def citable_citekeys(con: sqlite3.Connection) -> set[str]:
    return {row[0] for row in con.execute(f"SELECT citekey FROM items WHERE {CITABLE}")}


def citable_items(con: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every citable row, as `ledger.all_items` gives rows: what search may offer."""
    cursor = con.cursor()
    cursor.row_factory = sqlite3.Row
    return cursor.execute(f"SELECT * FROM items WHERE {CITABLE} ORDER BY citekey").fetchall()


def stale_citekeys(con: sqlite3.Connection) -> set[str]:
    """Only keys that still have a row: a pruned one is simply absent."""
    return {row[0] for row in con.execute(f"SELECT citekey FROM items WHERE NOT {_NOT_STALE}")}


def unparsed_citekeys(con: sqlite3.Connection) -> dict[str, str]:
    """citekey -> status, so a refusal can say why a real `.bib` entry is not citable rather than
    calling it absent.
    """
    return dict(con.execute("SELECT citekey, status FROM items WHERE status <> ?", (PARSED,)))


def unparsed_on_this_host() -> dict[str, str]:
    """`{}` when there is no ledger to read; the gate still refuses the key."""
    try:
        with ledger.reading() as con:
            return unparsed_citekeys(con)
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger, sqlite3.Error):
        return {}
