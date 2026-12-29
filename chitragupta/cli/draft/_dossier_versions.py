"""`dossier versions` and `snapshot`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._versions import VersionError
from chitragupta.core.draft.dossier._versions_commands import (
    DossierSnapshotPayload,
    DossierVersionsPayload,
    VersionEntry,
    build_dossier_snapshot,
    build_dossier_versions,
)
from chitragupta.core.refusals import NotFound


def _about(snap: VersionEntry) -> str:
    if snap["phase"] is not None:
        doer = snap["skill"] or f"webapp turn ({snap['harness']})"
        return f"{snap['phase']:<6} {doer}"
    if snap["taken_by"] != snap["trigger"]:
        return ""
    label = snap["revision_label"]
    return snap["label"] or (f'"{label}"' if label else "")


def versions_lines(payload: DossierVersionsPayload) -> Iterator[Line]:
    if not payload["dossier_versions"]:
        yield out(
            f"{payload['draft_name']} has no snapshots yet; "
            "`dossier mark-revision` takes the first.\n"
        )
        return
    for snap in reversed(payload["dossier_versions"]):
        when = snap["taken_at"][:16].replace("T", " ")
        line = f"{snap['number']:03d}  {when}  {snap['taken_by']:<13}  {_about(snap)}"
        if not snap["has_dossier"]:
            line = f"{line.rstrip()}  (no dossier)"
        yield out(f"{line.rstrip()}\n")


def snapshot_lines(payload: DossierSnapshotPayload) -> Iterator[Line]:
    yield out(f"{payload['said']}\n")


COMMANDS = {
    "snapshot": Command(
        build_dossier_snapshot,
        lambda a: build_dossier_snapshot(a.draft, a.label, new_revision=a.new_revision),
        snapshot_lines,
        {NotFound: ERROR, DossierError: ERROR, VersionError: ERROR},
    ),
    "versions": Command(
        build_dossier_versions,
        lambda a: build_dossier_versions(a.draft, as_json=a.json),
        versions_lines,
        {DossierError: ERROR, VersionError: ERROR},
    ),
}
