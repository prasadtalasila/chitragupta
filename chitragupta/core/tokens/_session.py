"""Which harness session this process belongs to, and where its log lives."""

import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Literal, NamedTuple

from chitragupta.core.agent_layout import WEBAPP_OPENCODE
from chitragupta.core.policy.terminal import in_webapp
from chitragupta.core.tokens import _claude, _codex, _opencode
from chitragupta.core.tokens._usage import Reading

Harness = Literal["claude-code", "codex", "opencode"]


class Session(NamedTuple):
    harness: Harness
    id: str
    log: Path
    # The Codex subagent thread this process runs in; None on the root thread.
    thread: str | None = None


class Lost(NamedTuple):
    harness: Harness
    id: str


def _home(environ: Mapping[str, str]) -> Path:
    return Path(environ["HOME"]) if environ.get("HOME") else Path.home()


def _claude_log(environ: Mapping[str, str], session_id: str) -> Path | None:
    base = Path(environ.get("CLAUDE_CONFIG_DIR") or _home(environ) / ".claude")
    return next(iter(sorted((base / "projects").glob(f"*/{session_id}.jsonl"))), None)


def _codex_rollout(folder: Path, thread: str) -> Path | None:
    return next(iter(sorted(folder.glob(f"**/rollout-*-{thread}.jsonl"))), None)


def _codex_log(environ: Mapping[str, str], thread: str) -> Path | None:
    base = Path(environ.get("CODEX_HOME") or _home(environ) / ".codex")
    return _codex_rollout(base / "sessions", thread)


def _codex_session(environ: Mapping[str, str], thread: str, rollout: Path) -> Session:
    """A subagent's rollout gives its root session, or its own while the root's is not found."""
    try:
        meta = _codex.meta(rollout)
    except OSError:
        meta = None
    if meta is None or meta.root in (None, meta.id):
        return Session("codex", thread, rollout)
    root = _codex_rollout(_codex.sessions(rollout), meta.root) or _codex_log(environ, meta.root)
    if root is None:
        return Session("codex", meta.id, rollout)
    return Session("codex", meta.root, root, meta.id)


# A webapp agent's shell gets the person's XDG directories back, but its session is in the
# webapp's own home; the webapp's OpenCode server already has that home as its XDG data.
def _opencode_db(environ: Mapping[str, str]) -> Path:
    data = Path(environ.get("XDG_DATA_HOME") or _home(environ) / ".local" / "share")
    if in_webapp(environ) and WEBAPP_OPENCODE not in data.parts:
        data = data / "opencode" / WEBAPP_OPENCODE / "data"
    return data / "opencode" / "opencode.db"


def _query(db: Path, sql: str, args: tuple) -> tuple | None:
    if not db.is_file():
        return None
    try:
        con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
        try:
            return con.execute(sql, args).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return None


def _opencode_current(environ: Mapping[str, str], root: Path) -> Session | None:
    db = _opencode_db(environ)
    row = _query(
        db,
        "SELECT id FROM session WHERE parent_id IS NULL AND directory = ? "
        "ORDER BY time_updated DESC LIMIT 1",
        (str(root),),
    )
    return Session("opencode", row[0], db) if row else None


def harness(environ: Mapping[str, str]) -> Harness | None:
    """The harness that started this process, whether or not `current` can find its session."""
    if environ.get("CODEX_THREAD_ID"):
        return "codex"
    if environ.get("OPENCODE") == "1":
        return "opencode"
    return "claude-code" if environ.get("CLAUDE_CODE_SESSION_ID") else None


def current(environ: Mapping[str, str], root: Path) -> Session | Lost | None:
    running = harness(environ)
    if running == "codex":
        thread = environ["CODEX_THREAD_ID"]
        found = _codex_log(environ, thread)
        return _codex_session(environ, thread, found) if found else Lost("codex", thread)
    if running == "opencode":
        return _opencode_current(environ, root)
    if running == "claude-code":
        claude = environ["CLAUDE_CODE_SESSION_ID"]
        found = _claude_log(environ, claude)
        return Session("claude-code", claude, found) if found else Lost("claude-code", claude)
    return None


def named(
    harness: str,
    session_id: str,
    transcript: str | None,
    root: Path,
    environ: Mapping[str, str],
) -> Session | None:
    if harness == "opencode":
        db = _opencode_db(environ)
        # A child's tokens are already in its root's total.
        known = _query(
            db, "SELECT id FROM session WHERE id = ? AND parent_id IS NULL", (session_id,)
        )
        return Session("opencode", session_id, db) if known else None
    if harness not in ("claude-code", "codex"):
        return None
    given = Path(transcript) if transcript else None
    if given is not None and given.is_file():
        found: Path | None = given
    elif harness == "codex":
        found = _codex_log(environ, session_id)
    else:
        found = _claude_log(environ, session_id)
    if found is None:
        return None
    if harness == "codex":
        return _codex_session(environ, session_id, found)
    return Session(harness, session_id, found)


def read(session: Session, needle: str | None = None) -> Reading:
    """`needle`, any text the running command holds, such as a draft's file name, finds the
    subagent running it; a Codex session names its own."""
    if session.harness == "claude-code":
        return _claude.reading(session.log, needle)
    if session.harness == "codex":
        return _codex.reading(session.log, session.thread)
    return _opencode.reading(session.log, session.id, needle)
