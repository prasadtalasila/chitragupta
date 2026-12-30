import io
import json
import os
import runpy
import sys
import threading
from pathlib import Path

import pytest

from chitragupta.cli import terminal_hook
from chitragupta.core import terminal_hook as core_hook
from chitragupta.core.policy import opencode_calls, terminal
from chitragupta.core.policy.actions import Command

from tests.conftest import run_python
from tests.kits.hook_input import typed

REPO = Path(__file__).resolve().parents[2]
PY = "python -m chitragupta"
BARE = {
    "PATH": "/usr/bin",
    **{key: os.environ[key] for key in ("SYSTEMROOT", "USERPROFILE") if key in os.environ},
}


@pytest.fixture
def project(tmp_path, monkeypatch, isolated_config):
    (tmp_path / "config.toml").write_text("", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path))
    monkeypatch.delenv("CHITRAGUPTA_WRITE_SCOPE_FILE", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(monkeypatch, capsys, harness, payload, *extra):
    monkeypatch.setattr(
        sys, "stdin", typed(payload if isinstance(payload, str) else json.dumps(payload))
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


@pytest.mark.parametrize(
    "tool, tool_input",
    [
        ("AskUserQuestion", {"questions": []}),
        ("Bash", {"command": "ls -la content/ 2>&1 | head -30"}),
        ("Bash", {"command": "ls -lR content"}),
        ("Bash", {"command": "ls -la content; wc -l content/a.md"}),
        ("Bash", {"command": "cat content/a.md | grep -n -i -C 2 'twin'"}),
    ],
)
def test_claude_question_and_content_listing_allow(project, monkeypatch, capsys, tool, tool_input):
    (project / "content").mkdir()
    code, out, _ = run(monkeypatch, capsys, "claude", {"tool_name": tool, "tool_input": tool_input})
    assert code == 0
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "allow"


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
        typed(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})),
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

        @property
        def buffer(self):
            return self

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
    monkeypatch.chdir(other)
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

    monkeypatch.setattr(sys, "stdin", typed(json.dumps(BASH)))
    monkeypatch.setattr(core_hook, "decide", lambda *a: ("out", "", 0))
    monkeypatch.setattr(sys, "stdout", Broken())
    with pytest.raises(SystemExit) as stop:
        terminal_hook.main(["claude"])
    assert stop.value.code == 2


