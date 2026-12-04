import io
import json
import runpy
import sys
import threading
from pathlib import Path

import pytest

from chitragupta.cli import terminal_hook
from chitragupta.core import terminal_hook as core_hook
from chitragupta.core.policy import opencode_calls, terminal

from tests.conftest import run_python

REPO = Path(__file__).resolve().parents[2]
PY = "python -m chitragupta"


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text("", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path))
    monkeypatch.delenv("CHITRAGUPTA_WRITE_SCOPE_FILE", raising=False)
    return tmp_path


def run(monkeypatch, capsys, harness, payload, *extra):
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(payload if isinstance(payload, str) else json.dumps(payload))
    )
    with pytest.raises(SystemExit) as stop:
        terminal_hook.main([harness, *extra])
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


def other_project(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "config.toml").write_text("", encoding="utf-8")
    return other


BASH = {"tool_name": "Bash", "tool_input": {"command": "ls"}}


def test_root_argument_names_the_project(project, tmp_path, monkeypatch, capsys):
    other = other_project(tmp_path)
    code, _, _ = run(monkeypatch, capsys, "claude", BASH, "--root", str(other))
    assert code == 0
    assert terminal_hook.os.environ["CHITRAGUPTA_PROJECT"] == str(other)


@pytest.mark.parametrize("bad", ["relative", "missing"])
def test_bad_root_refuses(project, tmp_path, monkeypatch, capsys, bad):
    named = "relative" if bad == "relative" else str(tmp_path / "none")
    code, out, err = run(monkeypatch, capsys, "claude", BASH, "--root", named)
    assert (code, out) == (2, "")
    assert "ValueError" in err


def test_root_without_marker_refuses(project, tmp_path, monkeypatch, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    code, _, _ = run(monkeypatch, capsys, "claude", BASH, "--root", str(empty))
    assert code == 2


def test_unknown_harness_with_root_refuses(project, monkeypatch, capsys):
    code, _, _ = run(monkeypatch, capsys, "nope", BASH, "--root", str(project))
    assert code == 2


def test_claude_project_dir_names_the_project(project, tmp_path, monkeypatch, capsys):
    other = other_project(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(other))
    run(monkeypatch, capsys, "claude", BASH)
    assert terminal_hook.os.environ["CHITRAGUPTA_PROJECT"] == str(other)


def test_claude_project_dir_is_ignored_by_the_others(project, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(other_project(tmp_path)))
    run(monkeypatch, capsys, "codex", BASH)
    assert terminal_hook.os.environ["CHITRAGUPTA_PROJECT"] == str(project)


def test_claude_project_dir_without_marker_falls_back(project, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path / "none"))
    run(monkeypatch, capsys, "claude", BASH)
    assert terminal_hook.os.environ["CHITRAGUPTA_PROJECT"] == str(project)


def test_broken_pipe_exits_two(project, monkeypatch, capsys):
    class Broken(io.StringIO):
        def write(self, text):
            raise BrokenPipeError

    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(BASH)))
    monkeypatch.setattr(core_hook, "decide", lambda *a: ("out", "", 0))
    monkeypatch.setattr(sys, "stdout", Broken())
    with pytest.raises(SystemExit) as stop:
        terminal_hook.main(["claude"])
    assert stop.value.code == 2


def test_opencode_glob_over_a_private_directory_is_denied(project, tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    code, out, _ = run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "glob", "args": {"pattern": "*", "path": str(home)}},
    )
    assert code == 0
    assert json.loads(out)["deny"] is True


def test_root_argument_end_to_end(tmp_path):
    root = other_project(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    payload = json.dumps(
        {
            "tool_name": "Write",
            "tool_input": {"file_path": str(root / "content" / "ledger.sqlite"), "content": "x"},
        }
    )
    done = run_python(
        "-I",
        "-c",
        "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
        "runpy.run_module('chitragupta.terminal_hook', run_name='__main__')",
        str(REPO),
        "claude",
        "--root",
        str(root),
        cwd=elsewhere,
        env={"PATH": "/usr/bin"},
        input=payload,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_import_failure_exits_two(tmp_path):
    done = run_python(
        "-I",
        "-c",
        "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
        "sys.modules['chitragupta.core.agent_layout'] = None; "
        "runpy.run_module('chitragupta.terminal_hook', run_name='__main__')",
        str(REPO),
        "claude",
        cwd=tmp_path,
        input="{}",
        check=False,
    )
    assert done.returncode == 2
    assert "refused. Run chitragupta doctor." in done.stderr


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
        "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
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


def test_shim_delegates_to_main(monkeypatch):
    called = []
    monkeypatch.setattr(terminal_hook, "main", lambda: called.append(1))
    runpy.run_module("chitragupta.terminal_hook", run_name="__main__")
    runpy.run_module("chitragupta.terminal_hook", run_name="chitragupta.terminal_hook")
    assert called == [1]


def test_extra_arguments_refuse(project, monkeypatch, capsys):
    code, _, err = run(monkeypatch, capsys, "claude", BASH, "--bogus", "x")
    assert code == 2
    assert "ValueError" in err


def test_write_into_the_in_tree_package_is_denied(project, monkeypatch, capsys):
    package = project / "chitragupta"
    package.mkdir()
    monkeypatch.setattr(core_hook, "package_dir", lambda: package)
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": str(package / "x.py"), "content": "x"}},
    )
    assert code == 0
    decision = json.loads(out)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert decision["permissionDecisionReason"] == core_hook.PACKAGE_WRITE


def test_relative_write_into_the_in_tree_package_is_denied(project, monkeypatch, capsys):
    package = project / "chitragupta"
    package.mkdir()
    monkeypatch.setattr(core_hook, "package_dir", lambda: package)
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": "chitragupta/x.py", "content": "x"}},
    )
    assert json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] == (
        core_hook.PACKAGE_WRITE
    )


