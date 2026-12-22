"""Rolling a draft back to a version that holds its dossier, and the
webapp's own snapshots that hold one.

Written only by a person: `draft dossier rollback --force` asks every time
in the terminal, and the webapp runs it on a confirmed click. A rollback
first snapshots what it is about to overwrite, so it can itself be undone,
and deletes nothing: a file created since the version is listed and left.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core._journal_steps import journal_debris, refuse_in_flight
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import (
    DOSSIER_COPY,
    MANUAL,
    SNAPSHOT_JSON,
    Snapshot,
    VersionError,
    dossier_files,
    resolve,
    take,
)
from chitragupta.core.draft.dossier._versions_figures import _as_read_text, figure_files
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import NotFound, OutsideProject


class RolledBack(TypedDict):
    restored: list[str]
    snapshot: str
    left: list[str]


def _label(kind: str, moment: datetime | None, prefix: str = "webapp-") -> str:
    # `_checked_slug` refuses a repeated label, so two in one second differ.
    stamp = (moment or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return f"{prefix}{kind}-{stamp}-{secrets.token_hex(2)}"


def bind_label(moment: datetime | None = None) -> str:
    return _label("bind", moment)


def take_bind_snapshot(draft: Path) -> Snapshot:
    return take(draft, trigger=MANUAL, label=bind_label(), with_dossier=True, in_session=False)


def take_webapp_snapshot(draft: Path, kind: str, *, ends_run: bool = True) -> Snapshot:
    """Before a person's write from the webapp: the draft and its dossier."""
    return take(
        draft,
        trigger=MANUAL,
        label=_label(kind, None),
        with_dossier=True,
        ends_run=ends_run,
        in_session=False,
    )


def take_cli_snapshot(draft: Path, kind: str) -> Snapshot:
    """Before a person's write from a CLI verb: the draft and its dossier."""
    return take(draft, trigger=MANUAL, label=_label(kind, None, prefix="cli-"), with_dossier=True)


def _held(snap: Snapshot, draft: Path) -> dict[Path, Path]:
    """Each file `snap` holds, keyed by the live path it was copied from,
    each checked to land inside the draft's directory or its dossier."""
    copied = snap.path / DOSSIER_COPY
    if not copied.is_dir():
        raise VersionError(f"{snap.path.name} holds no dossier, so it cannot be rolled back to.")
    held = {}
    for source in sorted(snap.path.rglob("*")):
        if source.is_symlink():
            raise VersionError(f"{source} is a symlink; a snapshot holds only files.")
        if not source.is_file() or source == snap.path / SNAPSHOT_JSON or journal_debris(source):
            continue
        relative = source.relative_to(snap.path)
        root = draft.parent
        if relative.parts[0] == DOSSIER_COPY:
            root, relative = dossier_dir(draft), relative.relative_to(DOSSIER_COPY)
        if not config.resolves_inside(root / relative, root):
            raise OutsideProject(
                f"{root / relative} resolves outside {root}; nothing was rolled back. "
                "Remove the symlink, then roll back again."
            )
        held[root / relative] = source
    return held


def snapshot_files(draft: Path, ref: str) -> dict[Path, Path]:
    """Each file the snapshot `ref` of `draft` holds, by its live path."""
    return _held(resolve(draft, ref), draft)


def _restore(held: dict[Path, Path]) -> None:
    for target, source in held.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(target, source.read_bytes())


def _live(draft: Path) -> set[Path]:
    """What a snapshot taken now would hold, by live path. The dossier
    folder exists: it holds `versions/`, where the rolled-back-to version is."""
    text = _as_read_text(draft.read_bytes())
    files = {draft, *(figure for _, figure in figure_files(draft, text))}
    files.update(dossier_files(dossier_dir(draft)))
    return files


@dataclass(frozen=True)
class RollbackPlan:
    version: str
    held: dict[Path, Path]
    left: list[Path]

    @property
    def restore(self) -> list[Path]:
        return sorted(self.held)


def plan_rollback(draft: Path, ref: str) -> RollbackPlan:
    """What rolling `draft` back to `ref` would write and leave; writes nothing."""
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft}")
    snap = resolve(draft, ref)
    held = _held(snap, draft)
    return RollbackPlan(snap.path.name, held, sorted(_live(draft) - set(held)))


def _names(paths: list[Path]) -> list[str]:
    # Sorted as text: a Windows path sorts without regard to case.
    return sorted(draft_relpath(path) for path in paths)


def _apply(draft: Path, plan: RollbackPlan) -> str:
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft import authorship

    refuse_in_flight("The rollback", plan.held)
    label = _label("before-rollback", None, prefix="")
    before = take(draft, trigger=MANUAL, label=label, with_dossier=True, ends_run=False)
    _restore(plan.held)
    authorship.person_step(draft)
    return before.path.name


def rollback(draft: Path, ref: str) -> RolledBack:
    """Write back the draft, its figures and its dossier as the version
    `ref` holds them, after snapshotting the present state."""
    plan = plan_rollback(draft, ref)
    saved = _apply(draft, plan)
    return RolledBack(
        restored=_names(plan.restore),
        snapshot=saved,
        left=_names(plan.left),
    )


class DossierRollbackPayload(Envelope, results.Noted):
    draft: str
    snapshot: str
    performed: bool
    restore: list[str]
    left: list[str]
    saved_as: str


ROLLBACK = Invocation(
    "draft dossier rollback",
    Positional("draft", kind="path"),
    Positional("version"),
    Flag("force", "--force"),
)


@results.command(ROLLBACK)
def build_dossier_rollback(
    draft: str, version: str, *, force: bool = False
) -> DossierRollbackPayload:
    path = Path(draft)
    plan = plan_rollback(path, version)
    return DossierRollbackPayload(
        draft=draft_relpath(path),
        snapshot=plan.version,
        performed=force,
        restore=_names(plan.restore),
        left=_names(plan.left),
        saved_as=_apply(path, plan) if force else "",
    )
