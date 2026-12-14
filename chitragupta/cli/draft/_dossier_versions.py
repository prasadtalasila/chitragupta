"""`dossier versions` and `snapshot`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._versions_commands import (
    DossierSnapshotPayload,
    DossierVersionsPayload,
)


def versions_lines(payload: DossierVersionsPayload) -> Iterator[Line]:
    if not payload["dossier_versions"]:
        yield out(
            f"{payload['draft_name']} has no snapshots yet; "
            "`dossier mark-revision` takes the first.\n"
        )
        return
    for snap in payload["dossier_versions"]:
        label = snap["revision_label"]
        about = snap["label"] or (f'"{label}"' if label else "")
        line = f"{snap['number']:03d}  {snap['taken_at'][:10]}  {snap['trigger']:<13}  {about}"
        if not snap["has_dossier"]:
            line = f"{line.rstrip()}  (no dossier)"
        yield out(f"{line.rstrip()}\n")


def render_versions(payload: DossierVersionsPayload) -> str:
    return stdout_of(versions_lines(payload))


def snapshot_lines(payload: DossierSnapshotPayload) -> Iterator[Line]:
    yield out(f"Snapshot {payload['snapshot']} of {payload['draft']}\n")


def render_snapshot(payload: DossierSnapshotPayload) -> str:
    return stdout_of(snapshot_lines(payload))
