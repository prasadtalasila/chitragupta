"""The webapp's bind snapshot, and the rollback to it.

Run only on a person's click, never by a CLI verb. A rollback first
snapshots what it is about to overwrite, so it can itself be undone, and
deletes nothing: a file created since the bind is listed and left.
"""

import secrets
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import (
    DOSSIER_COPY,
    MANUAL,
    SNAPSHOT_JSON,
    Snapshot,
    VersionError,
    resolve,
    take,
)
from chitragupta.core.refusals import NotFound, OutsideProject


class RolledBack(TypedDict):
    restored: list[str]
    snapshot: str
    left: list[str]


def _label(kind: str, moment: datetime | None) -> str:
    # `_checked_slug` refuses a repeated label, so two in one second differ.
    stamp = (moment or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return f"webapp-{kind}-{stamp}-{secrets.token_hex(2)}"


def bind_label(moment: datetime | None = None) -> str:
    return _label("bind", moment)


def take_bind_snapshot(draft: Path) -> Snapshot:
    return take(draft, trigger=MANUAL, label=bind_label(), with_dossier=True)


def take_webapp_snapshot(draft: Path, kind: str) -> Snapshot:
    """Before a person's write from the webapp: the draft and its dossier."""
    return take(draft, trigger=MANUAL, label=_label(kind, None), with_dossier=True)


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
        if not source.is_file() or source == snap.path / SNAPSHOT_JSON:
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


def _restore(held: dict[Path, Path]) -> None:
    for target, source in held.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(target, source.read_bytes())


def rollback(draft: Path, bind: str) -> RolledBack:
    """Write back the draft, its figures and its dossier as the snapshot
    labelled `bind` holds them, after snapshotting the present state."""
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft}")
    held = _held(resolve(draft, bind), draft)
    before = take(draft, trigger=MANUAL, label=_label("before-rollback", None), with_dossier=True)
    present = _held(before, draft)
    _restore(held)
    return RolledBack(
        restored=sorted(draft_relpath(path) for path in held),
        snapshot=before.path.name,
        left=sorted(draft_relpath(path) for path in present if path not in held),
    )
