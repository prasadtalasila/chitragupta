"""Where one synced paper's PDF is, and whether it is still the file last synced. Read-only."""

import sqlite3
from pathlib import Path

from chitragupta.core import ledger_paths, results
from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.ledger_upsert import hash_pdf
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound, UsageRefused

NO_PDF = "This paper has no PDF in your bibliography."
OUTSIDE = "The PDF is outside the bibliography's own folder."
GONE = "The PDF is no longer where it was at the last sync."
UNREADABLE = "The PDF cannot be read."


class PdfPayload(Envelope, results.Noted):
    # `path` is absolute. Exactly one of `path` and `reason` is None.
    citekey: str
    path: str | None
    reason: str | None
    # Its bytes are not the ones last synced, so a page may not match the parsed text.
    changed: bool
    # Equal while the file is untouched, so an open viewer can keep the bytes it has.
    stamp: str | None


def _row(citekey: str) -> sqlite3.Row | tuple:
    con = ledger.read_connection()
    try:
        row = con.execute(
            "SELECT pdf_path, pdf_hash, pdf_size, pdf_mtime_ns FROM items WHERE citekey = ?",
            (citekey,),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        raise NotFound(f"{citekey} is not in the corpus")
    return row


def _located(stored: str | None) -> tuple[Path | None, str | None]:
    """(path, reason)."""
    if not stored:
        return None, NO_PDF
    path = ledger_paths.pdf_file(stored)
    if path is None:
        return None, OUTSIDE
    return (path, None) if path.is_file() else (None, GONE)


def _state(path: Path, known: str | None, size: int | None, mtime: int | None) -> tuple[bool, str]:
    """(changed, stamp)."""
    with path.open("rb"):
        stat = path.stat()
    now = (stat.st_size, stat.st_mtime_ns)
    same = known is None or now == (size, mtime) or hash_pdf(str(path)) == known
    return not same, f"{now[0]}-{now[1]}"


@results.command(Invocation("corpus pdf", Positional("citekey")))
def build_pdf(citekey: str) -> PdfPayload:
    problem = citekey_problem(citekey)
    if problem:
        raise UsageRefused(f"{citekey!r} is not a usable citekey: {problem}")
    stored, *identity = _row(citekey)
    path, reason = _located(stored)
    changed, stamp = False, None
    if path is not None:
        try:
            changed, stamp = _state(path, *identity)
        except OSError:
            path, reason = None, UNREADABLE
    return PdfPayload(  # type: ignore[typeddict-item]
        citekey=citekey,
        path=None if path is None else str(path),
        reason=reason,
        changed=changed,
        stamp=stamp,
    )
