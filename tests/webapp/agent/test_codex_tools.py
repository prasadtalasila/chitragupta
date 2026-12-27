import json
from pathlib import Path

import pytest

from chitragupta.webapp.agent import _codex_checks as checks

CODEX = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "codex_app_server"
ASKING = {"exec_command", "apply_patch"}
KNOWN = ASKING | {"write_stdin", "request_user_input", "tool_search"}
SUBAGENT_TOOLS = {
    "multi_agent_v1": {"spawn_agent", "close_agent", "resume_agent", "wait_agent", "send_input"}
}


def _note(name, key):
    for line in (CODEX / name).read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record["dir"] == "note" and key in record["msg"]:
            return record["msg"][key]
    raise AssertionError(f"{name} has no {key} note")


def _config(name):
    for line in (CODEX / name).read_text(encoding="utf-8").splitlines():
        result = json.loads(line)["msg"].get("result") or {}
        if "config" in result:
            return result["config"]
    raise AssertionError(f"{name} has no config/read answer")


def test_only_known_tools_are_offered_under_the_webapps_config():
    offered = set(_note("tools_offered.jsonl", "tools_offered"))
    assert offered <= KNOWN
    assert ASKING <= offered


def test_tool_search_reveals_only_the_subagent_tools():
    found = _note("tools_offered.jsonl", "tool_search_found")
    revealed = {}
    for namespaces in found.values():
        for namespace, tools in namespaces:
            revealed.setdefault(namespace, set()).update(tools)
    assert revealed == SUBAGENT_TOOLS


def test_the_transcript_ran_under_the_fixed_keys():
    config = _config("tools_offered.jsonl")
    assert config["features"]["goals"] is False
    assert config["features"]["multi_agent_v2"] is False
    assert config["features"]["remote_plugin"] is False
    assert config["approval_policy"] is None and config["approvals_reviewer"] == "user"


def test_every_command_asked_under_the_webapps_config():
    for name in ("known_safe.jsonl", "known_safe_code_mode.jsonl"):
        commands = _note(name, "commands")
        assert commands and all(asked for _, asked, _status in commands), name


def test_codex_reports_every_fixed_key_as_the_home_writes_it():
    assert checks.mismatches(_config("terminal_off.jsonl")) == []


def test_a_feature_not_reported_is_unreported_and_not_a_mismatch():
    config = _config("terminal_off.jsonl")
    del config["features"]["goals"]
    assert checks.unreported(config) == ["features.goals"]
    assert checks.mismatches(config) == []


def test_no_features_table_leaves_every_feature_unreported():
    config = _config("terminal_off.jsonl")
    del config["features"]
    assert len(checks.unreported(config)) == len(checks.codex_home.FIXED["features"])
    assert checks.mismatches(config) == []


def test_a_features_value_that_is_not_a_table_is_a_mismatch():
    config = _config("terminal_off.jsonl")
    config["features"] = "off"
    assert checks.unreported(config) == []
    assert "features.goals is null, not false" in checks.mismatches(config)


def test_a_missing_key_outside_features_is_a_mismatch_not_unreported():
    config = _config("terminal_off.jsonl")
    del config["web_search"]
    assert checks.unreported(config) == []
    assert checks.mismatches(config) == ['web_search is null, not "disabled"']


def _lines(name):
    return [json.loads(line) for line in (CODEX / name).read_text(encoding="utf-8").splitlines()]


def _configs(name):
    found = []
    for line in (CODEX / name).read_text(encoding="utf-8").splitlines():
        result = json.loads(line)["msg"].get("result") or {}
        found += [result["config"]] if "config" in result else []
    return found


def _asked(name):
    text = (CODEX / name).read_text(encoding="utf-8")
    return "item/commandExecution/requestApproval" in text


def test_an_undecided_project_is_trusted_by_codex_at_its_first_thread():
    before, after = _configs("project_layer_auto_trust.jsonl")
    assert checks.mismatches(before) == []
    assert checks.mismatches(after)[0].startswith("mcp_servers is ")
    assert not _asked("project_layer_auto_trust.jsonl")


def test_only_an_untrusted_projects_rules_ask():
    assert _asked("project_layer_untrusted.jsonl")
    assert not _asked("project_layer_trusted.jsonl")


def test_a_trusted_projects_mcp_server_is_a_mismatch():
    (found,) = checks.mismatches(_config("project_layer_trusted.jsonl"))
    assert found.startswith('mcp_servers is {"projfake": ') and found.endswith(", not {}")


def test_an_untrusted_projects_layer_sets_no_key():
    assert checks.mismatches(_config("project_layer_untrusted.jsonl")) == []


