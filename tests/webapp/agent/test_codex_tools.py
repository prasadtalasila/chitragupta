import json
from pathlib import Path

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
    assert checks.mismatches(_config("extras_off.jsonl")) == []
