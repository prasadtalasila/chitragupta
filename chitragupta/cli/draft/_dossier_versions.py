"""`dossier versions` and `snapshot`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._versions import AGENT_RUN
from chitragupta.core.draft.dossier._versions_commands import (
    DossierSnapshotPayload,
    DossierVersionsPayload,
    VersionEntry,
)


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
    show_all, hidden = payload.get("show_all", False), payload["hidden"]
    for snap in reversed(payload["dossier_versions"]):
        if snap["trigger"] == AGENT_RUN and not show_all:
            continue
        when = snap["taken_at"][:16].replace("T", " ")
        line = f"{snap['number']:03d}  {when}  {snap['taken_by']:<13}  {_about(snap)}"
        if not snap["has_dossier"]:
            line = f"{line.rstrip()}  (no dossier)"
        yield out(f"{line.rstrip()}\n")
    if hidden and not show_all:
        yield out(f"{hidden} agent-run checkpoints hidden; --all shows them.\n")


def render_versions(payload: DossierVersionsPayload) -> str:
    return stdout_of(versions_lines(payload))


def snapshot_lines(payload: DossierSnapshotPayload) -> Iterator[Line]:
    yield out(f"Snapshot {payload['snapshot']} of {payload['draft']}\n")


def render_snapshot(payload: DossierSnapshotPayload) -> str:
    return stdout_of(snapshot_lines(payload))
