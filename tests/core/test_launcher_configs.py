import json
from pathlib import Path

import pytest

from chitragupta.core import launcher_configs


def write(root, rel, program):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    hooks = {"PostToolUse": [{"hooks": [{"type": "command", "command": f"{program} x.py"}]}]}
    path.write_text(json.dumps({"hooks": hooks}), encoding="utf-8")


def test_only_configs_that_exist_are_read(tmp_path):
    write(tmp_path, ".codex/hooks.json", "python")
    assert launcher_configs.present(tmp_path) == [tmp_path / ".codex" / "hooks.json"]


def test_both_configs_are_read_in_order(tmp_path):
    write(tmp_path, ".codex/hooks.json", "python")
    write(tmp_path, ".claude/settings.json", "python")
    assert [p.parent.name for p in launcher_configs.present(tmp_path)] == [".claude", ".codex"]


def test_a_dead_codex_launcher_is_named_with_its_config(tmp_path):
    write(tmp_path, ".codex/hooks.json", "no-such-interpreter-812")
    faults = launcher_configs.faults(tmp_path)
    assert len(faults) == 1
    assert faults[0].startswith(".codex/hooks.json: ")
    assert "no-such-interpreter-812" in faults[0]


def test_the_same_fault_twice_is_reported_once(tmp_path, monkeypatch):
    write(tmp_path, ".codex/hooks.json", "python")
    monkeypatch.setattr(launcher_configs.hook_launchers, "faults", lambda path: ["a", "a"])
    assert launcher_configs.faults(tmp_path) == [".codex/hooks.json: a"]


def test_no_configs_means_no_faults(tmp_path):
    assert launcher_configs.faults(tmp_path) == []


def test_no_config_means_no_harness(tmp_path):
    assert launcher_configs.harnesses(tmp_path) == []


def test_each_present_config_names_its_harness_in_order(tmp_path):
    write(tmp_path, ".codex/hooks.json", "python")
    assert launcher_configs.harnesses(tmp_path) == ["codex"]
    write(tmp_path, ".claude/settings.json", "python")
    assert launcher_configs.harnesses(tmp_path) == ["claude", "codex"]


def test_the_configs_are_the_harnesses_configs():
    assert launcher_configs.CONFIGS == tuple(launcher_configs.HARNESSES.values())


def test_the_opencode_plugin_names_opencode_after_the_hook_harnesses(tmp_path):
    plugin = tmp_path / launcher_configs.OPENCODE_PLUGIN
    plugin.parent.mkdir(parents=True)
    plugin.write_text("// p", encoding="utf-8")
    assert launcher_configs.harnesses(tmp_path) == ["opencode"]
    write(tmp_path, ".claude/settings.json", "python")
    assert launcher_configs.harnesses(tmp_path) == ["claude", "opencode"]


def test_a_bare_opencode_directory_names_no_harness(tmp_path):
    (tmp_path / ".opencode" / "plugins").mkdir(parents=True)
    (tmp_path / ".opencode" / "opencode.json").write_text("{}", encoding="utf-8")
    assert launcher_configs.harnesses(tmp_path) == []


def test_a_directory_at_the_plugins_path_names_no_harness(tmp_path):
    (tmp_path / launcher_configs.OPENCODE_PLUGIN).mkdir(parents=True)
    assert launcher_configs.harnesses(tmp_path) == []


def test_the_opencode_plugin_is_not_a_hooks_config(tmp_path):
    assert launcher_configs.OPENCODE_PLUGIN not in launcher_configs.CONFIGS
    plugin = tmp_path / launcher_configs.OPENCODE_PLUGIN
    plugin.parent.mkdir(parents=True)
    plugin.write_text("// p", encoding="utf-8")
    assert launcher_configs.present(tmp_path) == []


def _gated(root, rel, event="PostToolUse", shape="args"):
    hook = {"type": "command", "command": "python"}
    if shape == "args":
        hook["args"] = ["${CLAUDE_PROJECT_DIR}/.claude/hooks/citation_gate_hook.py"]
    else:
        hook["command"] = "python -P -c \"run('citation_gate_hook.py')\""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"hooks": {event: [{"hooks": [hook]}]}}), encoding="utf-8")


def test_a_config_with_no_gate_entry_is_named(tmp_path):
    write(tmp_path, ".claude/settings.json", "python")
    write(tmp_path, ".codex/hooks.json", "python")
    assert launcher_configs.ungated(tmp_path) == [".claude/settings.json", ".codex/hooks.json"]


def test_a_gate_entry_in_either_form_is_found(tmp_path):
    _gated(tmp_path, ".claude/settings.json")
    _gated(tmp_path, ".codex/hooks.json", shape="line")
    assert launcher_configs.ungated(tmp_path) == []


def test_a_gate_entry_under_another_event_does_not_gate_a_write(tmp_path):
    _gated(tmp_path, ".claude/settings.json", event="SessionStart")
    assert launcher_configs.ungated(tmp_path) == [".claude/settings.json"]


def test_the_real_configs_are_gated():
    root = Path(__file__).resolve().parents[2]
    assert launcher_configs.ungated(root) == []


@pytest.mark.parametrize(
    "text", ["{not json", "[]", '{"hooks": []}', '{"hooks": {"PostToolUse": 3}}']
)
def test_a_config_of_the_wrong_shape_has_no_gate_entry(tmp_path, text):
    path = tmp_path / ".claude" / "settings.json"
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    assert launcher_configs.ungated(tmp_path) == [".claude/settings.json"]


def test_no_configs_means_none_ungated(tmp_path):
    assert launcher_configs.ungated(tmp_path) == []
