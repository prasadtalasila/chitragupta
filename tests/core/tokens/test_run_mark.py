import json

import pytest

from chitragupta.core import config, tokens
from chitragupta.core.tokens import _log

DRAFT = "content/drafts/a.md"


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "content" / "drafts")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    draft = tmp_path / DRAFT
    draft.parent.mkdir(parents=True)
    draft.write_text("text\n", encoding="utf-8")
    transcript = tmp_path / "claude" / "projects" / "-x" / "cc1.jsonl"
    transcript.parent.mkdir(parents=True)
    row = {
        "type": "assistant",
        "effort": "high",
        "message": {
            "id": "m1",
            "model": "claude-sonnet-5-5",
            "usage": {"input_tokens": 3, "output_tokens": 7},
        },
    }
    transcript.write_text(json.dumps(row) + "\n", encoding="utf-8")
    return tmp_path


def _environ(root):
    return {"CLAUDE_CONFIG_DIR": str(root / "claude")}


def _rows():
    return [json.loads(line) for line in _log.path().read_text().splitlines()]


def test_a_run_is_marked_with_its_draft_and_no_skill(project):
    end = tokens.mark_run("claude-code", "cc1", DRAFT, _environ(project), project, 0)
    assert end == _log.path().stat().st_size
    (row,) = _rows()
    assert row["kind"] == "mark"
    assert row["draft"] == "a.md"
    assert row["skill"] is None
    assert row["harness"] == "claude-code"
    assert row["session"] == "cc1"
    assert row["model"] == "claude-sonnet-5-5"
    assert row["effort"] == "high"
    assert row["usage"]["output"] == 7


def test_a_run_a_skill_already_marked_is_not_marked_again(project):
    after = tokens.log_size()
    _log.append({"kind": "mark", "harness": "claude-code", "session": "cc1", "skill": "x"})
    assert tokens.mark_run("claude-code", "cc1", DRAFT, _environ(project), project, after) is None
    assert len(_rows()) == 1


def test_an_earlier_turns_mark_does_not_stop_this_one(project):
    _log.append({"kind": "mark", "harness": "claude-code", "session": "cc1"})
    after = tokens.log_size()
    assert tokens.mark_run("claude-code", "cc1", DRAFT, _environ(project), project, after)
    assert len(_rows()) == 2


def test_an_unknown_session_writes_nothing(project):
    assert tokens.mark_run("claude-code", "gone", DRAFT, _environ(project), project, 0) is None
    assert not _log.path().exists()
