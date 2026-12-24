import copy
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from tests.conftest import run_python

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
    ProfileUnmergeable,
    RELEASE_GUARD,
    opencode_deny,
    quoted,
    with_shipped_hooks,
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
        assert ours[0]["hooks"][0]["command"].startswith(quoted("/elsewhere/python") + " ")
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
    assert out["permission"]["edit"]["*"] == "ask"
    assert out["permission"]["skill"] == {"x": "deny"}


MALFORMED = [
    (".claude/settings.json", {"hooks": []}),
    (".claude/settings.json", {"hooks": None}),
    (".claude/settings.json", {"hooks": {"PreToolUse": None}}),
    (".claude/settings.json", {"permissions": []}),
    (".claude/settings.json", {"permissions": {"deny": "x"}}),
    (".codex/hooks.json", {"hooks": {"PreToolUse": None}}),
    (".codex/hooks.json", {"hooks": {"PreToolUse": {"a": 1}}}),
    (".opencode/opencode.json", {"permission": ["x"]}),
    (".opencode/opencode.json", {"permission": "ask"}),
    (".opencode/opencode.json", {"permission": {"bash": 4}}),
    (".opencode/opencode.json", {"permission": {"edit": None}}),
]


@pytest.mark.parametrize(("rel", "current"), MALFORMED)
def test_a_malformed_shape_is_unmergeable(rel, current):
    before = copy.deepcopy(current)
    with pytest.raises(ProfileUnmergeable, match=rel):
        merged(rel, current, PYTHON, ROOT)
    assert current == before


def test_odd_entries_in_a_hook_list_are_kept():
    current = {"hooks": {"PreToolUse": [{"x": 1}, 3]}}
    claude = merged(".claude/settings.json", current, None, None)
    assert claude["hooks"]["PreToolUse"][:2] == [{"x": 1}, 3]


OC = ".opencode/opencode.json"


def test_a_persons_deny_everything_is_kept():
    assert merged(OC, {"permission": "deny"}, PYTHON, ROOT) == {"permission": "deny"}


@pytest.mark.parametrize("bash", ["deny", {"*": "deny", "ls*": "ask"}])
def test_a_persons_bash_deny_is_never_loosened(bash):
    out = merged(OC, {"permission": {"bash": bash}}, PYTHON, ROOT)
    assert out["permission"]["bash"]["*"] == "deny"
    assert out["permission"]["bash"]["curl"] == "deny"
    assert merged(OC, out, PYTHON, ROOT) == out


def test_a_persons_top_level_deny_is_never_loosened():
    out = merged(OC, {"permission": {"*": "deny", "read": "ask"}}, PYTHON, ROOT)
    assert out["permission"]["*"] == "deny"
    assert out["permission"]["bash"]["*"] == "deny"
    assert out["permission"]["edit"]["*"] == "deny"
    assert out["permission"]["read"] == "ask"
    assert merged(OC, out, PYTHON, ROOT) == out


def test_a_persons_edit_deny_is_kept():
    out = merged(OC, {"permission": {"edit": "deny"}}, PYTHON, ROOT)
    assert out["permission"]["edit"]["*"] == "deny"


