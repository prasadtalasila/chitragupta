import json
import re
from pathlib import Path

import pytest

from chitragupta.webapp.agent import _opencode_checks as checks
from chitragupta.webapp.agent import _opencode_plugin_files

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "opencode_serve"


def _recorded(name, path):
    for line in (FIXTURES / name).read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record["dir"] == "recv" and record["msg"]["path"] == path:
            return record["msg"]["body"]
    raise AssertionError(path)


def _deny(permission, pattern="*"):
    return {"permission": permission, "pattern": pattern, "action": "deny"}


def test_the_ruleset_asks_first_keeps_every_configured_deny_and_ends_with_task_and_own_skill():
    config = _recorded("rules_mcp_denied.jsonl", "/config")
    tools = _recorded("rules_mcp_denied.jsonl", "/experimental/tool/ids")
    rules = checks.ruleset(config, tools, {"fake": {"status": "connected"}})
    assert rules[0] == {"permission": "*", "pattern": "*", "action": "ask"}
    assert _deny("skill", "survey-writer") in rules
    assert _deny("question") in rules and _deny("webfetch") in rules
    assert _deny("probe") in rules
    assert _deny("fake_*") in rules
    assert rules[-2:] == [_deny("task"), _deny("skill", "customize-opencode")]
    assert not [r for r in rules if r["action"] == "allow"]
    for tool in checks.KNOWN_TOOLS:
        assert _deny(tool) not in rules


def test_a_config_or_listing_of_the_wrong_shape_adds_no_rule():
    rules = checks.ruleset({"permission": ["x"]}, {"a": 1}, ["fake"])
    assert rules == [
        checks.ASK_ALL,
        _deny("webfetch"),
        _deny("websearch"),
        _deny("question"),
        _deny("task"),
        _deny("skill", "customize-opencode"),
    ]


def test_a_string_permission_that_is_not_deny_adds_no_rule():
    rules = checks.ruleset({"permission": {"bash": "allow", "edit": "deny"}}, [], {})
    assert rules[1] == _deny("edit")
    assert len(rules) == 7


def test_the_recorded_home_config_matches():
    assert checks.mismatches(_recorded("two_turns.jsonl", "/config")) == []


@pytest.mark.parametrize(
    "change, named",
    [
        ({"share": "auto"}, "share"),
        ({"autoupdate": True}, "autoupdate"),
        ({"snapshot": True}, "snapshot"),
        ({"permission": {"*": "allow"}}, "permission"),
    ],
)
def test_a_config_off_the_fixed_keys_mismatches(change, named):
    config = _recorded("two_turns.jsonl", "/config") | change
    (found,) = checks.mismatches(config)
    assert found.startswith(named)


def test_check_refuses_naming_every_mismatch():
    with pytest.raises(checks.Refused) as caught:
        checks.check(['share is "auto", not "disabled"', "snapshot is true, not false"])
    assert "share" in str(caught.value) and "snapshot" in str(caught.value)
    assert "#" not in str(caught.value)
    checks.check([])


def test_a_created_sessions_ruleset_must_equal_what_was_sent():
    sent = [checks.ASK_ALL, _deny("task")]
    assert checks.echoed(sent, {"permission": sent}, patched=False)
    assert not checks.echoed(sent, {"permission": [*sent, _deny("x")]}, patched=False)
    assert not checks.echoed(sent, {}, patched=False)


def test_a_patched_sessions_ruleset_must_end_with_what_was_sent():
    sent = [checks.ASK_ALL, _deny("task")]
    assert checks.echoed(sent, {"permission": [_deny("old"), *sent]}, patched=True)
    assert not checks.echoed(sent, {"permission": [*sent, _deny("old")]}, patched=True)
    assert not checks.echoed(sent, {"permission": "x"}, patched=True)


def test_the_known_tools_are_the_plugins():
    text = _opencode_plugin_files.PLUGIN.read_text(encoding="utf-8")
    listed = re.search(r"const KNOWN = new Set\(\[(.*?)\]\)", text, re.DOTALL).group(1)
    assert set(re.findall(r'"([a-z_]+)"', listed)) == checks.KNOWN_TOOLS
