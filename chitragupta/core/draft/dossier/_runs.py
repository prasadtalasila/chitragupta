"""An agent run's start and end: an authorship entry, and a snapshot when a skill finishes.

Marked only inside a harness session, so a person running the same command by hand starts no run. A
failure is a note, never a refusal: the command that marks one has its own work to finish.
"""

import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.draft.dossier._rollback import take_skill_snapshot
from chitragupta.core.draft.dossier._versions import AGENT_RUN, list_versions

Where = tuple[str, str]


def run_session(environ: Mapping[str, str] | None = None) -> Where | None:
    # Deferred: `core.tokens` imports this package.
    from chitragupta.core.tokens import _session

    found = _session.current(os.environ if environ is None else environ, config.PROJECT_ROOT)
    return None if found is None else (found.harness, found.id)


def _has_dossier(draft: Path) -> bool:
    try:
        return dossier_dir(draft).is_dir()
    except DossierError:
        return False


def _delete_old(draft: Path) -> None:
    """The `agent-run` snapshots an older release took, once the journal holds what they show.
    Never called when a snapshot is taken: a rollback takes one before it reads its version.
    """
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft import authorship

    try:
        old = [snap for snap in list_versions(draft) if snap.trigger == AGENT_RUN]
        if not old or not authorship.recorded(draft):
            return
        for snap in old:
            # Renamed first, so a crash never leaves half a version in the list.
            gone = snap.path.with_name(f".tmp-gone-{snap.path.name}")
            snap.path.rename(gone)
            shutil.rmtree(gone)
    # A damaged journal raises whatever its first bad entry does.
    except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        events.note(f"[warning] old agent-run snapshots of {draft.name} were not deleted: {error}")
        return
    events.note(
        f"Deleted the old agent-run snapshots of {draft.name} ({len(old)}): "
        "its authorship record holds what they showed."
    )


def mark_run(
    draft: Path, phase: str, skill: str | None, where: Where | None, turn: str | None = None
) -> None:
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft import authorship

    if where is None:
        return
    if phase == "start" and turn is None:
        # Deferred: `core.tokens` imports this package. A webapp turn passes `turn`.
        from chitragupta.core.tokens._run_mark import start_line

        start_line(draft, os.environ, config.PROJECT_ROOT)
    if not _has_dossier(draft):
        return
    mark = authorship.start if phase == "start" else authorship.finish
    mark(draft, authorship.Run(where[0], where[1] or None, skill, turn))
    _delete_old(draft)


def finish_skill(draft: Path, skill: str | None, where: Where | None) -> None:
    mark_run(draft, "end", skill, where)
    if where is None or not _has_dossier(draft):
        return
    try:
        take_skill_snapshot(draft, skill)
    except (OSError, ValueError) as error:
        events.note(f"[warning] no snapshot of {draft.name} was taken: {error}")
