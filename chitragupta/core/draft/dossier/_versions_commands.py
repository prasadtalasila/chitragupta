"""`dossier snapshot` and `versions`' builders: `_versions` keeps the snapshots."""

import re
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._versions import (
    AGENT_RUN,
    DOSSIER_COPY,
    MANUAL,
    Snapshot,
    list_versions,
    take,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound


class DossierSnapshotPayload(Envelope, results.Noted):
    draft: str
    snapshot: str
    number: int
    label: str


SNAPSHOT = Invocation(
    "draft dossier snapshot", Positional("draft", kind="path"), Option("label", "--label")
)


@results.command(SNAPSHOT)
def build_dossier_snapshot(draft: str, label: str) -> DossierSnapshotPayload:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    snap = take(path, trigger=MANUAL, label=label, with_dossier=True)
    return DossierSnapshotPayload(
        draft=draft_relpath(path), snapshot=snap.path.name, number=snap.number, label=snap.label
    )


# A label the webapp or a rollback made: `<kind>-<YYYYMMDD>-<HHMMSS>-<hex4>`.
_MADE_LABEL = re.compile(r"^(.+?)-\d{8}-\d{6}-[0-9a-f]{4}$")


def taken_by(snap: Snapshot) -> str:
    """Who took `snap`, as the version lists name it."""
    made = _MADE_LABEL.match(snap.label) if snap.trigger == MANUAL else None
    return made.group(1) if made else snap.trigger


class VersionEntry(TypedDict):
    number: int
    label: str
    taken_at: str
    trigger: str
    revision_label: str
    fingerprint: str
    draft_name: str
    path: str
    has_dossier: bool
    taken_by: str
    phase: str | None
    skill: str | None
    harness: str | None
    session: str | None


class DossierVersionsPayload(Envelope, results.Noted):
    draft_name: str
    dossier_versions: list[VersionEntry]
    hidden: int
    show_all: bool


# `--json` prints every snapshot; the name and `--all` are the text's.
NOT_YET_PRINTED = ("draft_name", "show_all")

VERSIONS = Invocation(
    "draft dossier versions", Positional("draft", kind="path"), Flag("show_all", "--all")
)


@results.command(VERSIONS)
def build_dossier_versions(
    draft: str, *, as_json: bool = False, show_all: bool = False
) -> DossierVersionsPayload:
    """`as_json`: a version directory resolving outside `content/` raises,
    as `--json` always did; text never read that path."""
    path = Path(draft)
    entries = [_version_entry(snap, strict=as_json) for snap in list_versions(path)]
    return DossierVersionsPayload(
        draft_name=path.name,
        dossier_versions=entries,
        hidden=sum(entry["trigger"] == AGENT_RUN for entry in entries),
        show_all=show_all,
    )


def _version_entry(snap: Snapshot, *, strict: bool) -> VersionEntry:
    entry = asdict(snap)
    entry["has_dossier"] = (snap.path / DOSSIER_COPY).is_dir()
    entry["taken_by"] = taken_by(snap)
    try:
        entry["path"] = snap.path.resolve().relative_to(config.CONTENT_DIR.resolve()).as_posix()
    except ValueError:
        if strict:
            raise
        entry["path"] = snap.path.as_posix()
    return entry
