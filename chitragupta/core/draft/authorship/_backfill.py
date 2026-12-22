"""What a draft's snapshots say about who wrote it, for a draft with no journal.

A step is an agent run's only when it ends at that run's end checkpoint and
the snapshot just before is a run's start. Everything else is the person's:
no agent is credited with words the snapshots cannot show it wrote.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from chitragupta.core.draft.authorship._files import PERSON, text_of
from chitragupta.core.draft.authorship._store import State, step
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier._versions import (
    AGENT_RUN,
    MARK_REVISION,
    Snapshot,
    list_versions,
)


RUN_PREFIX = "snapshot-"


def _is_start(before: Snapshot, end: Snapshot) -> bool:
    if before.trigger == AGENT_RUN and before.phase == "start":
        return True
    if before.trigger == AGENT_RUN:
        # Only a webapp turn's own end follows a skill's end with nothing between: each
        # turn opens with a start, while a later skill in a terminal session may follow
        # edits made in an editor, which no snapshot saw.
        return end.skill is None and bool(end.session) and before.session == end.session
    return before.trigger == MARK_REVISION and before.session is not None


def _author(versions: list[Snapshot], index: int) -> dict[str, Any]:
    snap = versions[index]
    ends = snap.trigger == AGENT_RUN and snap.phase == "end"
    if not ends or index == 0 or not _is_start(versions[index - 1], snap):
        return {"person": PERSON}
    return {
        "agent": f"{RUN_PREFIX}{snap.ref}",
        "skill": snap.skill,
        "harness": snap.harness,
        "session": snap.session,
        "for": PERSON,
    }


def copy_in(snap: Snapshot) -> str | None:
    """The draft text `snap` holds, or None when it has no readable copy."""
    try:
        return text_of(snap.source) if snap.source.is_file() else None
    except (OSError, UnicodeDecodeError):
        return None


def _steps(draft: Path, notes: list[str]) -> Iterator[tuple[str, dict[str, Any]]]:
    versions = list_versions(draft)
    for index, snap in enumerate(versions):
        text = copy_in(snap)
        if text is None:
            notes.append(f"Snapshot {snap.path.name} has no readable draft copy; it was skipped.")
        else:
            yield text, _author(versions, index)


def from_snapshots(draft: Path, state: State, notes: list[str]) -> State:
    for text, by in _steps(draft, notes):
        state, _ = step(state, text, is_latex(draft), by, {"inferred": True})
    return state