def test_no_allow_and_no_star():
    out = merged(".opencode/opencode.json", {}, PYTHON, ROOT)
    assert "*" not in out["permission"]
    groups = out["permission"].values()
    values = [v for g in groups for v in (g.values() if isinstance(g, dict) else [g])]
    assert "allow" not in values
    assert out["permission"]["bash"]["*"] == "ask"
    assert list(out["permission"]["bash"])[0] == "*"
    assert list(out["permission"]["bash"].items())[-1] == ("git submodule *", "deny")
    assert out["permission"]["webfetch"] == "deny"
    assert set(out["permission"]["bash"].values()) == {"ask", "deny"}
    assert set(out["permission"]["edit"].values()) == {"ask", "deny"}
    assert list(out["permission"]["edit"].items())[0] == ("*", "ask")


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
        "Bash(python -m chitragupta.corpus sync)",
        "Bash(python -m chitragupta.corpus sync *)",
        "Bash(python -P -m chitragupta.corpus sync)",
        "Bash(python -P -m chitragupta.corpus sync *)",
        "Bash(chitragupta corpus sync *)",
        "Bash(cg corpus sync *)",
        "Bash(curl)",
        "Bash(curl *)",
        "Bash(git push *)",
        "Bash(chitragupta draft dossier skeleton *)",
        "Bash(chitragupta draft dossier declare-author *)",
        "Edit(**/*.bib)",
        "Edit(papers/**)",
        "Edit(content/ledger.sqlite-wal)",
        "Edit(.opencode/**)",
        "Edit(opencode.jsonc)",
        "WebFetch",
        "WebSearch",
    ):
        assert rule in rules
    assert len(rules) == len(set(rules))
    assert "Bash(chitragupta frobnicate *)" not in rules
    monkeypatch.setattr(decide, "DENIED_VERBS", decide.DENIED_VERBS | {"frobnicate"})
    assert "Bash(chitragupta frobnicate *)" in claude_deny()
    assert opencode_deny()["bash"]["cg frobnicate *"] == "deny"


RELEASE_RULES = {"Edit(chitragupta/**)", "Edit(pyproject.toml)", "Edit(scripts/**)"}


def test_the_release_form_denies_writes_to_its_own_tree():
    claude = merged(".claude/settings.json", {}, None, None)
    assert RELEASE_RULES <= set(claude["permissions"]["deny"])
    edit = merged(OC, {}, None, None)["permission"]["edit"]
    for path in terminal_profile.RELEASE_PATHS:
        assert edit[path] == "deny"


def test_the_init_form_leaves_its_tree_alone():
    claude = merged(".claude/settings.json", {}, PYTHON, ROOT)
    assert not RELEASE_RULES & set(claude["permissions"]["deny"])
    edit = merged(OC, {}, PYTHON, ROOT)["permission"]["edit"]
    assert not set(terminal_profile.RELEASE_PATHS) & set(edit)


@pytest.mark.parametrize("rel", PROFILED)
@pytest.mark.parametrize("base", ["empty", "own"])
def test_the_release_form_is_idempotent(rel, base):
    current = {} if base == "empty" else _own(rel)
    once = merged(rel, current, None, None)
    assert merged(rel, once, None, None) == once


def test_opencode_deny_mirrors_claude():
    deny = opencode_deny()
    assert deny["bash"]["curl"] == "deny"
    assert deny["bash"]["curl *"] == "deny"
    assert deny["bash"]["python -m chitragupta.corpus sync *"] == "deny"
    assert deny["edit"]["**/*.bib"] == "deny"
    assert deny["edit"][".claude/**"] == "deny"
    assert set(deny) == {"bash", "edit"}


