import json

import pytest

from chitragupta.core import config, events, tokens
from chitragupta.core.tokens import _log
from chitragupta.core.tokens._run_mark import start_line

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


def test_a_line_says_subagents_are_counted(project):
    tokens.mark_run("claude-code", "cc1", DRAFT, _environ(project), project, 0)
    (row,) = _rows()
    assert row["subagents"] is True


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


def test_a_turn_start_is_logged_with_its_draft_or_null(project):
    for draft in (DRAFT, None):
        tokens.start_run("claude-code", "cc1", draft, _environ(project), project)
    rows = _rows()
    assert [row["draft"] for row in rows] == ["a.md", None]
    assert [row["kind"] for row in rows] == ["start", "start"]
    assert [row["usage"]["output"] for row in rows] == [7, 7]


def test_a_repeated_turn_start_is_written_again(project):
    for _ in range(2):
        tokens.start_run("claude-code", "cc1", DRAFT, _environ(project), project)
    assert [row["kind"] for row in _rows()] == ["start", "start"]


def test_a_turn_start_for_an_unknown_session_writes_nothing(project):
    assert tokens.start_run("claude-code", "gone", None, _environ(project), project) is None
    assert not _log.path().exists()


def _in_session(root, **extra):
    return {**_environ(root), "CLAUDE_CODE_SESSION_ID": "cc1", **extra}


def _noted(fn, *args):
    seen = []
    with events.sink(seen.append):
        fn(*args)
    return [event["text"] for event in seen]


def test_a_run_start_writes_a_start_line_naming_the_draft(project):
    assert _noted(start_line, project / DRAFT, _in_session(project), project) == []
    (row,) = _rows()
    assert (row["kind"], row["draft"], row["skill"]) == ("start", "a.md", None)
    assert (row["harness"], row["session"], row["agent"], row["own"]) == (
        "claude-code",
        "cc1",
        None,
        None,
    )
    assert row["usage"]["output"] == 7


def test_no_start_line_outside_a_session(project):
    assert _noted(start_line, project / DRAFT, _environ(project), project) == []
    assert not _log.path().exists()


def test_no_start_line_in_a_webapp_agent_shell(project):
    scope = project / "chitragupta-webapp-x" / "scope-0123456789abcdef"
    scope.parent.mkdir()
    scope.write_text("read\n", encoding="utf-8")
    environ = _in_session(project, CHITRAGUPTA_WRITE_SCOPE_FILE=str(scope))
    assert _noted(start_line, project / DRAFT, environ, project) == []
    assert not _log.path().exists()


def test_a_start_whose_session_log_is_not_found_writes_nothing_quietly(project):
    environ = {**_in_session(project), "CLAUDE_CODE_SESSION_ID": "gone"}
    assert _noted(start_line, project / DRAFT, environ, project) == []
    assert not _log.path().exists()


def test_an_unreadable_session_log_is_a_note(project):
    transcript = project / "claude" / "projects" / "-x" / "cc1.jsonl"
    transcript.unlink()
    transcript.mkdir()
    (note,) = _noted(start_line, project / DRAFT, _in_session(project), project)
    assert note.startswith("[warning] no token start line for a.md")
    assert not _log.path().exists()


def test_an_unwritable_token_log_is_a_note(project):
    _log.path().mkdir(parents=True)
    (note,) = _noted(start_line, project / DRAFT, _in_session(project), project)
    assert note.startswith("[warning] no token start line for a.md")


def test_a_second_start_for_the_same_draft_is_not_written(project):
    for _ in range(2):
        start_line(project / DRAFT, _in_session(project), project)
    assert [row["kind"] for row in _rows()] == ["start"]


def test_a_start_after_that_drafts_mark_is_written(project):
    environ = _in_session(project)
    start_line(project / DRAFT, environ, project)
    tokens.mark_run("claude-code", "cc1", DRAFT, environ, project, 0)
    start_line(project / DRAFT, environ, project)
    assert [row["kind"] for row in _rows()] == ["start", "mark", "start"]


def test_a_start_for_another_draft_is_written(project):
    start_line(project / DRAFT, _in_session(project), project)
    start_line(project / "content/drafts/b.md", _in_session(project), project)
    assert [row["draft"] for row in _rows()] == ["a.md", "b.md"]


@pytest.mark.parametrize(
    "between, still_open",
    [
        ({"kind": "checkpoint"}, True),
        ({"kind": "mark", "session": "cc2"}, True),
        ({"kind": "mark", "harness": "codex"}, True),
        ({"kind": "mark", "agent": "sub"}, True),
        ({"kind": "mark"}, False),
    ],
)
def test_only_a_mark_by_the_same_caller_closes_its_start(project, between, still_open):
    start_line(project / DRAFT, _in_session(project), project)
    _log.append({"harness": "claude-code", "session": "cc1", "agent": None, **between})
    assert _log.open_start("claude-code", "cc1", None) == ("a.md" if still_open else None)
