"""Which ledger rows a draft may cite: the second half of the citekey invariant.

A row proves the key is in the human's `.bib`; only `status = 'parsed'` proves a real parse of a
real PDF. Every reader deciding citability reads it here, so the definition cannot drift.
"""

import sqlite3

from chitragupta.core.corpus import ledger

# Only `mark_parsed` writes it.
PARSED = "parsed"


def citable_citekeys(con: sqlite3.Connection) -> set[str]:
    return {row[0] for row in con.execute("SELECT citekey FROM items WHERE status = ?", (PARSED,))}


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
