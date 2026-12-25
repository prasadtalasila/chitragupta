"""How a path goes into the ledger and comes back out.

A URI is built by `Path.as_uri()`, never by formatting: `?`, `#` and `%` are URI syntax and would
name a different file. A stored path is relative to the root its readers confine it to, never
host-absolute, so a moved project or a container reads the same file.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import config


def read_only_uri(path: Path) -> str:
    """Opens read-only and creates nothing. Absolute, not resolved: on Windows `resolve()` turns a
    mapped drive into a UNC URI that sqlite refuses.
    """
    return _sqlite_file_uri(path.absolute().as_uri()) + "?mode=ro"


def _sqlite_file_uri(uri: str) -> str:
    """sqlite takes only an empty or `localhost` authority, so a UNC path's server moves into the
    path.
    """
    if not uri.startswith("file:///"):
        return "file:////" + uri[len("file://") :]
    return uri


def stored(path: str | Path | None, root: Path) -> str | None:
    """Raises `ValueError` outside `root`: an unconfined path handed to a writer is a bug, not
    data.
    """
    if not path:
        return None
    return Path(path).resolve().relative_to(root.resolve()).as_posix()


def resolved(value: str | None, root: Path) -> Path | None:
    """`None` for a value outside `root`, which `confined_path` reports. A legacy absolute value
    collapses to itself.
    """
    if not value:
        return None
    return config.confined_path(root / value, root)


def pdf_root() -> Path:
    """The bib file's own directory, symlinks followed, where bib_reader confines attachments. A
    function, since config is patched at call time.
    """
    return config.BIB_FILE_PATH.resolve().parent


def stored_parsed(path: str | Path | None) -> str | None:
    return stored(path, config.PARSED_DIR)


def stored_pdf(path: str | Path | None) -> str | None:
    return stored(path, pdf_root())


def parsed_file(value: str | None) -> Path | None:
    return resolved(value, config.PARSED_DIR)


def parsed_fingerprint(
    con: sqlite3.Connection,
    citekey: str,
    error: type[Exception],
    keyed: str = "A TL;DR",
    then: str = "summarise it",
) -> str:
    """Raises `error` rather than returning None: a fingerprint of nothing could never be told stale
    from fresh. `keyed` and `then` word the refusals.
    """
    row = con.execute("SELECT parsed_path FROM items WHERE citekey = ?", (citekey,)).fetchone()
    if row is None:
        raise error(
            f"{citekey} is not in the ledger -- run `{prog_for('corpus')} sync`. "
            f"{keyed} is keyed to a citekey that already exists; it never mints one."
        )
    # A path outside `content/parsed/` counts as no parsed text.
    parsed = parsed_file(row[0])
    if parsed is None or not parsed.is_file():
        raise error(
            f"{citekey} has no parsed text yet -- run `{prog_for('corpus')} "
            f"sync` first, then {then}."
        )
    text = parsed.read_text(encoding="utf-8", errors="replace")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pdf_file(value: str | None) -> Path | None:
    return resolved(value, pdf_root())


def mark_parsed(con: sqlite3.Connection, citekey: str, parsed_path: Path) -> None:
    """Commits, which `sync._commit_result` relies on."""
    con.execute(
        "UPDATE items SET status = 'parsed', parsed_path = ?, parse_error = NULL WHERE citekey = ?",
        (stored_parsed(parsed_path), citekey),
    )
    con.commit()


# A parse's file is fixed by its citekey, so a legacy absolute value is rewritten to that name.
# Idempotent. `pdf_path`s are rewritten by upsert_reference on the next sync.
_NORMALISE_PARSED = (
    "UPDATE items SET parsed_path = citekey || '.txt' "
    "WHERE parsed_path IS NOT NULL AND parsed_path <> citekey || '.txt'"
)


def normalise_legacy(con: sqlite3.Connection) -> None:
    con.execute(_NORMALISE_PARSED)
