import copy
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from chitragupta.core import terminal_profile
from chitragupta.core.policy import decide
from chitragupta.core.terminal_profile import (
    GUARD,
    PROFILED,
    claude_deny,
    extra_files,
    hook_command,
    launcher_argv,
    merged,
    opencode_deny,
)

REPO = Path(__file__).resolve().parents[2]
PYTHON = "/opt/py/bin/python3"
ROOT = Path("/home/someone/project")


def _own(rel):
    return json.loads((REPO / rel).read_text(encoding="utf-8"))


def _ours(entries):
    return [
        entry
        for entry in entries
        if any("chitragupta.terminal_hook" in hook["command"] for hook in entry["hooks"])
    ]


@pytest.mark.parametrize("rel", PROFILED)
@pytest.mark.parametrize("base", ["empty", "own"])
def test_merged_is_idempotent(rel, base):
    current = {} if base == "empty" else _own(rel)
    once = merged(rel, current, PYTHON, ROOT)
    assert merged(rel, once, PYTHON, ROOT) == once


@pytest.mark.parametrize("rel", PROFILED)
def test_merged_leaves_its_input_alone(rel):
    current = _own(rel)
    before = copy.deepcopy(current)
    merged(rel, current, PYTHON, ROOT)
    assert current == before


def test_merged_rejects_an_unprofiled_file():
    with pytest.raises(ValueError):
        merged("config.toml", {}, PYTHON, ROOT)


def test_a_moved_interpreter_replaces_our_entry():
    for rel, event in (
        (".claude/settings.json", "PreToolUse"),
        (".codex/hooks.json", "PreToolUse"),
    ):
        first = merged(rel, {}, PYTHON, ROOT)
        moved = merged(rel, first, "/elsewhere/python", ROOT)
        ours = _ours(moved["hooks"][event])
        assert len(ours) == 1
        assert ours[0]["hooks"][0]["command"].startswith("/elsewhere/python ")
    first = merged(".opencode/opencode.json", {}, PYTHON, ROOT)
    assert merged(".opencode/opencode.json", first, "/elsewhere/python", ROOT) == first


def test_merged_keeps_the_persons_keys():
    user_hook = {"matcher": "Bash", "hooks": [{"type": "command", "command": "mine", "timeout": 3}]}
    claude = {
        "hooks": {"PreToolUse": [user_hook]},
        "permissions": {"allow": ["Bash(ls:*)"], "deny": ["Bash(rm:*)"]},
        "model": "x",
    }
    out = merged(".claude/settings.json", claude, PYTHON, ROOT)
    assert out["hooks"]["PreToolUse"][0] == user_hook
    assert out["permissions"]["allow"] == ["Bash(ls:*)"]
    assert out["permissions"]["deny"][0] == "Bash(rm:*)"
    assert out["model"] == "x"
    codex = {"hooks": {"PreToolUse": [user_hook], "PostToolUse": [user_hook]}}
    out = merged(".codex/hooks.json", codex, PYTHON, ROOT)
    assert out["hooks"]["PreToolUse"][0] == user_hook
    assert out["hooks"]["PostToolUse"] == [user_hook]
    opencode = {"permission": {"bash": {"ls*": "allow"}, "edit": "allow", "skill": {"x": "deny"}}}
    out = merged(".opencode/opencode.json", opencode, PYTHON, ROOT)
    assert out["permission"]["bash"]["ls*"] == "allow"
    assert out["permission"]["edit"]["*"] == "allow"
    assert out["permission"]["skill"] == {"x": "deny"}


def test_merged_tolerates_odd_shapes():
    claude = merged(".claude/settings.json", {"hooks": {"PreToolUse": [{"x": 1}, 3]}}, None, None)
    assert claude["hooks"]["PreToolUse"][:2] == [{"x": 1}, 3]
    opencode = merged(".opencode/opencode.json", {"permission": "ask", "$schema": "s"}, None, None)
    assert opencode["permission"]["*"] == "ask"
    assert opencode["permission"]["bash"]["*"] == "ask"
    assert opencode["$schema"] == "s"
    weird = merged(".opencode/opencode.json", {"permission": {"bash": 4}}, None, None)
    assert weird["permission"]["bash"]["*"] == "ask"


def test_no_allow_and_no_star():
    out = merged(".opencode/opencode.json", {}, PYTHON, ROOT)
    assert "*" not in out["permission"]
    groups = out["permission"].values()
    values = [v for g in groups for v in (g.values() if isinstance(g, dict) else [g])]
    assert "allow" not in values
    assert out["permission"]["bash"]["*"] == "ask"
    assert list(out["permission"]["bash"])[0] == "*"
    assert out["permission"]["webfetch"] == "deny"
    assert set(out["permission"]["bash"].values()) == {"ask", "deny"}
    assert set(out["permission"]["edit"].values()) == {"deny"}


