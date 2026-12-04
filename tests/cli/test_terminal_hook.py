import io
import json
import sys
import threading
from pathlib import Path

import pytest

from chitragupta.cli import terminal_hook
from chitragupta.core import terminal_hook as core_hook
from chitragupta.core.policy import terminal

from tests.conftest import run_python

REPO = Path(__file__).resolve().parents[2]
PY = "python -m chitragupta"


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text("", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path))
    monkeypatch.delenv("CHITRAGUPTA_WRITE_SCOPE_FILE", raising=False)
    return tmp_path


def run(monkeypatch, capsys, harness, payload):
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(payload if isinstance(payload, str) else json.dumps(payload))
    )
    with pytest.raises(SystemExit) as stop:
        terminal_hook.main([harness])
    out = capsys.readouterr()
    return stop.value.code, out.out, out.err


def test_claude_bash_allow(project, monkeypatch, capsys):
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Bash", "tool_input": {"command": f"{PY}.draft retrieve search x"}},
    )
    assert code == 0
    decision = json.loads(out)["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse"
    assert decision["permissionDecision"] == "allow"


def test_claude_pass_prints_nothing(project, monkeypatch, capsys):
    monkeypatch.setattr(terminal, "answer", lambda *a: terminal.Answer("pass", ""))
    code, out, err = run(
        monkeypatch, capsys, "claude", {"tool_name": "Bash", "tool_input": {"command": "ls"}}
    )
    assert (code, out, err) == (0, "", "")


def test_claude_write_to_bib_denied(project, monkeypatch, capsys):
    path = str(project / "refs.bib")
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}},
    )
    assert code == 0
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_codex_apply_patch_passes(project, monkeypatch, capsys):
    patch = "*** Begin Patch\n*** Add File: notes.txt\n+hello\n*** End Patch\n"
    code, out, err = run(
        monkeypatch, capsys, "codex", {"tool_name": "apply_patch", "tool_input": {"command": patch}}
    )
    assert (code, out, err) == (0, "", "")


def test_codex_deny_prints_json_and_exits_two(project, monkeypatch, capsys):
    monkeypatch.setattr(terminal, "answer", lambda *a: terminal.Answer("deny", "no"))
    code, out, err = run(
        monkeypatch, capsys, "codex", {"tool_name": "Bash", "tool_input": {"command": "ls"}}
    )
    assert code == 2
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert err == "no\n"


def test_codex_refused_converter_is_a_deny(project, monkeypatch, capsys):
    code, out, _ = run(
        monkeypatch,
        capsys,
        "codex",
        {"tool_name": "apply_patch", "tool_input": {"command": "garbage"}},
    )
    assert code == 2
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_opencode_sign_off_denied(project, monkeypatch, capsys):
    code, out, _ = run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "bash", "args": {"command": f"{PY}.draft spec sign content/drafts/book"}},
    )
    assert code == 0
    assert json.loads(out)["deny"] is True


def test_opencode_allows(project, monkeypatch, capsys):
    code, out, _ = run(monkeypatch, capsys, "opencode", {"tool": "bash", "args": {"command": "ls"}})
    assert code == 0
    assert json.loads(out)["deny"] is False


@pytest.mark.parametrize("payload", ["not json", "{}"])
def test_malformed_payload_exits_two(project, monkeypatch, capsys, payload):
    code, out, err = run(monkeypatch, capsys, "claude", payload)
    assert code == 2
    assert out == ""
    assert "refused. Run chitragupta doctor." in err


def test_unknown_harness_exits_two(project, monkeypatch, capsys):
    code, _, err = run(monkeypatch, capsys, "nope", {})
    assert code == 2
    assert "ValueError" in err


def test_no_project_exits_two(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(core_hook.config, "discover_project_root", lambda: None)
    code, _, err = run(
        monkeypatch, capsys, "claude", {"tool_name": "Bash", "tool_input": {"command": "ls"}}
    )
    assert code == 2
    assert "RuntimeError" in err


def test_default_argv_is_sys_argv(project, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["hook", "claude"])
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})),
    )
    with pytest.raises(SystemExit) as stop:
        terminal_hook.main()
    assert stop.value.code == 0


def test_refuse_writes_and_exits(monkeypatch, capsys):
    codes = []
    monkeypatch.setattr(terminal_hook.os, "_exit", codes.append)
    terminal_hook.refuse("why")
    assert codes == [2]
    assert "(why)" in capsys.readouterr().err


def test_deadline_exits_two(project, monkeypatch, capsys):
    release = threading.Event()
    exits = []

    class Blocking:
        def read(self):
            release.wait(5)
            raise EOFError

    def fake_exit(code):
        exits.append(code)
        release.set()

    monkeypatch.setattr(terminal_hook, "DEADLINE", 0.01)
    monkeypatch.setattr(terminal_hook.os, "_exit", fake_exit)
    monkeypatch.setattr(sys, "stdin", Blocking())
    with pytest.raises(SystemExit):
        terminal_hook.main(["claude"])
    assert exits == [2]


def test_planted_package_in_cwd_is_ignored(tmp_path):
    (tmp_path / "config.toml").write_text("", encoding="utf-8")
    planted = tmp_path / "chitragupta"
    planted.mkdir()
    (planted / "__init__.py").write_text("raise SystemExit(99)\n", encoding="utf-8")
    payload = json.dumps(
        {
            "tool_name": "Write",
            "tool_input": {"file_path": str(tmp_path / "refs.bib"), "content": "x"},
        }
    )
    done = run_python(
        "-I",
        "-c",
        "import runpy, sys; sys.path.append(sys.argv.pop(1)); "
        "runpy.run_module('chitragupta.terminal_hook', run_name='__main__')",
        str(REPO),
        "claude",
        cwd=tmp_path,
        env={"PATH": "/usr/bin", "CHITRAGUPTA_PROJECT": str(tmp_path)},
        input=payload,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
