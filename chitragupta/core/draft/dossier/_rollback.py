"""Rolling a draft back to a version that holds its dossier.

Only a person runs it: `--force` asks every time in the terminal, and the webapp runs it on a
confirmed click. A rollback first finishes any abandoned journal on its files, then snapshots what
it is about to overwrite, so it can itself be undone, and deletes nothing: a file created since the
version is listed and left. Its writes are one redo-journal transaction.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, events, results
from chitragupta.core.journal import (
    Outcome,
    Write,
    journal_debris,
    recover,
    refuse_in_flight,
    run,
    told,
)
from chitragupta.core.journal._steps import _not_written
from chitragupta.core.draft.dossier_files import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import (
    DOSSIER_COPY,
    MANUAL,
    SNAPSHOT_JSON,
    Snapshot,
    VersionError,
    dossier_files,
    label_slug,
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


def take_webapp_snapshot(draft: Path, kind: str, *, records: bool = True) -> Snapshot:
    return take(
        draft,
        trigger=MANUAL,
        label=_label(kind, None),
        with_dossier=True,
        in_session=False,
        records=records,
    )


def take_cli_snapshot(draft: Path, kind: str) -> Snapshot:
    return take(draft, trigger=MANUAL, label=_label(kind, None, prefix="cli-"), with_dossier=True)


def take_skill_snapshot(draft: Path, skill: str | None) -> Snapshot | None:
    """After the run's end is recorded. None when nothing changed since the latest."""
    kind = f"skill-{label_slug(skill or '')}".rstrip("-")
    return take(
        draft,
        trigger=MANUAL,
        label=_label(kind, None, prefix=""),
        with_dossier=True,
        records=False,
        skips_after=lambda _: True,
    )


def held_files(snap: Snapshot, draft: Path, *, cannot: str = "rolled back to") -> dict[Path, Path]:
    """Keyed by the live path it was copied from, each checked to land inside the draft's directory
    or its dossier.
    """
    copied = snap.path / DOSSIER_COPY
    if not copied.is_dir():
        raise VersionError(f"{snap.path.name} holds no dossier, so it cannot be {cannot}.")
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
                f"{root / relative} resolves outside {root}, so {snap.path.name} cannot be "
                f"{cannot}. Remove the symlink, then try again."
            )
        held[root / relative] = source
    return held


def snapshot_files(draft: Path, ref: str) -> dict[Path, Path]:
    return held_files(resolve(draft, ref), draft)


def _inside(draft: Path, path: Path) -> None:
    roots = (draft.parent, dossier_dir(draft))
    if not any(config.resolves_inside(path, root) for root in roots):
        raise OutsideProject(f"{path} resolves outside {draft.parent}; nothing was rolled back.")


def _restore(draft: Path, held: dict[Path, Path]) -> Outcome:
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft import authorship

    steps = [Write(target.absolute(), source.read_bytes()) for target, source in held.items()]
    text = _as_read_text(held[draft].read_bytes(), held[draft])
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with authorship.undoing({draft: text}) as labels:
        return run(
            f"rollback-{stamp}-{secrets.token_hex(2)}",
            "The rollback",
            [*steps, *(Write(path.absolute(), raw) for path, raw in labels.items())],
            guard=lambda path: _inside(draft, path),
            before_commit=lambda: None,
        )


def _warn_unplaced(outcome: Outcome) -> None:
    unplaced = [left["path"] for left in outcome.unplaced]
    if unplaced:
        count = "1 file is" if len(unplaced) == 1 else f"{len(unplaced)} files are"
        them = "it" if len(unplaced) == 1 else "them"
        events.note(
            f"[warning] Rolled back, but {count} still to be placed: {', '.join(unplaced)}. "
            f"The next carry, Undo or rollback on the draft, or the next webapp start, places "
            f"{them}."
        )


def live_files(draft: Path) -> set[Path]:
    """The dossier folder exists: it holds `versions/`, where the rolled-back-to version is."""
    text = _as_read_text(draft.read_bytes(), draft)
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
    """Writes nothing."""
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft}")
    snap = resolve(draft, ref)
    if snap.draft_name != draft.name:
        # It would write the snapshot's file beside this one and leave this one as it is.
        raise VersionError(
            f"{snap.path.name} is a snapshot of {snap.draft_name}, not of {draft.name}; nothing "
            f"was rolled back. Roll back {snap.draft_name} instead, or "
            f"carry the text you want from it into {draft.name}."
        )
    held = held_files(snap, draft)
    return RollbackPlan(snap.path.name, held, sorted(live_files(draft) - set(held)))


def _names(paths: list[Path]) -> list[str]:
    # Sorted as text: a Windows path sorts without regard to case.
    return sorted(draft_relpath(path) for path in paths)


def _apply(draft: Path, ref: str) -> tuple[RollbackPlan, str]:
    """Planned again once recovery has finished a journal, which may have written the files."""
    from chitragupta.core.draft.authorship._files import journal_path

    plan = plan_rollback(draft, ref)
    try:
        found = recover([*plan.held, journal_path(draft)])
    except OSError as exc:
        raise _not_written("The rollback", exc) from exc
    with told(found):
        plan = plan_rollback(draft, ref) if found else plan
        refuse_in_flight("The rollback", plan.held)
        label = _label("before-rollback", None, prefix="")
        before = take(draft, trigger=MANUAL, label=label, with_dossier=True, ends_run=False)
        _warn_unplaced(_restore(draft, plan.held))
    return plan, before.path.name


def rollback(draft: Path, ref: str) -> RolledBack:
    """After snapshotting the present state."""
    plan, saved = _apply(draft, ref)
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
    plan, saved = _apply(path, version) if force else (plan_rollback(path, version), "")
    return DossierRollbackPayload(
        draft=draft_relpath(path),
        snapshot=plan.version,
        performed=force,
        restore=_names(plan.restore),
        left=_names(plan.left),
        saved_as=saved,
    )
