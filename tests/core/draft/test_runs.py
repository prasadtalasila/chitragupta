import json
import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft.authorship import _files, _store, labelled
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.dossier import _retrieval, _runs, _stage, dossier_dir
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._rollback import rollback
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import (
    MANUAL,
    MARK_REVISION,
    SKELETON,
    SKELETON_EDITED,
    list_versions,
)
from chitragupta.core.draft.dossier._versions_commands import taken_by
from chitragupta.core.draft import tokens_mark
from chitragupta.core.tokens import _log
from tests.core.tokens.test_mark import _in_claude
from tests.kits.draft import versioned_draft
from tests.old_snapshots import old_agent_run

HERE = ("codex", "s1")


def _with_dossier():
    draft = versioned_draft()
    dossier_dir(draft).mkdir(parents=True, exist_ok=True)
    (dossier_dir(draft) / "scope.md").write_text("scope\n", encoding="utf-8")
    return draft


def _triggers(draft):
    return [snap.trigger for snap in list_versions(draft)]


def _append(draft, text):
    with draft.open("a", encoding="utf-8") as handle:
        handle.write(text)


def _agents(draft):
    return sum(who != "person" for who in labelled(draft, []).labels.authors)


def test_a_finished_skill_keeps_one_snapshot_named_for_it(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)

    tokens_mark.build_tokens_mark(str(draft), "survey-writer")

    (kept,) = list_versions(draft)
    assert (kept.trigger, taken_by(kept)) == (MANUAL, "skill-survey-writer")
    assert (kept.path / "dossier" / "scope.md").is_file()


def test_a_finished_run_with_no_skill_named_still_keeps_one(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)

    tokens_mark.build_tokens_mark(str(draft), None)

    assert [taken_by(snap) for snap in list_versions(draft)] == ["skill"]


def test_a_finished_skill_keeps_none_when_nothing_changed(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    take(draft, trigger=MARK_REVISION, with_dossier=True)
    _in_claude(tmp_path, monkeypatch)

    tokens_mark.build_tokens_mark(str(draft), "draft-reviser")

    assert _triggers(draft) == [MARK_REVISION]


def test_a_first_draft_can_be_rolled_back_to_after_edits_in_an_editor(
    isolated_config, tmp_path, monkeypatch
):
    draft = _with_dossier()
    first = draft.read_bytes()
    _in_claude(tmp_path, monkeypatch)
    tokens_mark.build_tokens_mark(str(draft), "survey-writer")
    draft.write_text("rewritten\n", encoding="utf-8")
    _retrieval.mark_revision(draft, "a change")

    rollback(draft, "001-" + list_versions(draft)[0].label)

    assert draft.read_bytes() == first


def test_tokens_mark_outside_a_session_keeps_none(isolated_config):
    draft = _with_dossier()

    tokens_mark.build_tokens_mark(str(draft), "survey-writer")

    assert list_versions(draft) == []


def test_a_finished_skill_keeps_one_when_the_session_log_is_lost(
    isolated_config, tmp_path, monkeypatch
):
    draft = _with_dossier()
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "gone")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "nowhere"))

    payload = tokens_mark.build_tokens_mark(str(draft), "draft-reviser")

    assert payload["recorded"] is False
    assert len(list_versions(draft)) == 1


def test_a_finished_skill_without_a_dossier_keeps_none(isolated_config, tmp_path, monkeypatch):
    draft = versioned_draft()
    _in_claude(tmp_path, monkeypatch)

    tokens_mark.build_tokens_mark(str(draft), "survey-writer")

    assert not dossier_dir(draft).exists()


def test_a_snapshot_that_cannot_be_taken_is_a_note(isolated_config, tmp_path, monkeypatch, capsys):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)
    monkeypatch.setattr(_runs, "take_skill_snapshot", _refuse)

    payload = tokens_mark.build_tokens_mark(str(draft), "survey-writer")

    assert payload["recorded"] is True


def _refuse(*_args, **_kwargs):
    raise OSError("disk full")


def test_mark_revision_takes_nothing_more_when_unchanged(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)
    _retrieval.mark_revision(draft, "first")

    _retrieval.mark_revision(draft, "second")

    assert _triggers(draft) == [MARK_REVISION]


def test_init_takes_no_snapshot(isolated_config, tmp_path, monkeypatch):
    draft = versioned_draft()
    _in_claude(tmp_path, monkeypatch)

    build_dossier_init(str(draft), "survey")
    _append(draft, "\nwritten by it\n")
    _runs.mark_run(draft, "end", "survey-writer", ("claude-code", "cc1"))

    assert list_versions(draft) == []
    assert _agents(draft) == 3


def test_a_run_from_an_absent_draft_owns_every_word(isolated_config, tmp_path, monkeypatch):
    draft = config.DRAFTS_DIR / "dt" / "new.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    _in_claude(tmp_path, monkeypatch)

    build_dossier_init(str(draft), "survey")
    draft.write_text("all of it\n", encoding="utf-8")
    _runs.mark_run(draft, "end", "survey-writer", ("claude-code", "cc1"))

    assert set(labelled(draft, []).labels.authors) != {"person"}
    assert _agents(draft) == 3


def test_a_run_without_a_dossier_or_outside_drafts_records_nothing(isolated_config, tmp_path):
    draft = versioned_draft()
    outside = tmp_path / "z.md"
    outside.write_text("t\n", encoding="utf-8")

    _runs.mark_run(draft, "start", None, HERE)
    _runs.mark_run(outside, "end", None, HERE)

    assert not dossier_dir(draft).exists()


def test_a_draft_that_is_not_utf8_is_a_note_not_a_failure(isolated_config):
    draft = _with_dossier()
    draft.write_bytes("caf\xe9\n".encode("latin-1"))

    _runs.mark_run(draft, "end", None, HERE)

    assert not _files.journal_files(draft)