def test_the_hook_entries():
    claude = merged(".claude/settings.json", {}, PYTHON, ROOT)
    (entry,) = claude["hooks"]["PreToolUse"]
    assert entry["matcher"] == "*"
    assert entry["hooks"] == [
        {"type": "command", "command": hook_command("claude", PYTHON, ROOT), "timeout": 10}
    ]
    assert claude["permissions"]["deny"] == claude_deny()
    codex = merged(".codex/hooks.json", {}, PYTHON, ROOT)
    (entry,) = codex["hooks"]["PreToolUse"]
    assert entry["matcher"] == "Bash|apply_patch|Edit|Write"
    assert entry["hooks"][0]["command"] == hook_command("codex", PYTHON, ROOT)
    assert entry["hooks"][0]["timeout"] == 10
    assert "permissions" not in codex


def test_deny_rules_come_from_the_data(monkeypatch):
    rules = claude_deny()
    for rule in (
        "Bash(python -m chitragupta.corpus sync:*)",
        "Bash(chitragupta corpus sync:*)",
        "Bash(cg corpus sync:*)",
        "Bash(curl:*)",
        "Bash(git push:*)",
        "Bash(chitragupta draft dossier skeleton:*)",
        "Edit(**/*.bib)",
        "Write(**/*.bib)",
        "Edit(papers/**)",
        "Edit(content/ledger.sqlite-wal)",
        "Write(.opencode/**)",
        "Edit(opencode.jsonc)",
        "WebFetch",
        "WebSearch",
    ):
        assert rule in rules
    assert len(rules) == len(set(rules))
    assert "Bash(chitragupta frobnicate:*)" not in rules
    monkeypatch.setattr(decide, "DENIED_VERBS", decide.DENIED_VERBS | {"frobnicate"})
    assert "Bash(chitragupta frobnicate:*)" in claude_deny()
    assert opencode_deny()["bash"]["cg frobnicate*"] == "deny"


def test_opencode_deny_mirrors_claude():
    deny = opencode_deny()
    assert deny["bash"]["curl*"] == "deny"
    assert deny["bash"]["python -m chitragupta.corpus sync*"] == "deny"
    assert deny["edit"]["**/*.bib"] == "deny"
    assert deny["edit"][".claude/**"] == "deny"
    assert set(deny) == {"bash", "edit"}


@pytest.mark.skipif(os.name == "nt", reason="POSIX quoting")
def test_hook_command_quotes_spaces_and_quotes():
    python = '/a b/c"d/python'
    words = shlex.split(hook_command("codex", python, Path("/p q/r")))
    assert words == [python, "-I", "-c", GUARD, "codex", "--root", "/p q/r"]


def test_hook_command_on_windows(monkeypatch):
    monkeypatch.setattr(terminal_profile.os, "name", "nt")
    command = hook_command("claude", "C:/py/python.exe", None)
    assert command.startswith('"C:/py/python.exe" "-I" "-c" "')
    assert command.endswith('" "claude"')
    assert '"' not in GUARD


def test_launcher_argv_without_an_interpreter():
    assert launcher_argv("opencode", None, None) == ["python", "-I", "-c", GUARD, "opencode"]
    assert hook_command("claude", None, None).startswith("python -I -c ")


def test_extra_files():
    files = extra_files(PYTHON, ROOT)
    plugin = REPO / "chitragupta" / "core" / "terminal_plugin.js"
    assert files[".opencode/plugins/chitragupta-policy.js"] == plugin.read_bytes()
    policy = json.loads(files[".opencode/chitragupta/policy.json"])
    assert policy == {"argv": launcher_argv("opencode", PYTHON, ROOT)}
    assert set(files) == {
        ".opencode/plugins/chitragupta-policy.js",
        ".opencode/chitragupta/policy.json",
    }


def test_guard_refuses_when_chitragupta_cannot_import(tmp_path):
    argv = launcher_argv("claude", sys.executable, None)
    argv[3] = "import sys; sys.modules['chitragupta'] = None\n" + argv[3]
    done = subprocess.run(
        argv, cwd=tmp_path, input="{}", capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 2
    assert "chitragupta: the terminal policy hook failed (" in done.stderr
    assert "Error); refused. Run chitragupta doctor." in done.stderr


def test_guard_passes_a_system_exit_through(tmp_path):
    argv = launcher_argv("claude", sys.executable, None)
    stub = tmp_path / "stub"
    (stub / "chitragupta").mkdir(parents=True)
    (stub / "chitragupta" / "__init__.py").write_text("")
    hook = "import sys\nsys.exit(int(sys.argv[1] == 'claude') + 6)\n"
    (stub / "chitragupta" / "terminal_hook.py").write_text(hook)
    argv[3] = f"import sys; sys.path.insert(0, {str(stub)!r})\n" + argv[3]
    done = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert done.returncode == 7
