"""Why a reader could not read the ledger: `ledger.read_connection`'s refusals."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import config
from chitragupta.core.refusals import EnvironmentRefused, Refusal

# Not 1 (an unresolved citekey) or 2 (bad usage): "could not check" must never read as a verdict
# (#1066). The bare-python hooks restate it; tests pin both.
EXIT_UNREADABLE = 3


def _sync() -> str:
    return f"{prog_for('corpus')} sync"


class NoLedger(Refusal, RuntimeError):
    REASON = "no_ledger"
    http_status = 409

    # Skills and the session-start hook tell the default message apart from "the ledger is empty".

    def __init__(self, detail: str | None = None, *, exit_code: int | None = None) -> None:
        super().__init__(
            detail
            or f"No ledger at {config.LEDGER_PATH}.\n"
            f"Run `{_sync()}` to build it from your bib file.",
            exit_code=exit_code,
        )


class StaleLedger(NoLedger):
    """The ledger predates this version's schema; refused wherever `NoLedger` is."""

    REASON = "stale_ledger"


# Keyed by `sqlite_errorname` prefix, never the message, whose wording SQLite does not promise. A
# hot journal needs a rollback a `mode=ro` handle cannot do; it is reported, not healed, since
# rolling back writes the user's data. A damaged file is moved aside, never deleted.
_CAUSES = (
    (
        ("SQLITE_READONLY_ROLLBACK",),
        "{journal} beside it is left over from a write that was interrupted "
        "(a killed `corpus sync`, for example), and a read-only reader cannot "
        "roll that write back.",
        "Make sure no sync is running, then run `{sync}`: it opens the ledger "
        "for writing, which rolls the interrupted write back.",
    ),
    (
        ("SQLITE_BUSY", "SQLITE_LOCKED"),
        "another process is writing to it (a running `corpus sync`, for example).",
        "Wait for that to finish, then run this again.",
    ),
    (
        ("SQLITE_NOTADB", "SQLITE_CORRUPT"),
        "it is not a SQLite database, or it is damaged.",
        "Move it aside (keep it), then run `{sync}` to rebuild it from your bib file.",
    ),
    (
        ("SQLITE_CANTOPEN", "SQLITE_PERM", "SQLITE_AUTH"),
        "SQLite could not open the file.",
        "Check that you can read it and the directory it is in, then run this again.",
    ),
)


class UnreadableLedger(NoLedger):
    """The ledger exists but SQLite will not read it; refused wherever `NoLedger` is."""

    REASON = "unreadable_ledger"
    http_status = 503

    def __init__(self, path: Path, error: sqlite3.Error, *, exit_code: int | None = None) -> None:
        name = getattr(error, "sqlite_errorname", None) or ""
        journal = path.name + "-journal"
        # The fallback is SQLite's own words, kept out of `format`: a brace in its message would be
        # read as a placeholder.
        cause, fix = next(
            (
                (cause.format(journal=journal), fix)
                for prefixes, cause, fix in _CAUSES
                if name.startswith(prefixes)
            ),
            (
                f"SQLite says: {error}.",
                "Run this again; if it persists, move the ledger aside (keep it) "
                "and run `{sync}` to rebuild it from your bib file.",
            ),
        )
        super().__init__(
            f"The ledger at {path} exists but could not be read: {cause}\n"
            f"{fix.format(sync=_sync())}",
            exit_code=exit_code,
        )


_WRITER_CAUSES = (
    *_CAUSES,
    (
        ("SQLITE_READONLY",),
        "the file, or the folder it is in, is read-only.",
        "Make both writable, then run this again.",
    ),
    (
        ("SQLITE_FULL",),
        "the disk is full.",
        "Free some space, then run this again.",
    ),
)


class LedgerUnusable(EnvironmentRefused):
    """The writer could not open or write the ledger."""


def unusable(path: Path, error: sqlite3.Error) -> LedgerUnusable | None:
    """None for an error no cause above covers, which is a bug and not the user's to fix."""
    name = getattr(error, "sqlite_errorname", None) or ""
    for prefixes, cause, fix in _WRITER_CAUSES:
        if name.startswith(prefixes):
            told = cause.format(journal=path.name + "-journal")
            return LedgerUnusable(
                f"The ledger at {path} could not be written: {told}\n{fix.format(sync=_sync())}"
            )
    return None
