"""A mark for a session named from outside it: the webapp's own agent runs."""

from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.tokens import _log, _session


def under_drafts(path: Path) -> str:
    try:
        return path.resolve().relative_to(config.DRAFTS_DIR.resolve()).as_posix()
    except ValueError:
        return draft_relpath(path)


def mark_run(
    harness: str,
    session_id: str,
    draft: str,
    environ: Mapping[str, str],
    root: Path,
    after: int,
) -> int | None:
    """Marks `draft` unless this session was marked at or after byte `after` of the log;
    returns the log's size once written."""
    if _log.marked_since(harness, session_id, after):
        return None
    found = _session.named(harness, session_id, None, root, environ)
    if found is None:
        return None
    got = _session.read(found)
    _log.append(
        {
            "kind": "mark",
            "harness": found.harness,
            "session": found.id,
            "model": got.model,
            "effort": got.effort,
            "draft": under_drafts(root / draft),
            "skill": None,
            "usage": got.usage,
        }
    )
    return _log.size()
