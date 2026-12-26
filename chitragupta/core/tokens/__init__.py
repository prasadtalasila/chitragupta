"""Per-session token totals read from each harness's own session log."""

import os
from pathlib import Path

from chitragupta.core.tokens import _log, _session
from chitragupta.core.tokens._run_mark import mark_run, start_run
from chitragupta.core.tokens._usage import Reading, Usage

__all__ = ["Reading", "Usage", "checkpoint", "log_size", "mark_run", "start_run"]


def checkpoint(harness: str, session_id: str, transcript: str | None, root: Path) -> None:
    """Swallows every failure, since a hook must never block."""
    try:
        found = _session.named(harness, session_id, transcript, root, os.environ)
        if found is None:
            return
        got = _session.read(found)
        _log.append(
            {
                "kind": "checkpoint",
                "harness": found.harness,
                "session": found.id,
                "model": got.model,
                "effort": got.effort,
                "draft": None,
                "skill": None,
                "usage": got.usage,
                "subagents": got.subagents,
            }
        )
    except Exception:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        return


def log_size() -> int:
    return _log.size()
