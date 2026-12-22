"""An agent run's start and end: an authorship entry and an `agent-run` snapshot.

Taken only inside a harness session, so a person running the same
command by hand starts no run. A failure is a note, never a refusal: the
command that takes one has its own work to finish.
"""

import os
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.draft.dossier._versions import (
    AGENT_RUN,
    RunMark,
    Snapshot,
    take,
)

Where = tuple[str, str]


def run_session(environ: Mapping[str, str] | None = None) -> Where | None:
    # Deferred: `core.tokens` imports this package, so a top-level import would be a cycle.
    from chitragupta.core.tokens import _session

    found = _session.current(os.environ if environ is None else environ, config.PROJECT_ROOT)
    return None if found is None else (found.harness, found.id)


def _has_dossier(draft: Path) -> bool:
    try:
        return dossier_dir(draft).is_dir()
    except DossierError:
        return False


def checkpoint(
    draft: Path, phase: str, skill: str | None, where: Where | None, turn: str | None = None
) -> Snapshot | None:
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft import authorship

    if where is None or not _has_dossier(draft):
        return None
    mark = authorship.start if phase == "start" else authorship.finish
    mark(draft, authorship.Run(where[0], where[1] or None, skill, turn))
    run = RunMark(phase=phase, skill=skill, harness=where[0], session=where[1])
    try:
        return take(draft, trigger=AGENT_RUN, with_dossier=True, run=run)
    except (OSError, ValueError) as error:
        events.note(f"[warning] no {phase} checkpoint for {draft.name}: {error}")
        return None
