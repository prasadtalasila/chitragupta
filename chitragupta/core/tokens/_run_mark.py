"""Log lines for a run: a start and a mark for a session named from outside it (the webapp's own
agent turns), and the start line a skill's first command writes.
"""

import sqlite3
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft.dossier_files import draft_relpath
from chitragupta.core.policy.terminal import in_webapp
from chitragupta.core.tokens import _log, _session
from chitragupta.core.tokens._usage import Reading

NO_START = (
    "[warning] no token start line for {draft} ({reason}): its run is bounded by its mark only."
)


def under_drafts(path: Path) -> str:
    try:
        return path.resolve().relative_to(config.DRAFTS_DIR.resolve()).as_posix()
    except ValueError:
        return draft_relpath(path)


def line(
    kind: str, found: _session.Session, got: Reading, draft: str | None, skill: str | None
) -> dict:
    """`agent` null means the line is the whole session's: no single subagent ran the command."""
    return {
        "kind": kind,
        "harness": found.harness,
        "session": found.id,
        "model": got.model,
        "effort": got.effort,
        "draft": draft,
        "skill": skill,
        "usage": got.usage,
        "agent": got.agent,
        "own": got.own,
        "subagents": got.subagents,
    }


def mark_run(
    harness: str,
    session_id: str,
    draft: str,
    environ: Mapping[str, str],
    root: Path,
    after: int,
) -> int | None:
    """Marks `draft` unless this session was marked at or after byte `after` of the log."""
    if _log.marked_since(harness, session_id, after):
        return None
    found = _session.named(harness, session_id, None, root, environ)
    if found is None:
        return None
    _log.append(line("mark", found, _session.read(found), under_drafts(root / draft), None))
    return _log.size()


def start_run(
    harness: str, session_id: str, draft: str | None, environ: Mapping[str, str], root: Path
) -> None:
    """Never skipped as a repeat: with no draft, what the session spent so far is no draft's."""
    found = _session.named(harness, session_id, None, root, environ)
    if found is None:
        return
    name = None if draft is None else under_drafts(root / draft)
    _log.append(line("start", found, _session.read(found), name, None))


def start_line(
    draft: Path, environ: Mapping[str, str], root: Path, needle: str | None = None
) -> None:
    """Never in a webapp agent's shell, never outside a session; a failure is only a note. A start
    that repeats the open one is skipped: it would leave the spend since then to no draft.
    `needle` is what the calling command holds instead of the draft's file name.
    """
    found = None if in_webapp(environ) else _session.current(environ, root)
    if not isinstance(found, _session.Session):
        return
    name = under_drafts(draft)
    try:
        got = _session.read(found, needle or draft.name)
        if _log.open_start(found.harness, found.id, got.agent) != name:
            _log.append(line("start", found, got, name, None))
    except (OSError, ValueError, sqlite3.Error) as exc:
        events.note(NO_START.format(draft=name, reason=type(exc).__name__))
