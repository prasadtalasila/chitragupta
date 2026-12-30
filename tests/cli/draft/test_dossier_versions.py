import json
from datetime import datetime

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.cli.draft import diff as diff_cli
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _retrieval, _runs, _versions
from tests.cli._same_dict import assert_same_dict
from tests.kits.draft import versioned_draft as _draft


def test_snapshot_command_prints_ref_and_exits_0(isolated_config, capsys):
    draft = _draft()
    _versions.take(draft, trigger="mark-revision")

    assert dossier_cli.main(["snapshot", str(draft), "--label", "sent to supervisor"]) == 0

    out = capsys.readouterr().out
    assert out.startswith("Snapshot 002-sent-to-supervisor of ")
    assert "survey.md" in out
    assert snapshots.latest(draft).trigger == "manual"


def test_snapshot_command_starts_a_revision_pass_when_asked(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    log = dossier.dossier_dir(draft) / "retrieval.md"

    assert dossier_cli.main(["snapshot", str(draft), "--label", "a"]) == 0
    assert "| revision |" not in log.read_text(encoding="utf-8")
    assert dossier_cli.main(["snapshot", str(draft), "--label", "b", "--new-revision"]) == 0
    assert "| revision | b |" in log.read_text(encoding="utf-8")


def test_snapshot_command_says_when_nothing_changed_and_exits_0(isolated_config, capsys):
    draft = _draft()
    assert dossier_cli.main(["snapshot", str(draft), "--label", "a"]) == 0
    capsys.readouterr()

    assert dossier_cli.main(["snapshot", str(draft), "--label", "b", "--new-revision"]) == 0

    assert capsys.readouterr().out == (
        "No text, TikZ figure or dossier note has changed since 001, a. No new version was taken. "
        "A new revision pass was started: b.\n"
    )


def test_a_label_given_after_a_skill_finished_is_one_a_diff_can_name(isolated_config, capsys):
    draft = _draft()
    dossier.init(draft, "survey")
    _runs.finish_skill(draft, "survey-writer", ("codex", "s1"))
    assert len(snapshots.list_versions(draft)) == 1

    assert dossier_cli.main(["snapshot", str(draft), "--label", "sent to Ana"]) == 0
    assert "Snapshot 002-sent-to-ana of" in capsys.readouterr().out

    draft.write_text("# Another\n", encoding="utf-8")
    assert diff_cli.main([str(draft), "--against", "sent to Ana"]) == 0
    assert "sent to Ana" in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["2024", "!!!"])
def test_snapshot_command_bad_label_exits_1(isolated_config, capsys, bad):
    draft = _draft()

    assert dossier_cli.main(["snapshot", str(draft), "--label", bad]) == 1

    assert capsys.readouterr().err.startswith("[error] ")
    assert snapshots.list_versions(draft) == []


def test_snapshot_command_on_a_missing_draft_exits_1(isolated_config, capsys):
    missing = config.DRAFTS_DIR / "nowhere.md"

    assert dossier_cli.main(["snapshot", str(missing), "--label", "x"]) == 1

    assert "No such draft" in capsys.readouterr().err


class _Clock:
    def __init__(self, *times):
        self.times = iter(times)

    def now(self):
        return next(self.times)


def test_versions_command_lists_and_json(isolated_config, capsys, monkeypatch):
    straddling = (datetime(2026, 1, 1, 12, 0, 59), datetime(2026, 1, 1, 12, 1, 0))
    monkeypatch.setattr(_versions, "datetime", _Clock(*straddling))
    draft = _draft()
    _retrieval.mark_revision(draft, "shorten §4")
    _versions.take(draft, trigger="manual", label="sent to supervisor")
    capsys.readouterr()

    assert dossier_cli.main(["versions", str(draft)]) == 0
    lines = capsys.readouterr().out.splitlines()
    first, second = (snap.taken_at[:16].split("T") for snap in snapshots.list_versions(draft))
    assert lines[1].split() == ["001", *first, "mark-revision", '"shorten', '§4"']
    assert lines[0].split() == [
        "002",
        *second,
        "manual",
        "sent",
        "to",
        "supervisor",
        "(no",
        "dossier)",
    ]
    assert not lines[1].endswith("(no dossier)")

    assert dossier_cli.main(["versions", str(draft), "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert list(document) == ["verb", "command", "version", "dossier_versions", "notes"]
    listed = document["dossier_versions"]
    assert [entry["number"] for entry in listed] == [1, 2]
    assert listed[1]["label"] == "sent to supervisor"
    assert listed[1]["path"] == "dossiers/dt/survey/versions/002-sent-to-supervisor"
    assert set(listed[0]) == {
        "number",
        "label",
        "taken_at",
        "trigger",
        "revision_label",
        "fingerprint",
        "draft_name",
        "path",
        "has_dossier",
        "taken_by",
        "phase",
        "skill",
        "harness",
        "session",
    }


def test_versions_command_with_none_says_so(isolated_config, capsys):
    draft = _draft()

    assert dossier_cli.main(["versions", str(draft)]) == 0
    assert "no snapshots yet" in capsys.readouterr().out
    assert dossier_cli.main(["versions", str(draft), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["dossier_versions"] == []


def test_versions_command_on_a_corrupt_manifest_exits_1(isolated_config, capsys):
    draft = _draft()
    snap = _versions.take(draft, trigger="mark-revision")
    (snap.path / snapshots.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")

    assert dossier_cli.main(["versions", str(draft)]) == 1
    assert capsys.readouterr().err.startswith("[error] ")


def test_status_reports_versions_line(isolated_config, capsys):
    draft = _draft()
    dossier.init(draft, "survey")
    assert dossier_cli.main(["status", str(draft)]) == 0
    assert "Versions: none yet" in capsys.readouterr().out

    _versions.take(draft, trigger="mark-revision")
    newest = _versions.take(draft, trigger="manual", label="milestone")
    assert dossier_cli.main(["status", str(draft)]) == 0
    assert f"Versions: 2, latest 002 ({newest.taken_at[:10]})" in capsys.readouterr().out


def test_status_reports_an_unreadable_snapshot_without_failing(isolated_config, capsys):
    draft = _draft()
    dossier.init(draft, "survey")
    snap = _versions.take(draft, trigger="mark-revision")
    (snap.path / snapshots.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")

    assert dossier_cli.main(["status", str(draft)]) == 0
    assert "Versions: unreadable" in capsys.readouterr().out


def test_versions_text_is_rendered_from_the_printed_document(isolated_config, capsys):
    draft = _draft()
    _versions.take(draft, trigger="manual", label="sent to supervisor")
    capsys.readouterr()
    document = assert_same_dict("draft dossier versions", [str(draft)], capsys)
    assert [entry["label"] for entry in document["dossier_versions"]] == ["sent to supervisor"]


def test_versions_text_marks_a_version_that_holds_no_dossier(isolated_config, capsys):
    draft = _draft()
    _versions.take(draft, trigger="manual", label="plain")
    _versions.take(draft, trigger="manual", label="kept", with_dossier=True)
    capsys.readouterr()

    assert dossier_cli.main(["versions", str(draft)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1].endswith("plain  (no dossier)")
    assert lines[0].endswith("kept")
