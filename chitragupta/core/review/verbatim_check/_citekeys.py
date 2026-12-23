"""The ledger's citekeys, for the verbatim scan to mask: a bare citekey in prose reads as a word run
no rewording removes (#1187). No usable ledger means no keys, not an error.
"""

import sqlite3

from chitragupta.core.corpus import ledger


def _known_citekeys() -> frozenset[str]:
    # Every ledger key, parsed or not, on purpose: any key string in a draft cannot be repaired by
    # rewording.
    try:
        with ledger.reading() as con:
            return frozenset(ledger.known_citekeys(con))
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger, sqlite3.Error):
        return frozenset()