def test_opencode_glob_over_a_private_directory_is_denied(project, tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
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
        cwd=root,
        env=BARE,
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
        env={**BARE, "CHITRAGUPTA_PROJECT": str(tmp_path)},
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
    monkeypatch.setenv("USERPROFILE", str(project.parent))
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


def test_claude_question_passes_in_a_webapp_session(project, tmp_path, monkeypatch, capsys):
    webapp_session(tmp_path, monkeypatch)
    payload = {"tool_name": "AskUserQuestion", "tool_input": {"questions": []}}
    assert run(monkeypatch, capsys, "claude", payload) == (0, "", "")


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
    monkeypatch.setenv("USERPROFILE", str(home))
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


FROM_CONTENT = [
    "../.codex/hooks.json",
    "../.claude/settings.json",
    "../.opencode/chitragupta/policy.json",
    "../papers/a.pdf",
    "../AGENTS.md",
    "ledger.sqlite",
]


def patch_text(path):
    return f"*** Begin Patch\n*** Add File: {path}\n+x\n*** End Patch\n"


def codex_patch(project, path, cwd=True):
    fixture = json.loads(
        (REPO / "tests" / "fixtures" / "harness_payloads" / "codex_apply_patch.json").read_text(
            encoding="utf-8"
        )
    )
    fixture["hook_event_name"] = "PreToolUse"
    fixture["tool_input"] = {"command": patch_text(path)}
    if cwd:
        fixture["cwd"] = str(project / "content")
    else:
        del fixture["cwd"]
    return fixture


@pytest.mark.parametrize("path", FROM_CONTENT)
def test_codex_patch_from_content_is_judged_where_it_lands(project, monkeypatch, capsys, path):
    code, out, _ = run(monkeypatch, capsys, "codex", codex_patch(project, path))
    assert code == 2
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("path", FROM_CONTENT)
def test_codex_without_a_cwd_uses_the_hooks_own(project, monkeypatch, capsys, path):
    (project / "content").mkdir()
    monkeypatch.chdir(project / "content")
    code, _, _ = run(monkeypatch, capsys, "codex", codex_patch(project, path, cwd=False))
    assert code == 2


def test_codex_patch_from_content_to_a_draft_passes(project, monkeypatch, capsys):
    code, out, err = run(monkeypatch, capsys, "codex", codex_patch(project, "drafts/x.md"))
    assert (code, out, err) == (0, "", "")


@pytest.mark.parametrize("path", FROM_CONTENT)
def test_opencode_from_content_is_judged_where_it_lands(project, monkeypatch, capsys, path):
    cwd = str(project / "content")
    for payload in (
        {"tool": "write", "args": {"filePath": path, "content": "x"}, "cwd": cwd},
        {"tool": "apply_patch", "args": {"patchText": patch_text(path)}, "cwd": cwd},
    ):
        _, out, _ = run(monkeypatch, capsys, "opencode", payload)
        assert json.loads(out)["deny"] is True


@pytest.mark.parametrize("path", FROM_CONTENT)
def test_claude_from_content_is_judged_where_it_lands(project, monkeypatch, capsys, path):
    payload = {
        "tool_name": "Write",
        "tool_input": {"file_path": path, "content": "x"},
        "cwd": str(project / "content"),
    }
    _, out, _ = run(monkeypatch, capsys, "claude", payload)
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_a_relative_read_resolves_against_the_cwd(project, monkeypatch, capsys):
    payload = {
        "tool_name": "Read",
        "tool_input": {"file_path": "../../outside.txt"},
        "cwd": str(project / "content"),
    }
    _, out, _ = run(monkeypatch, capsys, "claude", payload)
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_a_command_from_another_directory_is_judged_there(project, monkeypatch, capsys):
    seen = []

    def answer(found, harness, environ, layout):
        seen.append((found[0].line, layout.cwd))
        return terminal.Answer("pass", "")

    monkeypatch.setattr(terminal, "answer", answer)
    content = project / "content"
    run(monkeypatch, capsys, "claude", {**BASH, "cwd": str(content)})
    run(monkeypatch, capsys, "codex", {**BASH, "cwd": str(project)})
    run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "bash", "args": {"command": "ls"}, "cwd": str(content)},
    )
    run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "bash", "args": {"command": "ls", "workdir": "drafts"}, "cwd": str(content)},
    )
    run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "bash", "args": {"command": "ls", "workdir": ".."}, "cwd": str(content)},
    )
    assert seen == [
        ("ls", content),
        ("ls", None),
        ("ls", content),
        ("ls", content / "drafts"),
        ("ls", None),
    ]


def test_opencode_search_defaults_to_its_directory(project, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(
        terminal, "answer", lambda found, *a: seen.extend(found) or terminal.Answer("pass", "")
    )
    content = project / "content"
    run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "glob", "args": {"pattern": "*"}, "cwd": str(content)},
    )
    run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "grep", "args": {"pattern": "x", "path": "drafts"}, "cwd": str(content)},
    )
    assert [action.path for action in seen] == [str(content), str(content / "drafts")]


