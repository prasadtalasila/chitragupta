from chitragupta.core import config
from chitragupta.core.draft.dossier import _checkpoints, _retrieval
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._versions import AGENT_RUN, MARK_REVISION, list_versions, take
from chitragupta.core.tokens import _mark
from tests.conftest import versioned_draft
from tests.core.draft.test_versions_agent_run import _with_dossier
from tests.core.tokens.test_mark import _in_claude


def test_tokens_mark_takes_end_checkpoint(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)

    _mark.build_tokens_mark(str(draft), "survey-writer")

    end = list_versions(draft)[-1]
    assert (end.trigger, end.phase, end.skill) == (AGENT_RUN, "end", "survey-writer")
    assert (end.harness, end.session) == ("claude-code", "cc1")


def test_tokens_mark_outside_session_takes_none(isolated_config):
    draft = _with_dossier()

    _mark.build_tokens_mark(str(draft), "survey-writer")

    assert list_versions(draft) == []


def test_tokens_mark_checkpoints_when_the_session_log_is_lost(
    isolated_config, tmp_path, monkeypatch
):
    draft = _with_dossier()
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "gone")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "nowhere"))

    payload = _mark.build_tokens_mark(str(draft), "draft-reviser")

    assert payload["recorded"] is False
    assert list_versions(draft)[-1].session == "gone"


def test_mark_revision_records_session(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)

    _retrieval.mark_revision(draft, "pass")

    snap = list_versions(draft)[-1]
    assert (snap.trigger, snap.session, snap.phase) == (MARK_REVISION, "cc1", None)


def test_mark_revision_skipped_writes_start(isolated_config, tmp_path, monkeypatch):
    draft = _with_dossier()
    _in_claude(tmp_path, monkeypatch)
    _retrieval.mark_revision(draft, "first")

    _retrieval.mark_revision(draft, "second")

    kinds = [(snap.trigger, snap.phase) for snap in list_versions(draft)]
    assert kinds == [(MARK_REVISION, None), (AGENT_RUN, "start")]


def test_mark_revision_by_hand_starts_nothing(isolated_config):
    draft = _with_dossier()
    _retrieval.mark_revision(draft, "first")

    _retrieval.mark_revision(draft, "second")

    assert [snap.trigger for snap in list_versions(draft)] == [MARK_REVISION]


def test_init_existing_draft_takes_start(isolated_config, tmp_path, monkeypatch):
    draft = versioned_draft()
    _in_claude(tmp_path, monkeypatch)

    build_dossier_init(str(draft), "survey")

    start = list_versions(draft)[-1]
    assert (start.phase, start.source.read_text()) == ("start", draft.read_text())


def test_init_absent_draft_takes_empty_start(isolated_config, tmp_path, monkeypatch):
    draft = config.DRAFTS_DIR / "dt" / "new.md"
    _in_claude(tmp_path, monkeypatch)

    build_dossier_init(str(draft), "survey")

    start = list_versions(draft)[-1]
    assert (start.phase, start.source.read_bytes()) == ("start", b"")


def test_init_by_hand_takes_none(isolated_config):
    draft = versioned_draft()

    build_dossier_init(str(draft), "survey")

    assert list_versions(draft) == []


def test_checkpoint_without_dossier_takes_none(isolated_config):
    draft = versioned_draft()

    assert _checkpoints.checkpoint(draft, "start", None, ("codex", "t")) is None


def test_checkpoint_failure_is_a_note(isolated_config, monkeypatch, capsys):
    draft = _with_dossier()
    monkeypatch.setattr(_checkpoints, "take", _refuse)

    assert _checkpoints.checkpoint(draft, "end", None, ("codex", "t")) is None


def _refuse(*_args, **_kwargs):
    raise OSError("disk full")


def test_run_session_reads_the_given_environment(isolated_config):
    assert _checkpoints.run_session({}) is None


def test_existing_snapshots_unaffected_by_run_mark_default(isolated_config):
    draft = _with_dossier()

    assert take(draft, trigger=MARK_REVISION).session is None


def test_checkpoint_outside_drafts_takes_none(isolated_config, tmp_path):
    outside = tmp_path / "notes" / "z.md"
    outside.parent.mkdir()
    outside.write_text("t\n", encoding="utf-8")

    assert _checkpoints.checkpoint(outside, "end", None, ("codex", "t")) is None


def test_a_draft_that_is_not_utf8_is_a_note_not_a_failure(isolated_config):
    draft = _with_dossier()
    draft.write_bytes("caf\xe9\n".encode("latin-1"))

    assert _checkpoints.checkpoint(draft, "end", None, ("codex", "t")) is None
