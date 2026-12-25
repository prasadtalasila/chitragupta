"""One writer at a time across content/: overlapping `sync` and enrichment runs would hand each
other two versions of a re-parsed document.

The mutex is a dedicated sqlite file held under `BEGIN IMMEDIATE`: readers keep working, and `kill
-9` releases it at once, so no stale-lock check is needed. Not the ledger itself: that forces one
transaction, so a crash would lose every recorded parse. Sqlite's locking is unreliable on network
filesystems, so `content/` must be local.
"""

import json
import os
import socket
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from chitragupta.core._file_lock import RETRY_AFTER
from chitragupta.core.refusals import EnvironmentRefused, WriterBusy


# Changes only the wording: past this a run is probably wedged.
_STUCK_AFTER_SECONDS = 6 * 60 * 60


class AlreadyRunning(WriterBusy, RuntimeError):
    pass


# Distinct from 1, so an unattended caller can tell a skipped cycle from a failure.
EXIT_ALREADY_RUNNING = 2


def _describe_holder(path) -> "tuple[int, str, str, float] | None":
    """None if it can't be read, never raises. The details may be stale, so they are advisory
    only.
    """
    try:
        data = json.loads(Path(str(path) + ".holder").read_text(encoding="utf-8"))
        started = datetime.fromisoformat(data["started_at"])
        return (
            data["pid"],
            data["host"],
            data["started_at"],
            (datetime.now(timezone.utc) - started).total_seconds(),
        )
    except Exception:  # noqa: BLE001 -- see docstring
        return None


def _refusal_message(path) -> str:
    base = (
        f"another sync or pipeline run is already running (it holds {path}), so "
        "this run was skipped. Nothing is lost -- the pipeline is incremental, "
        "and the next run continues from where this one would have started."
    )
    holder = _describe_holder(path)
    if holder is None:
        return base
    pid, host, started_at, age = holder
    base += f" That run: pid {pid} on {host}, started {started_at} ({age / 60:.0f} min ago)."
    if age >= _STUCK_AFTER_SECONDS:
        base += (
            " POSSIBLY STUCK: it has held the lock far longer than a run should "
            "take, and every run since has been skipped. Check that process is "
            "alive and making progress; the lock frees itself once it exits."
        )
    else:
        base += (
            " The lock frees itself when that run exits, including on a crash, so "
            "if you believe none is active then one really is still alive."
        )
    return base


def _begin(con: sqlite3.Connection) -> sqlite3.Connection | None:
    """None, with `con` closed, when another holds it."""
    try:
        con.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError as exc:
        con.close()
        # By error code: OperationalError also covers a full disk or corrupt file, which is not
        # "another run".
        if getattr(exc, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY:
            raise
        return None
    except Exception:
        con.close()
        raise
    return con


def _pause() -> None:
    time.sleep(RETRY_AFTER)


# A probe takes the lock for an instant, so a taker that may meet one tries once more after a pause.
def _begin_or_retry(connect) -> sqlite3.Connection | None:
    found = _begin(connect())
    if found is None:
        _pause()
        found = _begin(connect())
    return found


def _probe_connection(path) -> sqlite3.Connection:
    con = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=rw", uri=True, timeout=0)
    con.isolation_level = None
    return con


def held(path) -> bool:
    """Takes it for an instant when free, never creates the file, never touches its holder file, and
    reads a lock it cannot open as free.
    """
    try:
        found = _begin_or_retry(lambda: _probe_connection(path))
    except sqlite3.OperationalError:
        return False
    if found is None:
        return True
    found.execute("ROLLBACK")
    found.close()
    return False


class pipeline_lock:
    """The connection is kept on the instance: a local that fell out of scope would be closed and
    silently release the lock.
    """

    def __init__(self, path=None, *, retry: bool = False) -> None:
        """`retry` only for a lock that `held` probes: a skipped `sync` or `enrich` cycle must stay
        immediate.
        """
        self._retry = retry
        if path is None:
            from chitragupta.core import config

            path = config.PIPELINE_LOCK_PATH
        self._path = Path(path)
        self._con = None

    def _record_holder(self) -> None:
        """Not a row in the lock database: a COMMIT releases BEGIN IMMEDIATE. Best-effort: advisory
        details must never cost the lock.
        """
        try:
            self._holder_path().write_text(
                json.dumps(
                    {
                        "pid": os.getpid(),
                        "host": socket.gethostname(),
                        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    }
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _holder_path(self) -> Path:
        return self._path.with_name(self._path.name + ".holder")

    def __enter__(self) -> "pipeline_lock":
        self._path.parent.mkdir(parents=True, exist_ok=True)

        # timeout=0: a skipped cycle costs nothing. isolation_level=None so sqlite3's implicit
        # transactions cannot make BEGIN IMMEDIATE fail as nested.
        def connect() -> sqlite3.Connection:
            return sqlite3.connect(self._path, timeout=0, isolation_level=None)

        try:
            self._con = _begin_or_retry(connect) if self._retry else _begin(connect())
        except sqlite3.DatabaseError as exc:
            raise EnvironmentRefused(
                f"The lock file {self._path} cannot be used: {exc}.\n"
                "Check that it and the folder it is in are writable. If the file is damaged and "
                "no other run is active, delete it. Then run this again."
            ) from exc
        if self._con is None:
            raise AlreadyRunning(_refusal_message(self._path))
        # Only once the lock is held, so the details describe the winner.
        self._record_holder()
        return self

    def __exit__(self, *exc_info) -> bool:
        if self._con is not None:
            # The file is never deleted: Windows cannot unlink an open file, and on POSIX a
            # recreate race would give two processes locks on different inodes.
            try:
                self._con.execute("ROLLBACK")
            finally:
                self._con.close()
                self._con = None
        return False