def test_run_session_reads_the_given_environment(isolated_config):
    assert run_session({}) is None


def _old_history():
    draft = _with_dossier()
    old_agent_run(draft, "start")
    _append(draft, "\nagent words here\n")
    old_agent_run(draft, "end", "survey-writer")
    take(draft, trigger=MANUAL, label="sent", with_dossier=True, records=False)
    return draft


@pytest.mark.parametrize("phase", ["start", "end"])
def test_a_run_deletes_old_agent_run_snapshots_and_keeps_their_authors(isolated_config, phase):
    draft = _old_history()
    before = labelled(draft, []).labels.authors

    _runs.mark_run(draft, phase, None, HERE)

    assert [snap.path.name for snap in list_versions(draft)] == ["003-sent"]
    assert labelled(draft, []).labels.authors == before
    assert _agents(draft) == 3
    assert not list((dossier_dir(draft) / "versions").glob(".*"))


def test_the_deletion_is_said_once(isolated_config, monkeypatch):
    draft = _old_history()
    said = []
    monkeypatch.setattr(_runs.events, "note", said.append)

    _runs.mark_run(draft, "start", None, HERE)
    _runs.mark_run(draft, "end", None, HERE)

    assert [note for note in said if "agent-run" in note] == [
        "Deleted the old agent-run snapshots of survey.md (2): "
        "its authorship record holds what they showed."
    ]


def test_old_snapshots_stay_until_the_journal_holds_them(isolated_config, monkeypatch):
    from chitragupta.core.draft import authorship

    draft = _old_history()
    monkeypatch.setattr(authorship, "start", lambda *_args: None)

    _runs.mark_run(draft, "start", None, HERE)

    assert _triggers(draft) == ["agent-run", "agent-run", MANUAL]


@pytest.mark.parametrize("error", [OSError("no"), ValueError("no"), KeyError("to")])
def test_a_journal_that_cannot_be_read_keeps_the_old_snapshots(isolated_config, monkeypatch, error):
    draft = _old_history()

    def broken(_draft):
        raise error

    monkeypatch.setattr(_store, "load", broken)

    _runs.mark_run(draft, "start", None, HERE)

    assert len(list_versions(draft)) == 3


def test_a_snapshot_that_cannot_be_deleted_is_a_note(isolated_config, monkeypatch):
    draft = _old_history()
    said = []
    monkeypatch.setattr(_runs.events, "note", said.append)
    monkeypatch.setattr(_runs.shutil, "rmtree", _refuse)

    _runs.mark_run(draft, "start", None, HERE)

    assert "disk full" in said[-1]
    assert MANUAL in _triggers(draft)


def test_a_rollback_to_an_old_agent_run_snapshot_still_works(isolated_config):
    draft = _old_history()
    draft.write_text("gone\n", encoding="utf-8")

    rollback(draft, "002")

    assert "agent words here" in draft.read_text(encoding="utf-8")


def test_mark_revision_keeps_a_baseline_the_deletion_cannot_take(
    isolated_config, tmp_path, monkeypatch
):
    draft = _with_dossier()
    old_agent_run(draft, "start")
    text = draft.read_bytes()

    _retrieval.mark_revision(draft, "by hand")
    draft.write_text("later\n", encoding="utf-8")
    _runs.mark_run(draft, "start", None, HERE)

    (kept,) = list_versions(draft)
    assert (kept.trigger, kept.source.read_bytes()) == (MARK_REVISION, text)


def test_a_draft_whose_journal_was_lost_reads_its_other_snapshots(isolated_config):
    draft = _old_history()
    _runs.mark_run(draft, "start", None, HERE)
    shutil.rmtree(_files.folder(draft))

    assert set(labelled(draft, []).labels.authors) == {"person"}


def _token_lines():
    target = config.CONTENT_DIR / "tokens.jsonl"
    return [json.loads(line) for line in target.read_text().splitlines()] if target.exists() else []


def test_init_in_a_session_writes_a_token_start_line(isolated_config, tmp_path, monkeypatch):
    draft = versioned_draft()
    _in_claude(tmp_path, monkeypatch)

    payload = build_dossier_init(str(draft), "survey")

    (row,) = _token_lines()
    assert (row["kind"], row["session"]) == ("start", "cc1")
    assert row["draft"] == draft.relative_to(config.DRAFTS_DIR).as_posix()
    assert payload["notes"] == []


def test_mark_revision_and_stage_in_a_session_write_token_start_lines(
    isolated_config, tmp_path, monkeypatch
):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)

    _retrieval.mark_revision(draft, "first")
    _log.append({"kind": "mark", "harness": "claude-code", "session": "cc1"})
    _stage.take_skeleton(draft, SKELETON_EDITED)
    _stage.take_skeleton(draft, SKELETON)

    assert [row["kind"] for row in _token_lines()] == ["start", "mark", "start"]


def test_a_webapp_turn_start_writes_no_token_start_line(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)

    _runs.mark_run(draft, "start", None, ("claude-code", "cc1"), "turn-1")

    assert _token_lines() == []


def test_init_outside_a_session_writes_no_token_start_line(isolated_config):
    build_dossier_init(str(versioned_draft()), "survey")

    assert _token_lines() == []


def test_a_token_start_line_that_cannot_be_written_is_only_a_note(
    isolated_config, tmp_path, monkeypatch
):
    draft = versioned_draft()
    _in_claude(tmp_path, monkeypatch)
    (config.CONTENT_DIR / "tokens.jsonl").mkdir(parents=True)

    payload = build_dossier_init(str(draft), "survey")

    (note,) = payload["notes"]
    assert note.startswith("[warning] no token start line for ")
    assert dossier_dir(draft).is_dir()