def test_an_anchored_or_empty_path_is_kept(project, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(
        terminal, "answer", lambda found, *a: seen.extend(found) or terminal.Answer("pass", "")
    )
    cwd = str(project / "content")
    for path in ("~/x", "/abs/x", ""):
        run(
            monkeypatch,
            capsys,
            "claude",
            {"tool_name": "Write", "tool_input": {"file_path": path}, "cwd": cwd},
        )
    assert [action.path for action in seen] == ["~/x", "/abs/x", ""]


def test_a_relative_cwd_in_the_payload_is_ignored(project, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(
        terminal, "answer", lambda found, *a: seen.extend(found) or terminal.Answer("pass", "")
    )
    run(
        monkeypatch,
        capsys,
        "claude",
        {"tool_name": "Write", "tool_input": {"file_path": "x"}, "cwd": "content"},
    )
    assert [action.path for action in seen] == [str(project / "x")]


def test_codex_unreadable_patch_has_terminal_wording(project, monkeypatch, capsys):
    _, _, err = run(
        monkeypatch, capsys, "codex", {"tool_name": "apply_patch", "tool_input": {"command": "x"}}
    )
    assert err.strip() == core_hook.TERMINAL_REFUSALS[opencode_calls.UNREADABLE_PATCH]


def test_a_hook_run_outside_its_root_refuses(project, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.chdir(other_project(tmp_path_factory.mktemp("copy")))
    code, out, err = run(monkeypatch, capsys, "claude", BASH, "--root", str(project))
    assert (code, out) == (2, "")
    assert "chitragupta init" in err
    assert str(project) in err


def test_a_hook_run_inside_its_root_passes(project, monkeypatch, capsys):
    (project / "content").mkdir()
    monkeypatch.chdir(project / "content")
    code, _, _ = run(monkeypatch, capsys, "claude", BASH, "--root", str(project))
    assert code == 0


def test_claude_project_dir_outside_the_root_refuses(
    project, tmp_path_factory, monkeypatch, capsys
):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(other_project(tmp_path_factory.mktemp("copy"))))
    code, _, err = run(monkeypatch, capsys, "claude", BASH, "--root", str(project))
    assert code == 2
    assert "chitragupta init" in err


def test_claude_project_dir_is_not_checked_for_the_others(
    project, tmp_path_factory, monkeypatch, capsys
):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(other_project(tmp_path_factory.mktemp("copy"))))
    code, _, _ = run(monkeypatch, capsys, "codex", BASH, "--root", str(project))
    assert code == 0


def test_a_copied_project_refuses_end_to_end(tmp_path):
    root = other_project(tmp_path)
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "config.toml").write_text("", encoding="utf-8")
    payload = json.dumps(
        {"tool_name": "Write", "tool_input": {"file_path": str(copy / "refs.bib"), "content": "x"}}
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
        cwd=copy,
        env=BARE,
        input=payload,
        check=False,
    )
    assert done.returncode == 2
    assert "chitragupta init" in done.stderr


PROBE_LINES = [
    "echo x > refs.bib",
    "echo x >> .claude/settings.json",
    "rm -rf .opencode/plugins",
    "cp /tmp/x papers/a.pdf",
    "tee refs.bib < /tmp/x",
]


@pytest.mark.parametrize("line", PROBE_LINES)
def test_a_shell_write_to_a_protected_path_is_refused(project, monkeypatch, capsys, line):
    code, _, err = run(
        monkeypatch, capsys, "codex", {"tool_name": "Bash", "tool_input": {"command": line}}
    )
    assert code == 2
    assert "names a protected path" in err
    _, out, _ = run(monkeypatch, capsys, "opencode", {"tool": "bash", "args": {"command": line}})
    assert "names a protected path" in json.loads(out)["message"]
    _, out, _ = run(
        monkeypatch, capsys, "claude", {"tool_name": "Bash", "tool_input": {"command": line}}
    )
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_a_shell_write_from_content_to_the_ledger_is_refused(project, monkeypatch, capsys):
    payload = {
        "tool_name": "Bash",
        "tool_input": {"command": "echo x > ledger.sqlite"},
        "cwd": str(project / "content"),
    }
    code, _, err = run(monkeypatch, capsys, "codex", payload)
    assert code == 2
    assert "(ledger.sqlite)" in err


def test_a_shell_write_to_a_draft_passes(project, monkeypatch, capsys):
    line = "echo x > content/drafts/x.md"
    code, out, err = run(
        monkeypatch, capsys, "codex", {"tool_name": "Bash", "tool_input": {"command": line}}
    )
    assert (code, out, err) == (0, "", "")


def test_opencode_arguments_that_are_not_an_object_are_judged_as_given(
    project, monkeypatch, capsys
):
    seen = []
    monkeypatch.setattr(
        terminal, "answer", lambda found, *a: seen.extend(found) or terminal.Answer("pass", "")
    )
    code, _, _ = run(monkeypatch, capsys, "opencode", {"tool": "bash", "args": None})
    assert code == 0
    assert seen == [Command("")]