def test_write_beside_the_in_tree_package_is_not_the_package_rule(project, monkeypatch, capsys):
    package = project / "chitragupta"
    package.mkdir()
    monkeypatch.setattr(core_hook, "package_dir", lambda: package)
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": str(project / "n.txt"), "content": "x"}},
    )
    assert core_hook.PACKAGE_WRITE not in out


def test_installed_package_outside_the_root_is_a_no_op(project, tmp_path, monkeypatch, capsys):
    outside = tmp_path.parent / "site-packages" / "chitragupta"
    monkeypatch.setattr(core_hook, "package_dir", lambda: outside)
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": str(outside / "x.py"), "content": "x"}},
    )
    assert core_hook.PACKAGE_WRITE not in out


def test_tilde_spelled_write_into_the_package_is_denied(project, monkeypatch, capsys):
    package = project / "chitragupta"
    package.mkdir()
    monkeypatch.setenv("HOME", str(project.parent))
    monkeypatch.setattr(core_hook, "package_dir", lambda: package)
    spelled = f"~/{project.name}/chitragupta/x.py"
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": spelled, "content": "x"}},
    )
    assert json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] == (
        core_hook.PACKAGE_WRITE
    )


def test_upper_cased_component_into_the_package_is_denied(project, monkeypatch, capsys):
    package = project / "chitragupta"
    package.mkdir()
    monkeypatch.setattr(core_hook, "package_dir", lambda: package)
    code, out, _ = run(
        monkeypatch,
        capsys,
        "claude",
        {
            "tool_name": "Write",
            "tool_input": {
                "file_path": str(package).replace("chitragupta", "CHITRAGUPTA") + "/x.py",
                "content": "x",
            },
        },
    )
    assert json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] == (
        core_hook.PACKAGE_WRITE
    )


def webapp_session(tmp_path, monkeypatch):
    folder = tmp_path / "chitragupta-webapp-a1b2c3"
    folder.mkdir()
    file = folder / "scope-0123456789abcdef"
    file.write_text("read\n", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_WRITE_SCOPE_FILE", str(file))


TASK = {"tool": "task", "args": {"description": "x", "prompt": "y", "subagent_type": "general"}}


def test_opencode_task_passes_in_the_terminal(project, monkeypatch, capsys):
    code, out, _ = run(monkeypatch, capsys, "opencode", TASK)
    assert code == 0
    assert json.loads(out) == {"deny": False, "message": ""}


def test_opencode_task_is_refused_in_a_webapp_session(project, tmp_path, monkeypatch, capsys):
    webapp_session(tmp_path, monkeypatch)
    code, out, _ = run(monkeypatch, capsys, "opencode", TASK)
    assert code == 0
    assert json.loads(out) == {"deny": True, "message": opencode_calls.NO_SUBAGENT}


SKILL = {"tool": "skill", "args": {"name": "customize-opencode"}}
PATCH = {"tool": "apply_patch", "args": {"patchText": "garbage"}}


@pytest.mark.parametrize(
    ("payload", "webapp_wording"),
    [(SKILL, opencode_calls.OWN_SKILL), (PATCH, opencode_calls.UNREADABLE_PATCH)],
)
def test_opencode_refusals_have_terminal_wording(
    project, tmp_path, monkeypatch, capsys, payload, webapp_wording
):
    _, out, _ = run(monkeypatch, capsys, "opencode", payload)
    answer = json.loads(out)
    assert answer["deny"] is True
    assert answer["message"] == core_hook.TERMINAL_REFUSALS[webapp_wording]
    assert "webapp" not in answer["message"]
    webapp_session(tmp_path, monkeypatch)
    _, out, _ = run(monkeypatch, capsys, "opencode", payload)
    assert json.loads(out)["message"] == webapp_wording


def test_opencode_private_search_has_terminal_wording(project, tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    _, out, _ = run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "glob", "args": {"pattern": "*", "path": str(home)}},
    )
    message = json.loads(out)["message"]
    assert message == core_hook.TERMINAL_REFUSALS[opencode_calls.SEARCH_REACHES]
    assert "webapp" not in message


def test_every_terminal_refusal_avoids_the_webapp():
    assert all("webapp" not in text for text in core_hook.TERMINAL_REFUSALS.values())
