"""Numbered snapshots of a draft, kept in its dossier."""

# `content/` is outside git on purpose, so nothing else holds a draft's earlier text. A snapshot
# mirrors the draft's directory so the render path reads it like the live draft. All-digit labels
# are refused so `--against 3` means the number. Each is written to a hidden `.tmp-<number>`
# sibling and renamed, so a crash never leaves a half version.

import json
import shutil
import time
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import Required, TypedDict, Unpack

from chitragupta.core.draft import authorship
from chitragupta.core.draft.dossier import session
from chitragupta.core.draft.dossier_files import dossier_dir
from chitragupta.core.draft.dossier._versions_figures import figure_files
from chitragupta.core.failures import as_read_text
from chitragupta.core.draft.dossier._versions_same import DOSSIER_COPY, dossier_files, holds
from chitragupta.core.draft.snapshots import (
    LABELLED,
    MARK_REVISION,
    SNAPSHOT_JSON,
    TRIGGERS,
    VERSIONS_DIR,
    Snapshot,
    VersionError,
    label_slug,
    latest_kept,
    list_versions,
    numbered_dirs,
)
from chitragupta.core.text_digest import digest

_RUN_FIELDS = ("phase", "skill", "harness", "session")

# A staging folder is named for the number it claims, so two snapshots at once never share one.
_STAGING = ".tmp-"
# Far beyond any snapshot's write, so only a killed one's folder is this old.
STALE_SECONDS = 3600
_TRIES = 20


def _checked_slug(label: str, versions: list[Snapshot]) -> str:
    slug = label_slug(label)
    if not slug:
        raise VersionError(
            f"A named snapshot needs a label with letters or digits in it; {label!r} has none."
        )
    if slug.isdigit():
        raise VersionError(
            f"The label {label!r} is all digits, which would be read as a version "
            "number. Give it a word."
        )
    for snap in versions:
        if snap.label and label_slug(snap.label) == slug:
            raise VersionError(f"{snap.path.name} already has the label {snap.label!r}.")
    return slug


def _copy_dossier(draft: Path, staging: Path) -> None:
    target = staging / DOSSIER_COPY
    target.mkdir()
    for child in dossier_files(dossier_dir(draft)):
        shutil.copyfile(child, target / child.name)


def _write(draft: Path, raw: bytes, snap: Snapshot, staging: Path, with_dossier: bool) -> None:
    if with_dossier:
        _copy_dossier(draft, staging)
    (staging / snap.draft_name).write_bytes(raw)
    for ref, figure in figure_files(draft, as_read_text(raw, draft)):
        (staging / ref).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(figure, staging / ref)
    manifest = {
        key: value
        for key, value in asdict(snap).items()
        if key != "path" and not (key in _RUN_FIELDS and value is None)
    }
    (staging / SNAPSHOT_JSON).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _sweep(root: Path) -> None:
    # `.tmp-gone-*` is a version `_runs` is deleting, and its own to finish.
    for child in root.glob(f"{_STAGING}*"):
        try:
            stale = time.time() - child.stat().st_mtime > STALE_SECONDS
        except OSError:
            # Another snapshot placed or removed it since the listing.
            continue
        if stale and child.is_dir() and not child.name.startswith(f"{_STAGING}gone-"):
            shutil.rmtree(child, ignore_errors=True)


# The staging folder that claims `number`, or None when another snapshot holds it.
def _claimed(draft: Path, root: Path, number: int) -> Path | None:
    staging = root / f"{_STAGING}{number:03d}"
    try:
        staging.mkdir()
    except FileExistsError:
        return None
    if any(found == number for found, _ in numbered_dirs(draft)):
        staging.rmdir()
        return None
    return staging


def _place(draft: Path, raw: bytes, snap: Snapshot, slug: str, with_dossier: bool) -> Snapshot:
    root = dossier_dir(draft) / VERSIONS_DIR
    root.mkdir(parents=True, exist_ok=True)
    _sweep(root)
    numbered = numbered_dirs(draft)
    first = numbered[-1][0] + 1 if numbered else 1
    for number in range(first, first + _TRIES):
        staging = _claimed(draft, root, number)
        if staging is None:
            continue
        name = f"{number:03d}-{slug}" if slug else f"{number:03d}"
        snap = replace(snap, number=number, path=root / name)
        try:
            _write(draft, raw, snap, staging, with_dossier)
            staging.rename(snap.path)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return snap
    raise VersionError(f"No free snapshot number for {draft.name} after {_TRIES} tries.")


def _checked(trigger: str, label: str) -> None:
    if trigger not in TRIGGERS:
        raise VersionError(f"Unknown snapshot trigger {trigger!r}; expected one of {TRIGGERS}.")
    if trigger not in LABELLED and label:
        raise VersionError(
            "An automatic snapshot is numbered only; pass the label as revision_label."
        )


class _Asked(TypedDict, total=False):
    trigger: Required[str]
    label: str
    revision_label: str
    with_dossier: bool
    ends_run: bool
    in_session: bool
    records: bool
    skips_after: Callable[[Snapshot], bool] | None


def take(draft: Path, **asked: Unpack[_Asked]) -> Snapshot | None:
    """As `take_or_held`, but None when it was skipped."""
    snap, taken = take_or_held(draft, **asked)
    return snap if taken else None


def take_or_held(
    draft: Path,
    *,
    trigger: str,
    label: str = "",
    revision_label: str = "",
    with_dossier: bool = False,
    ends_run: bool = True,
    in_session: bool = True,
    records: bool = True,
    skips_after: Callable[[Snapshot], bool] | None = None,
) -> tuple[Snapshot, bool]:
    """The version, and whether it was taken now: `mark-revision` is skipped when unchanged since
    the latest, which is then the answer, and `manual` only where `skips_after` says yes to it.
    `with_dossier` also keeps the dossier's files, for a rollback.
    The draft's authorship is recorded first; a caller that records it itself passes
    `records=False`. `in_session` is false for the webapp, whatever session it was started from.
    """
    _checked(trigger, label)
    if records:
        where = session.run_session() if in_session else None
        authorship.at_snapshot(draft, where, ends_run=ends_run)
    raw = draft.read_bytes()
    fingerprint = digest(as_read_text(raw, draft))
    versions = list_versions(draft)
    slug = _checked_slug(label, versions) if trigger in LABELLED else ""
    skips = (lambda _: True) if trigger == MARK_REVISION else skips_after
    held = latest_kept(versions) if skips else None
    if held and skips(held) and holds(held, draft, raw, fingerprint, with_dossier=with_dossier):
        return held, False
    unplaced = Snapshot(
        number=0,
        label=label,
        # With its offset, or a backup read in another time zone would take it for another moment.
        taken_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        trigger=trigger,
        revision_label=revision_label,
        fingerprint=fingerprint,
        draft_name=draft.name,
        path=dossier_dir(draft) / VERSIONS_DIR,
    )
    return _place(draft, raw, unplaced, slug, with_dossier), True
