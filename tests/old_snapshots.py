import json

from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL, MARK_REVISION, list_versions


def old_snapshot(draft, trigger, **run):
    absent = not draft.exists()
    if absent:
        draft.write_bytes(b"")
    snap = take(draft, trigger=MANUAL, label="old", with_dossier=True, records=False)
    if absent:
        draft.unlink()
    manifest = json.loads(snap.manifest.read_text(encoding="utf-8"))
    manifest |= {"trigger": trigger, "label": ""}
    manifest |= {key: value for key, value in run.items() if value is not None}
    snap.manifest.write_text(json.dumps(manifest), encoding="utf-8")
    snap.path.rename(snap.path.with_name(snap.ref))
    return list_versions(draft)[-1]


def old_agent_run(draft, phase, skill=None, harness="codex", session="s1"):
    return old_snapshot(
        draft, "agent-run", phase=phase, skill=skill, harness=harness, session=session
    )


def old_mark_revision(draft, session=None):
    harness = "codex" if session else None
    return old_snapshot(draft, MARK_REVISION, harness=harness, session=session)
