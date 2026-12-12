"""Per-session token totals read from each harness's own session log."""

from pathlib import Path

from chitragupta.core.tokens import _log, _session
from chitragupta.core.tokens._usage import Reading, Usage

__all__ = ["Reading", "Usage", "checkpoint"]


def checkpoint(harness: str, session_id: str, transcript: str | None, root: Path) -> None:
    """Append a checkpoint line; swallows every failure, since a hook must never block."""
    try:
        found = _session.named(harness, session_id, transcript, root)
        if found is None:
            return
        got = _session.read(found)
        _log.append(
            {
                "kind": "checkpoint",
                "harness": found.harness,
                "session": found.id,
                "model": got.model,
                "draft": None,
                "skill": None,
                "usage": got.usage,
            }
        )
    except Exception:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        return
