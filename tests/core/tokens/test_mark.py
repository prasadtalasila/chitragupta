import json

import pytest

from chitragupta.core import config
from chitragupta.core.refusals import NotFound
from chitragupta.core.tokens import _mark


def _transcript(home):
    path = home / "projects" / "-x" / "cc1.jsonl"
    path.parent.mkdir(parents=True)
    row = {
        "type": "assistant",
        "effort": "high",
        "message": {
            "id": "m1",
            "model": "claude-sonnet-5-5",
            "usage": {
                "input_tokens": 3,
                "cache_read_input_tokens": 1000,
                "cache_creation_input_tokens": 20,
                "output_tokens": 7,
            },
        },
    }
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "content" / "drafts")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    draft = config.DRAFTS_DIR / "x" / "y.md"
    draft.parent.mkdir(parents=True)
    draft.write_text("text\n", encoding="utf-8")
    for name in ("CODEX_THREAD_ID", "OPENCODE", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    return draft


def _in_claude(tmp_path, monkeypatch):
    _transcript(tmp_path / "claude")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))


def test_mark_writes_one_mark_line(project, tmp_path, monkeypatch):
    _in_claude(tmp_path, monkeypatch)
    payload = _mark.build_tokens_mark(str(project), "draft-reviser")
    lines = (config.CONTENT_DIR / "tokens.jsonl").read_text().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["kind"] == "mark"
    assert row["effort"] == "high"
    assert row["draft"] == "x/y.md"
    assert row["skill"] == "draft-reviser"
    assert row["harness"] == "claude-code"
    assert row["session"] == "cc1"
    assert row["model"] == "claude-sonnet-5-5"
    assert row["usage"]["cache_read"] == 1000
    assert payload["recorded"] is True
    assert payload["usage"] == row["usage"]


def test_mark_without_skill_records_null(project, tmp_path, monkeypatch):
    _in_claude(tmp_path, monkeypatch)
    _mark.build_tokens_mark(str(project), None)
    row = json.loads((config.CONTENT_DIR / "tokens.jsonl").read_text())
    assert row["skill"] is None


def test_mark_outside_a_session_notes_and_writes_nothing(project):
    payload = _mark.build_tokens_mark(str(project), None)
    assert payload["recorded"] is False
    assert payload["harness"] is None
    assert any("session" in note for note in payload["notes"])
    assert not (config.CONTENT_DIR / "tokens.jsonl").exists()


def test_mark_with_a_session_but_no_log_says_so(project, tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "gone")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "empty"))
    payload = _mark.build_tokens_mark(str(project), None)
    assert (payload["recorded"], payload["harness"], payload["session"]) == (
        False,
        "claude-code",
        "gone",
    )
    assert payload["notes"] == [
        "claude-code session gone found, but its log could not be located: nothing recorded."
    ]
    assert not (config.CONTENT_DIR / "tokens.jsonl").exists()


def test_mark_unreadable_log_notes_and_writes_nothing(project, tmp_path, monkeypatch):
    _in_claude(tmp_path, monkeypatch)
    log = tmp_path / "claude" / "projects" / "-x" / "cc1.jsonl"
    log.unlink()
    log.mkdir()
    payload = _mark.build_tokens_mark(str(project), None)
    assert payload["recorded"] is False
    assert payload["notes"]
    assert not (config.CONTENT_DIR / "tokens.jsonl").exists()


def test_mark_missing_draft_refuses(project):
    with pytest.raises(NotFound):
        _mark.build_tokens_mark(str(project.parent / "absent.md"), None)


def test_render_names_the_total_or_the_note(project, tmp_path, monkeypatch):
    _in_claude(tmp_path, monkeypatch)
    payload = _mark.build_tokens_mark(str(project), None)
    assert _mark.render_mark(payload) == "Recorded claude-code session cc1: 1,030 tokens so far.\n"
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    again = _mark.build_tokens_mark(str(project), None)
    assert _mark.render_mark(again) == "Nothing recorded.\n"


def test_a_draft_outside_the_drafts_dir_is_recorded_by_its_project_path(
    project, tmp_path, monkeypatch
):
    _in_claude(tmp_path, monkeypatch)
    outside = tmp_path / "notes" / "z.md"
    outside.parent.mkdir()
    outside.write_text("t\n", encoding="utf-8")
    _mark.build_tokens_mark(str(outside), None)
    row = json.loads((config.CONTENT_DIR / "tokens.jsonl").read_text())
    assert row["draft"] == "notes/z.md"
