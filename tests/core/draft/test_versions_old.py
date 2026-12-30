import json

import pytest

from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import (
    MANUAL,
    MARK_REVISION,
    Snapshot,
    VersionError,
    list_versions,
)
from chitragupta.core.draft.dossier._versions_commands import taken_by
from tests.core.draft.test_runs import _with_dossier
from tests.old_snapshots import old_agent_run


def test_an_old_agent_run_snapshot_still_reads(isolated_config):
    draft = _with_dossier()

    got = old_agent_run(draft, "start", "draft-reviser", harness="claude-code", session="abc")

    assert (got.trigger, got.phase, got.skill) == ("agent-run", "start", "draft-reviser")
    assert (got.harness, got.session) == ("claude-code", "abc")


def test_no_agent_run_snapshot_can_be_taken(isolated_config):
    draft = _with_dossier()

    with pytest.raises(VersionError, match="Unknown snapshot trigger"):
        take(draft, trigger="agent-run")


def test_a_manifest_holds_no_run_fields(isolated_config):
    draft = _with_dossier()

    snap = take(draft, trigger=MARK_REVISION)

    manifest = json.loads(snap.manifest.read_text(encoding="utf-8"))
    assert set(manifest) == {
        "number",
        "label",
        "taken_at",
        "trigger",
        "revision_label",
        "fingerprint",
        "draft_name",
    }
    got = list_versions(draft)[-1]
    assert got == snap and got.phase is got.skill is got.harness is got.session is None


@pytest.mark.parametrize(
    ("trigger", "label", "expected"),
    [
        (MANUAL, "webapp-bind-20261214-095800-a3f1", "webapp-bind"),
        (MANUAL, "webapp-edit-20261214-102100-0b2c", "webapp-edit"),
        (MANUAL, "webapp-113-20261214-102100-0b2c", "webapp-113"),
        (MANUAL, "before-rollback-20261214-104000-ffff", "before-rollback"),
        (MANUAL, "skill-survey-writer-20261223-104000-ffff", "skill-survey-writer"),
        (MANUAL, "sent to supervisor", "manual"),
        (MARK_REVISION, "", "mark-revision"),
        ("agent-run", "", "agent-run"),
    ],
)
def test_taken_by(trigger, label, expected):
    snap = Snapshot(1, label, "2026-12-14T10:00:00", trigger, "", "f", "survey.md", path=None)

    assert taken_by(snap) == expected
