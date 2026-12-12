import os
import json

import pytest

from chitragupta.cli.draft import tokens as tokens_cli
from chitragupta.core import config
from tests.cli._same_dict import assert_same_dict


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "DRAFTS_DIR", tmp_path / "content" / "drafts")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    draft = config.DRAFTS_DIR / "x" / "y.md"
    draft.parent.mkdir(parents=True)
    draft.write_text("text\n", encoding="utf-8")
    path = tmp_path / "claude" / "projects" / "-x" / "cc1.jsonl"
    path.parent.mkdir(parents=True)
    usage = {"input_tokens": 1, "output_tokens": 2}
    path.write_text(
        json.dumps({"type": "assistant", "message": {"id": "m", "usage": usage}}) + "\n",
        encoding="utf-8",
    )
    for name in ("CODEX_THREAD_ID", "OPENCODE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cc1")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    return draft


def test_json_mode_prints_the_payload(project, capsys):
    assert tokens_cli.main(["mark", str(project), "--skill", "s", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["recorded"] is True
    assert payload["session"] == "cc1"
    assert payload["usage"]["output"] == 2


def test_text_mode_prints_the_total(project, capsys):
    assert tokens_cli.main(["mark", str(project)]) == 0
    assert capsys.readouterr().out == "Recorded claude-code session cc1: 3 tokens so far.\n"


def test_text_mode_outside_a_session_notes_the_reason_and_exits_zero(project, monkeypatch, capsys):
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert tokens_cli.main(["mark", str(project)]) == 0
    assert "session" in capsys.readouterr().err


def test_a_missing_draft_exits_one(project, capsys):
    assert tokens_cli.main(["mark", str(project.parent / "none.md")]) == 1
    assert "No such draft" in capsys.readouterr().err


def test_the_text_is_rendered_from_the_printed_document(project, capsys):
    document = assert_same_dict("draft tokens mark", [str(project), "--skill", "s"], capsys)
    assert document["recorded"] is True


def test_the_reason_is_printed_once_in_text_mode(project, monkeypatch, capsys):
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert tokens_cli.main(["mark", str(project)]) == 0
    captured = capsys.readouterr()
    assert (captured.out + captured.err).count("nothing recorded") == 1
    assert captured.out == "Nothing recorded.\n"


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="root ignores directory modes")
def test_an_unwritable_content_dir_notes_the_log_and_exits_zero(project, capsys):
    config.CONTENT_DIR.mkdir(exist_ok=True)
    config.CONTENT_DIR.chmod(0o500)
    try:
        assert tokens_cli.main(["mark", str(project), "--json"]) == 0
    finally:
        config.CONTENT_DIR.chmod(0o700)
    payload = json.loads(capsys.readouterr().out)
    assert payload["recorded"] is False
    assert "tokens.jsonl" in payload["notes"][0]
    assert "could not be written" in payload["notes"][0]
    assert not (config.CONTENT_DIR / "tokens.jsonl").exists()


@pytest.fixture
def logged(project):
    line = {
        "v": 1,
        "ts": "2026-12-11T10:00:01Z",
        "kind": "mark",
        "harness": "claude-code",
        "session": "cc1",
        "model": "m",
        "draft": "x/y.md",
        "skill": "s",
        "usage": {"fresh": 1, "cache_read": 0, "cache_write": 0, "output": 2},
    }
    (config.CONTENT_DIR / "tokens.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
    return project


def test_show_json_mode_prints_the_payload(logged, capsys):
    assert tokens_cli.main(["show", "--draft", str(logged), "--by", "session", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["rows"][0]["key"] == "cc1"
    assert payload["rows"][0]["total"] == 3


def test_show_text_mode_prints_the_table(logged, capsys):
    assert tokens_cli.main(["show"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "key | sessions | harnesses | input | output | total",
        "x/y.md | 1 | 1 | 1 | 2 | ≥ 3",
        "all | 1 | 1 | 1 | 2 | ≥ 3",
        "1 line in content/tokens.jsonl",
    ]


def test_show_with_no_log_prints_an_empty_answer(project, capsys):
    assert tokens_cli.main(["show"]) == 0
    assert capsys.readouterr().out == "No token usage recorded.\n"


def test_show_text_is_rendered_from_the_printed_document(logged, capsys):
    document = assert_same_dict("draft tokens show", ["--by", "skill"], capsys)
    assert document["rows"][0]["key"] == "s"