@pytest.mark.parametrize(
    "key, value, want",
    [
        ("mcp_servers", {"x": {"command": "x"}}, "{}"),
        ("profiles", {"p": {}}, "{}"),
        ("profile", "p", "null"),
        ("approval_policy", "never", "null"),
    ],
)
def test_an_mcp_server_a_profile_or_a_policy_is_a_mismatch(key, value, want):
    config = _config("terminal_off.jsonl")
    config[key] = value
    assert checks.mismatches(config) == [f"{key} is {json.dumps(value)}, not {want}"]


@pytest.mark.parametrize("key", ["mcp_servers", "profiles", "profile", "approval_policy"])
def test_a_key_that_must_be_empty_and_is_not_reported_is_a_mismatch(key):
    config = _config("terminal_off.jsonl")
    del config[key]
    assert checks.mismatches(config) == [f"{key} is not reported"]


def _ruled(directory, name="allow.rules"):
    rules = directory / ".codex" / "rules"
    rules.mkdir(parents=True, exist_ok=True)
    (rules / name).write_text('prefix_rule(pattern=["touch"], decision="allow")\n')
    return rules


def test_command_rules_in_the_root_are_found_without_a_repository(tmp_path):
    root = tmp_path / "project"
    rules = _ruled(root)
    _ruled(tmp_path)
    assert checks.rules(root) == [rules.resolve()]


def test_command_rules_from_the_repository_root_down_are_found(tmp_path):
    repository = tmp_path / "repository"
    root = repository / "a" / "project"
    root.mkdir(parents=True)
    (repository / ".git").write_text("gitdir: elsewhere\n")
    found = [_ruled(repository), _ruled(repository / "a", "other")]
    _ruled(tmp_path)
    assert checks.rules(root) == [path.resolve() for path in reversed(found)]


def test_an_empty_rules_directory_or_a_rules_file_is_not_found(tmp_path):
    (tmp_path / "a" / ".codex" / "rules").mkdir(parents=True)
    (tmp_path / "b" / ".codex").mkdir(parents=True)
    (tmp_path / "b" / ".codex" / "rules").write_text("")
    assert checks.rules(tmp_path / "a") == checks.rules(tmp_path / "b") == []


def test_a_rules_directory_that_cannot_be_read_is_found(tmp_path, monkeypatch):
    rules = _ruled(tmp_path).resolve()

    def unreadable(self):
        raise PermissionError(self)

    monkeypatch.setattr(Path, "iterdir", unreadable)
    assert checks.rules(tmp_path) == [rules]


def _read(name):
    for line in (CODEX / name).read_text(encoding="utf-8").splitlines():
        result = json.loads(line)["msg"].get("result") or {}
        if "config" in result:
            return result
    raise AssertionError(f"{name} has no config/read answer")


def _home(read):
    origin = next(iter(read["origins"].values()))
    return Path(origin["name"]["file"]).parent


def test_every_key_of_the_webapps_own_config_comes_from_its_home():
    read = _read("terminal_off.jsonl")
    assert checks.foreign(read, _home(read)) == []


def test_keys_a_trusted_projects_config_sets_are_foreign():
    read = _read("project_layer_keys.jsonl")
    found = checks.foreign(read, _home(read))
    assert found == [
        "sandbox_mode comes from /project/.codex",
        "shell_environment_policy.set.CHITRAGUPTA_WRITE_SCOPE_FILE comes from /project/.codex",
    ]
    read = _read("project_layer_trusted.jsonl")
    assert checks.foreign(read, _home(read))[0].startswith("mcp_servers.projfake.")


def test_a_key_from_another_file_or_an_unnamed_layer_is_foreign(tmp_path):
    origins = {
        "a": {"name": {"type": "user", "file": str(tmp_path / "config.toml")}},
        "b": {"name": {"type": "user", "file": str(tmp_path / "other" / "config.toml")}},
        "c": {"name": {"type": "system", "file": "/etc/codex/config.toml"}},
        "d": {"name": {"type": "sessionFlags"}},
        "e": {},
    }
    found = checks.foreign({"origins": origins}, tmp_path)
    assert found == [
        f"b comes from {tmp_path / 'other' / 'config.toml'}",
        "c comes from /etc/codex/config.toml",
        "d comes from the sessionFlags layer",
        "e comes from the None layer",
    ]


@pytest.mark.parametrize("origins", [None, [], "x"])
def test_unreported_origins_are_refused(origins, tmp_path):
    assert checks.foreign({"origins": origins}, tmp_path) == [
        "config/read did not report where its keys come from"
    ]


def test_codex_types_into_an_allowed_terminal_unasked_and_opens_none_under_the_webapps_home():
    said = [line["msg"] for line in _lines("terminal_stdin.jsonl")]
    asked = [msg["params"]["command"] for msg in said if "requestApproval" in msg.get("method", "")]
    assert asked == ["/bin/zsh -lc 'cat > got.txt'"]
    assert said[-1]["file"] == "unasked\n"
    refused = _lines("terminal_off.jsonl")[-1]["msg"]
    assert refused["file"] is False
    assert refused["outputs"][0].startswith("TTY execution is disabled by config")
