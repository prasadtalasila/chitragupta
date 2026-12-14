import json

import pytest

from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._versions import (
    AGENT_RUN,
    MANUAL,
    MARK_REVISION,
    RunMark,
    Snapshot,
    VersionError,
    list_versions,
    take,
)
from chitragupta.core.draft.dossier._versions_commands import taken_by
from tests.conftest import versioned_draft


def _with_dossier():
    draft = versioned_draft()
    dossier_dir(draft).mkdir(parents=True, exist_ok=True)
    (dossier_dir(draft) / "scope.md").write_text("scope\n", encoding="utf-8")
    return draft


def test_agent_run_end_skipped_when_unchanged(isolated_config):
    draft = _with_dossier()
    take(draft, trigger=MARK_REVISION, with_dossier=True)

    end = take(draft, trigger=AGENT_RUN, with_dossier=True, run=RunMark(phase="end"))

    assert end is None


def test_agent_run_end_taken_when_changed(isolated_config):
    draft = _with_dossier()
    take(draft, trigger=MARK_REVISION, with_dossier=True)
    draft.write_text("# A survey\n\nnew words\n", encoding="utf-8")

    end = take(
        draft, trigger=AGENT_RUN, with_dossier=True, run=RunMark(phase="end", skill="survey-writer")
    )

    assert end.trigger == AGENT_RUN and end.phase == "end" and end.skill == "survey-writer"


def test_agent_run_start_never_skipped(isolated_config):
    draft = _with_dossier()
    take(draft, trigger=MARK_REVISION, with_dossier=True)

    start = take(draft, trigger=AGENT_RUN, with_dossier=True, run=RunMark(phase="start"))

    assert start is not None and start.phase == "start"


def test_empty_start_records_empty_draft(isolated_config):
    draft = _with_dossier()
    draft.unlink()

    start = take(draft, trigger=AGENT_RUN, with_dossier=True, run=RunMark(phase="start"))

    assert start.source.read_bytes() == b""


def test_fields_round_trip(isolated_config):
    draft = _with_dossier()
    run = RunMark(phase="start", skill="draft-reviser", harness="claude-code", session="abc")

    take(draft, trigger=AGENT_RUN, with_dossier=True, run=run)

    got = list_versions(draft)[-1]
    assert (got.phase, got.skill, got.harness, got.session) == (
        "start",
        "draft-reviser",
        "claude-code",
        "abc",
    )


def test_mark_revision_keeps_session_without_phase(isolated_config):
    draft = _with_dossier()

    snap = take(
        draft, trigger=MARK_REVISION, with_dossier=True, run=RunMark(harness="codex", session="t1")
    )

    manifest = json.loads((snap.path / "snapshot.json").read_text())
    assert manifest["session"] == "t1" and "phase" not in manifest and "skill" not in manifest


def test_manifest_without_run_fields_is_unchanged(isolated_config):
    draft = _with_dossier()

    snap = take(draft, trigger=MARK_REVISION)

    manifest = json.loads((snap.path / "snapshot.json").read_text())
    assert set(manifest) == {
        "number",
        "label",
        "taken_at",
        "trigger",
        "revision_label",
        "fingerprint",
        "draft_name",
    }


def test_old_snapshot_reads_without_fields(isolated_config):
    draft = _with_dossier()
    snap = take(draft, trigger=MARK_REVISION)

    got = list_versions(draft)[-1]

    assert got == snap and (got.phase, got.skill, got.harness, got.session) == (
        None,
        None,
        None,
        None,
    )


@pytest.mark.parametrize(
    ("trigger", "run"),
    [
        (AGENT_RUN, RunMark()),
        (AGENT_RUN, RunMark(phase="middle")),
        (MARK_REVISION, RunMark(phase="end")),
    ],
)
def test_phase_only_and_always_for_agent_run(isolated_config, trigger, run):
    draft = _with_dossier()

    with pytest.raises(VersionError, match="phase"):
        take(draft, trigger=trigger, run=run)


def test_agent_run_takes_no_label(isolated_config):
    draft = _with_dossier()

    with pytest.raises(VersionError, match="numbered only"):
        take(draft, trigger=AGENT_RUN, label="mine", run=RunMark(phase="end"))


def _snap(trigger, label=""):
    return Snapshot(1, label, "2026-12-14T10:00:00", trigger, "", "f", "survey.md", path=None)


@pytest.mark.parametrize(
    ("trigger", "label", "expected"),
    [
        (MANUAL, "webapp-bind-20261214-095800-a3f1", "webapp-bind"),
        (MANUAL, "webapp-edit-20261214-102100-0b2c", "webapp-edit"),
        (MANUAL, "webapp-113-20261214-102100-0b2c", "webapp-113"),
        (MANUAL, "before-rollback-20261214-104000-ffff", "before-rollback"),
        (MANUAL, "sent to supervisor", "manual"),
        (MARK_REVISION, "", "mark-revision"),
        (AGENT_RUN, "", "agent-run"),
    ],
)
def test_taken_by(trigger, label, expected):
    assert taken_by(_snap(trigger, label)) == expected