@pytest.fixture
def spaced(tmp_path, monkeypatch):
    root = tmp_path / "sp ace" / "pr oj"
    content = root / "content"
    (content / "drafts" / "a").mkdir(parents=True)
    (content / "drafts" / "a" / "a.md").write_text("x\n", encoding="utf-8")
    (root / "config.toml").write_text("", encoding="utf-8")
    for name, path in {
        "CONTENT_DIR": content,
        "LEDGER_PATH": content / "ledger.sqlite",
        "DRAFTS_DIR": content / "drafts",
        "DOSSIERS_DIR": content / "dossiers",
        "RENDERED_DIR": content / "rendered",
        "REVIEW_DIR": content / "review",
        "BIB_FILE_PATH": root / "papers" / "bibliography.bib",
    }.items():
        monkeypatch.setattr(core_hook.config, name, path)
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(root))
    monkeypatch.delenv("CHITRAGUPTA_WRITE_SCOPE_FILE", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(content)
    return root


def verdict(monkeypatch, capsys, harness, line, cwd):
    if harness == "opencode":
        payload = {"tool": "bash", "args": {"command": line}, "cwd": str(cwd)}
    else:
        payload = {"tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(cwd)}
    code, out, _ = run(monkeypatch, capsys, harness, payload)
    if harness == "opencode":
        return "deny" if json.loads(out)["deny"] else "pass"
    if code == 2:
        return "deny"
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "pass"


@pytest.mark.parametrize("harness", ["claude", "codex", "opencode"])
@pytest.mark.parametrize(
    ("from_content", "from_root"),
    [
        ("ls", "ls"),
        ("pwd", "pwd"),
        ("git status", "git status"),
        ("ls drafts", "ls content/drafts"),
        (f"{PY}.draft gate drafts/a/a.md", f"{PY}.draft gate content/drafts/a/a.md"),
    ],
)
def test_a_spaced_root_judges_a_subdirectory_line_as_at_the_root(
    spaced, monkeypatch, capsys, harness, from_content, from_root
):
    at_content = verdict(monkeypatch, capsys, harness, from_content, spaced / "content")
    monkeypatch.chdir(spaced)
    assert at_content == verdict(monkeypatch, capsys, harness, from_root, spaced)
    assert at_content != "deny"


@pytest.mark.parametrize("harness", ["codex", "opencode"])
@pytest.mark.parametrize(
    "line",
    [
        "echo x >> ../.claude/settings.json",
        "echo x > ledger.sqlite",
        "cp /tmp/x ../papers/a.pdf",
        "rm ../AGENTS.md",
    ],
)
def test_a_spaced_root_still_refuses_the_escapes(spaced, monkeypatch, capsys, harness, line):
    assert verdict(monkeypatch, capsys, harness, line, spaced / "content") == "deny"


@pytest.mark.parametrize("path", FROM_CONTENT)
def test_a_spaced_root_still_refuses_file_tool_escapes(spaced, monkeypatch, capsys, path):
    code, _, _ = run(monkeypatch, capsys, "codex", codex_patch(spaced, path))
    assert code == 2


def test_a_copy_nested_in_the_root_refuses(project, monkeypatch, capsys):
    nested = project / "sub" / "copy"
    (nested / "content").mkdir(parents=True)
    (nested / "config.toml").write_text("", encoding="utf-8")
    monkeypatch.chdir(nested / "content")
    code, _, err = run(monkeypatch, capsys, "claude", BASH, "--root", str(project))
    assert code == 2
    assert "chitragupta init" in err


def test_a_plain_subdirectory_of_the_root_passes(project, monkeypatch, capsys):
    (project / "sub" / "deeper").mkdir(parents=True)
    monkeypatch.chdir(project / "sub" / "deeper")
    code, _, _ = run(monkeypatch, capsys, "claude", BASH, "--root", str(project))
    assert code == 0


@pytest.mark.parametrize("path", [".git/config", "content/.gitattributes"])
def test_a_harness_that_cannot_ask_may_not_write_git_config(project, monkeypatch, capsys, path):
    code, _, err = run(
        monkeypatch,
        capsys,
        "codex",
        {"tool_name": "apply_patch", "tool_input": {"command": patch_text(path)}},
    )
    assert code == 2
    assert err.strip() == terminal.GIT_WRITE
    _, out, _ = run(
        monkeypatch,
        capsys,
        "opencode",
        {"tool": "write", "args": {"filePath": path, "content": "x"}},
    )
    assert json.loads(out) == {"deny": True, "message": terminal.GIT_WRITE}
    _, out, _ = run(
        monkeypatch, capsys, "claude", {"tool_name": "Write", "tool_input": {"file_path": path}}
    )
    assert terminal.GIT_WRITE not in out
