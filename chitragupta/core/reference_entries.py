"""citekey -> formatted IEEE entry, straight from the ledger, never `bibliography.bib`.

Below `references`, `evidence_appendix` and the corpus-layer `discover` so none imports another.
"""

import json
from collections.abc import Iterable

from chitragupta.core.progname import prog_for
from chitragupta.core.corpus import ledger
from chitragupta.core.references_ieee import format_entry


class MissingCitekey(KeyError):
    """A `KeyError` subclass, so existing handlers still catch it. `citekeys` lets a caller word its
    own refusal.
    """

    def __init__(self, *args, citekeys: Iterable[str] = ()) -> None:
        super().__init__(*args)
        self.citekeys = list(citekeys)


def entries(citekeys: list[str], con) -> dict[str, str]:
    """A key with no ledger row is a hard error (the citekey invariant), never a silently dropped
    entry.
    """
    rows = {
        citekey: (title, year, bib_fields)
        for citekey, title, year, bib_fields in ledger.rows_for_citekeys(
            con, "citekey, title, year, bib_fields", citekeys
        )
    }
    missing = [k for k in citekeys if k not in rows]
    if missing:
        raise MissingCitekey(
            "citekey(s) cited in the draft but missing from the ledger -- "
            f"run `{prog_for('corpus')} sync`, or re-check "
            f"`{prog_for('draft')} gate` "
            f"was run and passed first: {', '.join(missing)}",
            citekeys=missing,
        )

    built = {}
    for key in citekeys:
        title, year, bib_fields = rows[key]
        # NULL or bad JSON falls back to title and year; the next sync repopulates it.
        try:
            fields = json.loads(bib_fields) if bib_fields else {}
        except (TypeError, ValueError):
            fields = {}
        built[key] = format_entry(key, title, year, fields)
    return built
