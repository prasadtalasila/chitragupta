import json
import sys
import threading

import pytest

from chitragupta.cli import terminal_hook
from chitragupta.core import security_log
from chitragupta.core import terminal_hook as core_hook
from chitragupta.core.terminal_profile import merged, quoted

from tests.cli.test_terminal_hook import project, run, webapp_session  # noqa: F401
from tests.kits.hook_input import typed

BASH = {
    "tool_name": "Bash",
    "tool_input": {"command": "cmp content/a.md content/b.md; echo cmp-exit $?"},
    "tool_use_id": "toolu_01",
    "session_id": "s-1",
}


def _events(root):
    log = security_log.path(root)
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_a_terminal_decision_is_logged_with_its_reason(project, monkeypatch, capsys):  # noqa: F811
    code, out, _ = run(monkeypatch, capsys, "claude", BASH)
    assert code == 0
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"
    [event] = _events(project)
    assert event["event"] == "decision"
    assert (event["id"], event["session"], event["harness"]) == ("toolu_01", "s-1", "claude")
    assert (event["surface"], event["mode"], event["scope"], event["cwd"]) == (
        "terminal",
        "strict",
        "terminal",
        ".",
    )
    assert event["call"] == {
        "tool": "Bash",
        "line": BASH["tool_input"]["command"],
        "truncated": False,
    }
    assert (event["verdict"], event["reason"]) == ("deny", "expansion")
    assert "`$?`" in event["message"]
    assert isinstance(event["ms"], int)


def test_an_opencode_call_is_logged_with_its_call_and_session(project, monkeypatch, capsys):  # noqa: F811
    payload = {"tool": "read", "args": {"filePath": "content/a.md"}, "call": "c1", "session": "s2"}
    run(monkeypatch, capsys, "opencode", payload)
    [event] = _events(project)
    assert (event["id"], event["session"], event["harness"]) == ("c1", "s2", "opencode")
    assert event["call"]["tool"] == "read"


def test_inside_a_webapp_session_the_hook_logs_nothing(project, tmp_path, monkeypatch, capsys):  # noqa: F811
    webapp_session(tmp_path, monkeypatch)
    run(monkeypatch, capsys, "claude", BASH)
    assert _events(project) == []


def test_ran_logs_the_call_and_exits_zero(project, monkeypatch, capsys):  # noqa: F811
    code, out, err = run(monkeypatch, capsys, "ran", BASH, "claude")
    assert (code, out, err) == (0, "", "")
    [event] = _events(project)
    assert (event["event"], event["id"], event["session"]) == ("ran", "toolu_01", "s-1")


def test_ran_exits_zero_on_a_bad_payload(project, monkeypatch, capsys):  # noqa: F811
    assert run(monkeypatch, capsys, "ran", "not json", "claude")[0] == 0
    assert _events(project) == []


def test_a_crash_is_logged_with_its_traceback(project, monkeypatch, capsys):  # noqa: F811
    def broken(*args):
        raise TimeoutError("slow disk")

    monkeypatch.setattr(core_hook, "decide", broken)
    code, _, err = run(monkeypatch, capsys, "claude", BASH)
    assert code == 2
    assert "(TimeoutError)" in err
    [event] = _events(project)
    assert (event["event"], event["harness"], event["error"]) == (
        "hook_failed",
        "claude",
        "TimeoutError",
    )
    assert "slow disk" in event["traceback"]


def test_the_deadline_is_logged_with_where_the_hook_waited(project, monkeypatch, capsys):  # noqa: F811
    release = threading.Event()

    class Blocking:
        def read(self):
            release.wait(5)
            raise EOFError

        @property
        def buffer(self):
            return self

    monkeypatch.setattr(terminal_hook, "DEADLINE", 0.01)
    monkeypatch.setattr(terminal_hook.os, "_exit", lambda code: release.set())
    monkeypatch.setattr(sys, "stdin", Blocking())
    with pytest.raises(SystemExit):
        terminal_hook.main(["claude"])
    failed = [e for e in _events(project) if e["error"] == "it reached its deadline"]
    assert len(failed) == 1
    assert "read" in failed[0]["traceback"]


def test_claude_settings_run_the_ran_form_after_each_tool():
    out = merged(".claude/settings.json", {}, "/venv/python", None)
    [entry] = out["hooks"]["PostToolUse"]
    ran = f" {quoted('ran')} {quoted('claude')} "
    assert ran in entry["hooks"][0]["command"]
    assert f" {quoted('ran')} " not in out["hooks"]["PreToolUse"][0]["hooks"][0]["command"]


def test_the_ran_entry_is_replaced_not_duplicated_on_a_second_init():
    first = merged(".claude/settings.json", {}, "/venv/python", None)
    again = merged(".claude/settings.json", first, "/venv/python", None)
    assert len(again["hooks"]["PostToolUse"]) == 1


def test_codex_and_opencode_get_no_ran_entry():
    assert "PostToolUse" not in merged(".codex/hooks.json", {}, "/venv/python", None)["hooks"]


def test_stdin_is_read_once_by_ran(project, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(sys, "stdin", typed(json.dumps(BASH)))
    with pytest.raises(SystemExit) as stop:
        terminal_hook.main(["ran", "claude"])
    assert stop.value.code == 0


def test_a_stalled_log_never_holds_the_deadlines_exit(monkeypatch, capsys):
    exits = []
    stall = threading.Event()
    monkeypatch.setattr(terminal_hook, "LOG_WAIT", 0.05)
    monkeypatch.setattr(terminal_hook, "log_failure", lambda *a: stall.wait(5))
    monkeypatch.setattr(terminal_hook.os, "_exit", exits.append)
    terminal_hook.refuse("it reached its deadline", "claude", 0.0)
    stall.set()
    assert exits == [2]
    assert "(it reached its deadline)" in capsys.readouterr().err


def test_a_log_failure_on_the_failure_path_is_swallowed(project, monkeypatch):  # noqa: F811
    def broken(*args):
        raise RuntimeError("no log")

    monkeypatch.setattr(security_log, "write", broken)
    terminal_hook.log_failure("claude", "TimeoutError", "trace", 0.0)


def test_ran_with_a_root_argument_logs_into_that_project(project, monkeypatch, capsys):  # noqa: F811
    monkeypatch.delenv("CHITRAGUPTA_PROJECT")
    assert run(monkeypatch, capsys, "ran", BASH, "claude", "--root", str(project))[0] == 0
    assert [e["event"] for e in _events(project)] == ["ran"]


def test_ran_inside_a_webapp_session_logs_nothing(project, tmp_path, monkeypatch, capsys):  # noqa: F811
    webapp_session(tmp_path, monkeypatch)
    assert run(monkeypatch, capsys, "ran", BASH, "claude")[0] == 0
    assert _events(project) == []


def test_an_error_building_the_log_event_leaves_the_verdict(project, monkeypatch, capsys):  # noqa: F811
    def broken(*args):
        raise ValueError("bad payload")

    monkeypatch.setattr(core_hook, "_logged", broken)
    code, out, _ = run(monkeypatch, capsys, "claude", BASH)
    assert code == 0
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"