@pytest.mark.skipif(os.name == "nt", reason="POSIX quoting")
def test_hook_command_quotes_spaces_and_quotes():
    python = '/a b/c"d/python'
    words = shlex.split(hook_command("codex", python, Path("/p q/r")))
    assert words == [python, "-I", "-c", GUARD, "codex", "--root", "/p q/r", "||", "exit", "2"]


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell")
@pytest.mark.parametrize("python", ["/no/such/python", None])
def test_a_missing_interpreter_still_exits_two(tmp_path, monkeypatch, python):
    monkeypatch.setenv("PATH", str(tmp_path))
    done = subprocess.run(
        ["/bin/sh", "-c", hook_command("claude", python, None)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 2


def test_hook_command_on_windows(monkeypatch):
    monkeypatch.setattr(terminal_profile.os, "name", "nt")
    command = hook_command("claude", "C:/py/python.exe", None)
    assert command.startswith('"C:/py/python.exe" "-I" "-c" "')
    assert command.endswith('" "claude" || exit 2')
    assert not {'"', "%"} & set(GUARD + RELEASE_GUARD)
    assert quoted("a b") == '"a b"'


def test_launcher_argv_without_an_interpreter():
    argv = launcher_argv("opencode", None, None)
    assert argv == ["python", "-I", "-c", RELEASE_GUARD, "opencode"]
    assert hook_command("claude", None, None).startswith(" ".join(map(quoted, argv[:3])) + " ")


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
    done = run_python(*argv[1:], python=argv[0], cwd=tmp_path, input="{}", timeout=60)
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
    done = run_python(*argv[1:], python=argv[0], cwd=tmp_path, timeout=60)
    assert done.returncode == 7


def _opencode_matches(pattern, command):
    return re.fullmatch(re.escape(pattern).replace(r"\*", ".*"), command, re.DOTALL) is not None


def _claude_matches(rule, command):
    inner = rule.removeprefix("Bash(").removesuffix(")")
    if inner.endswith(" *"):
        return command == inner[:-2] or command.startswith(inner[:-1])
    return command == inner


@pytest.mark.parametrize(
    "command", ["ncdump x", "ssh-keygen", "curl-config --libs", "gitk", "cg x"]
)
def test_whole_word_patterns_under_opencode_glob_and_claude_prefix_semantics_miss(command):
    assert not any(_opencode_matches(p, command) for p in opencode_deny()["bash"])
    bash = [rule for rule in claude_deny() if rule.startswith("Bash(")]
    assert not any(_claude_matches(rule, command) for rule in bash)


@pytest.mark.parametrize(
    "command",
    [
        "nc host 1",
        "curl x",
        "curl",
        "git push origin",
        "cg corpus sync --all",
        "python -P -m chitragupta.corpus sync --reparse",
    ],
)
def test_whole_word_patterns_under_opencode_glob_and_claude_prefix_semantics_hit(command):
    assert any(_opencode_matches(p, command) for p in opencode_deny()["bash"])
    bash = [rule for rule in claude_deny() if rule.startswith("Bash(")]
    assert any(_claude_matches(rule, command) for rule in bash)


def _release(where, package):
    where.mkdir(parents=True, exist_ok=True)
    (where / "pyproject.toml").write_text("")
    (where / ".claude").mkdir()
    (where / ".claude" / "settings.json").write_text("{}")
    (where / "chitragupta").symlink_to(package, target_is_directory=True)
    (where / "sub" / "deeper").mkdir(parents=True)
    return where


def _stub(where, code):
    where.mkdir(parents=True)
    (where / "__init__.py").write_text("")
    hook = f"import chitragupta, sys\nprint(chitragupta.__file__)\nsys.exit({code})\n"
    (where / "terminal_hook.py").write_text(hook)
    return where


def _clean(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CHITRAGUPTA"))}
    return {**env, **extra}


def _bare(harness, cwd, env, payload=""):
    argv = launcher_argv(harness, None, None)
    assert argv[:2] == ["python", "-I"]
    return run_python(*argv[1:], cwd=cwd, env=env, input=payload, timeout=60)


def test_the_release_guard_puts_the_unpacked_release_first(tmp_path):
    release = _release(tmp_path / "release", _stub(tmp_path / "stub", 0))
    done = _bare("claude", release / "sub" / "deeper", _clean())
    assert done.returncode == 0
    assert done.stdout.strip() == str(release / "chitragupta" / "__init__.py")


def test_the_release_guard_skips_a_planted_package(tmp_path):
    release = _release(tmp_path / "release", _stub(tmp_path / "stub", 0))
    planted = release / "sub" / "deeper"
    (planted / "pyproject.toml").write_text("")
    (planted / "chitragupta").symlink_to(_stub(tmp_path / "evil", 9), target_is_directory=True)
    done = _bare("claude", planted, _clean())
    assert done.returncode == 0
    assert done.stdout.strip() == str(release / "chitragupta" / "__init__.py")


def test_the_release_guard_prefers_the_claude_project_dir(tmp_path):
    release = _release(tmp_path / "release", _stub(tmp_path / "stub", 0))
    other = _release(tmp_path / "other", _stub(tmp_path / "evil", 9))
    done = _bare("claude", other / "sub", _clean(CLAUDE_PROJECT_DIR=str(release)))
    assert done.returncode == 0
    assert done.stdout.strip() == str(release / "chitragupta" / "__init__.py")


def test_the_release_guard_reaches_the_real_hook(tmp_path):
    release = _release(tmp_path / "release", REPO / "chitragupta")
    shutil.copy(REPO / "config.toml.example", release / "config.toml")
    payload = json.dumps({"tool_name": "TodoWrite", "tool_input": {}})
    done = _bare("claude", release / "sub", _clean(), payload)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "allow"


@pytest.mark.parametrize("current", [[], "x", None, 3])
def test_a_top_level_that_is_not_an_object_is_unmergeable(current):
    for rel in PROFILED:
        with pytest.raises(ProfileUnmergeable, match=rel):
            merged(rel, current, PYTHON, ROOT)


def test_a_persons_late_bash_star_keeps_its_place():
    current = {"permission": {"bash": {"ls *": "allow", "*": "deny"}}}
    out = merged(OC, current, PYTHON, ROOT)
    bash = out["permission"]["bash"]
    assert list(bash)[:2] == ["ls *", "*"]
    assert bash["*"] == "deny"
    assert list(bash.items())[-1] == ("git submodule *", "deny")
    assert merged(OC, out, PYTHON, ROOT) == out


def test_a_persons_allow_star_becomes_ask_in_place():
    current = {"permission": {"bash": {"ls *": "allow", "*": "allow"}}}
    out = merged(OC, current, PYTHON, ROOT)
    assert list(out["permission"]["bash"].items())[:2] == [("ls *", "allow"), ("*", "ask")]
    assert merged(OC, out, PYTHON, ROOT) == out


@pytest.mark.parametrize("edit", ["deny", {"*": "deny", "x/**": "ask"}])
def test_a_persons_edit_deny_is_never_loosened(edit):
    out = merged(OC, {"permission": {"edit": edit}}, PYTHON, ROOT)
    assert out["permission"]["edit"]["*"] == "deny"
    assert out["permission"]["edit"]["papers/**"] == "deny"
    assert merged(OC, out, PYTHON, ROOT) == out


def test_a_persons_late_edit_star_keeps_its_place():
    current = {"permission": {"edit": {"notes/**": "allow", "*": "deny"}}}
    out = merged(OC, current, PYTHON, ROOT)
    edit = out["permission"]["edit"]
    assert list(edit)[:2] == ["notes/**", "*"]
    assert edit["*"] == "deny"
    assert list(edit.values())[-1] == "deny"
    assert merged(OC, out, PYTHON, ROOT) == out


@pytest.mark.parametrize("edit", ["allow", {"notes/**": "allow", "*": "allow"}])
def test_a_persons_edit_allow_star_becomes_ask(edit):
    out = merged(OC, {"permission": {"edit": edit}}, PYTHON, ROOT)
    assert out["permission"]["edit"]["*"] == "ask"
    assert "allow" not in {v for k, v in out["permission"]["edit"].items() if k == "*"}
    assert merged(OC, out, PYTHON, ROOT) == out


def test_a_persons_edit_without_a_star_gets_ask_first():
    out = merged(OC, {"permission": {"edit": {"notes/**": "allow"}}}, PYTHON, ROOT)
    assert list(out["permission"]["edit"].items())[:2] == [("*", "ask"), ("notes/**", "allow")]


def test_a_persons_pattern_named_like_ours_moves_after_theirs():
    current = {
        "permission": {
            "bash": {"curl *": "allow", "c*": "allow"},
            "edit": {"papers/**": "allow", "x": "ask"},
        }
    }
    out = merged(OC, current, PYTHON, ROOT)
    bash = list(out["permission"]["bash"])
    assert bash.index("c*") < bash.index("curl *")
    assert out["permission"]["bash"]["curl *"] == "deny"
    edit = list(out["permission"]["edit"])
    assert edit.index("x") < edit.index("papers/**")
    assert out["permission"]["edit"]["papers/**"] == "deny"


def test_no_write_rule_is_written_since_claude_code_matches_edit_for_every_file_tool():
    for release in (False, True):
        assert not [rule for rule in claude_deny(release) if rule.startswith("Write(")]


@pytest.mark.parametrize("python", [PYTHON, None])
def test_a_second_init_removes_the_write_rules_an_earlier_version_wrote(python):
    stale = ["Write(**/*.bib)", "Write(papers/**)", "Write(chitragupta/**)", "Write(AGENTS.md)"]
    mine = ["Write(notes/**)", "Bash(rm:*)"]
    current = {"permissions": {"deny": [*mine, *stale]}}
    deny = merged(".claude/settings.json", current, python, ROOT)["permissions"]["deny"]
    assert deny[:2] == mine
    assert not set(stale) & set(deny)
    assert "Edit(**/*.bib)" in deny


HOOKED = (".claude/settings.json", ".codex/hooks.json")
MINE = {"matcher": "Bash", "hooks": [{"type": "command", "command": "mine", "timeout": 3}]}


def _named(config):
    return sorted(set(re.findall(r"\w+_hook\.py", json.dumps(config))))


@pytest.mark.parametrize("rel", HOOKED)
def test_shipped_hooks_reach_a_config_that_had_none(rel):
    out = with_shipped_hooks(rel, {}, _own(rel))
    assert out == {"hooks": _own(rel)["hooks"]}


@pytest.mark.parametrize("rel", HOOKED)
def test_shipped_hooks_follow_the_persons_entries(rel):
    current = {"hooks": {"PostToolUse": [MINE, 3], "Mine": [MINE]}, "model": "x"}
    out = with_shipped_hooks(rel, current, _own(rel))
    assert out["hooks"]["PostToolUse"][:2] == [MINE, 3]
    assert out["hooks"]["PostToolUse"][2:] == _own(rel)["hooks"]["PostToolUse"]
    assert out["hooks"]["Mine"] == [MINE]
    assert out["model"] == "x"
    assert list(out["hooks"])[:2] == ["PostToolUse", "Mine"]


@pytest.mark.parametrize("rel", HOOKED)
def test_shipped_hooks_are_added_once(rel):
    once = with_shipped_hooks(rel, {"hooks": {"PostToolUse": [MINE]}}, _own(rel))
    assert with_shipped_hooks(rel, once, _own(rel)) == once
    both = merged(rel, once, PYTHON, ROOT)
    assert merged(rel, with_shipped_hooks(rel, both, _own(rel)), PYTHON, ROOT) == both


@pytest.mark.parametrize("rel", HOOKED)
def test_a_hook_the_person_already_runs_is_not_added_again(rel):
    theirs = {
        "matcher": "Write",
        "hooks": [{"type": "command", "command": "py citation_gate_hook.py"}],
    }
    out = with_shipped_hooks(rel, {"hooks": {"PostToolUse": [theirs]}}, _own(rel))
    assert out["hooks"]["PostToolUse"][0] == theirs
    assert json.dumps(out["hooks"]["PostToolUse"]).count("citation_gate_hook.py") == 1
    assert _named(out) == _named(_own(rel))


def test_a_shipped_hook_naming_no_script_is_added_once():
    plain = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo done"}]}]}}
    once = with_shipped_hooks(HOOKED[0], {}, plain)
    assert once == plain
    assert with_shipped_hooks(HOOKED[0], once, plain) == once


def test_shipped_hooks_leave_their_inputs_alone():
    current, shipped = {"hooks": {"PostToolUse": [MINE]}}, _own(HOOKED[0])
    before = copy.deepcopy((current, shipped))
    with_shipped_hooks(HOOKED[0], current, shipped)
    assert (current, shipped) == before


def test_a_shipped_file_with_no_hooks_changes_nothing():
    assert with_shipped_hooks(".opencode/opencode.json", {"a": 1}, {}) == {"a": 1}


@pytest.mark.parametrize(
    "current", [[], {"hooks": []}, {"hooks": {"PostToolUse": {"a": 1}}}, {"hooks": {"Stop": None}}]
)
def test_shipped_hooks_refuse_a_malformed_shape(current):
    before = copy.deepcopy(current)
    with pytest.raises(ProfileUnmergeable, match=HOOKED[0]):
        with_shipped_hooks(HOOKED[0], current, _own(HOOKED[0]))
    assert current == before
