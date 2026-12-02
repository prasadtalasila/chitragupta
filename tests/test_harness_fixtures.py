import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
STREAM = REPO_ROOT / "tests" / "fixtures" / "harness_payloads" / "claude_stream"

TURN = {
    "sent control_request:initialize",
    "recv control_response:success",
    "sent user",
    "recv system:init",
    "recv result:success",
}
APPROVAL = {
    "recv assistant:tool_use",
    "recv control_request:can_use_tool",
    "sent control_response:success",
    "recv user:tool_result",
}
SUBAGENT = {"recv control_request:can_use_tool:subagent", "recv user:tool_result:subagent"}

REQUIRED = {
    "two_turns.jsonl": TURN | {"recv stream_event:text_delta", "recv assistant:text", "exit"},
    "init_before_prompt.jsonl": TURN | {"note"},
    "interrupt_stream.jsonl": TURN
    | {
        "recv stream_event:text_delta",
        "sent control_request:interrupt",
        "recv result:error_during_execution",
    },
    "interrupt_approval.jsonl": TURN
    | APPROVAL
    | {
        "sent control_request:interrupt",
        "recv control_cancel_request",
        "recv result:error_during_execution",
    },
    "resume_killed.jsonl": TURN | {"exit"},
    "resume_resumed.jsonl": TURN | {"note"},
    "resume_killed_pending.jsonl": TURN | {"recv control_request:can_use_tool", "exit"},
    "resume_resumed_pending.jsonl": TURN | {"note"},
    "settings_hook_untrusted.jsonl": TURN | APPROVAL | SUBAGENT | {"note"},
    "settings_hook_trusted.jsonl": TURN | APPROVAL | SUBAGENT | {"note"},
    "hook_exit2_raise.jsonl": TURN | {"recv user:tool_result", "note"},
    "hook_exit2_deadline.jsonl": TURN | {"recv user:tool_result", "note"},
    "command_line_and_env.jsonl": TURN | APPROVAL | SUBAGENT | {"note"},
    "subagent_edit.jsonl": TURN
    | SUBAGENT
    | {"recv system:task_started", "recv system:task_notification", "note", "exit"},
    "stale_write.jsonl": TURN | APPROVAL | {"note"},
    "gate_hook_blocks.jsonl": TURN | APPROVAL | {"note"},
    "gate_hook_blocks_hook_events.jsonl": TURN
    | APPROVAL
    | {"recv system:hook_started", "recv system:hook_response", "note"},
}


def records(name):
    text = (STREAM / name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def block_kinds(content):
    if not isinstance(content, list):
        return ["str"]
    return [block["type"] for block in content]


def kinds_of(record):
    msg = record["msg"]
    kind = msg["type"]
    head = record["dir"] if record["dir"] in ("sent", "recv") else kind
    if record["dir"] not in ("sent", "recv"):
        return [head]
    if kind == "stream_event" and msg["event"]["type"] == "content_block_delta":
        return [f"{head} stream_event:{msg['event']['delta']['type']}"]
    if kind in ("system", "result"):
        return [f"{head} {kind}:{msg['subtype']}"]
    if kind == "control_request":
        sub = msg["request"]["subtype"]
        found = [f"{head} control_request:{sub}"]
        if msg["request"].get("agent_id"):
            found.append(f"{head} control_request:{sub}:subagent")
        return found
    if kind == "control_response":
        return [f"{head} control_response:{msg['response']['subtype']}"]
    if kind in ("assistant", "user") and record["dir"] == "recv":
        found = [f"{head} {kind}:{b}" for b in block_kinds(msg["message"]["content"])]
        if msg.get("agent_id"):
            found += [f"{k}:subagent" for k in found]
        return found
    return [f"{head} {kind}"]


def test_every_transcript_is_listed():
    assert sorted(p.name for p in STREAM.glob("*.jsonl")) == sorted(REQUIRED)


def test_readme_names_every_transcript():
    readme = (STREAM / "README.md").read_text(encoding="utf-8")
    assert [name for name in REQUIRED if f"`{name}`" not in readme] == []


@pytest.mark.parametrize("name", sorted(REQUIRED))
def test_transcript_parses_as_json_lines(name):
    found = records(name)
    assert found
    assert {r["dir"] for r in found} <= {"sent", "recv", "note", "exit"}
    assert all(isinstance(r["msg"], dict) and r["msg"]["type"] for r in found)


@pytest.mark.parametrize("name", sorted(REQUIRED))
def test_transcript_holds_the_kinds_s4_relies_on(name):
    found = {k for r in records(name) for k in kinds_of(r)}
    assert REQUIRED[name] - found == set()


def test_text_deltas_arrive_before_their_assistant_message():
    seen = [k for r in records("two_turns.jsonl") for k in kinds_of(r)]
    first_delta = seen.index("recv stream_event:text_delta")
    assert first_delta < seen.index("recv assistant:text")


def test_session_id_holds_across_turns():
    ids = {
        r["msg"]["session_id"]
        for r in records("two_turns.jsonl")
        if r["dir"] == "recv" and r["msg"]["type"] in ("system", "result")
    }
    assert len(ids) == 1


def test_resume_keeps_the_session_id():
    killed = {r["msg"].get("session_id") for r in records("resume_killed.jsonl")}
    resumed = {r["msg"].get("session_id") for r in records("resume_resumed.jsonl")}
    assert (killed & resumed) - {None, ""}


def tool_names(name):
    return {
        block["id"]: block["name"]
        for r in records(name)
        if r["dir"] == "recv" and r["msg"]["type"] == "assistant"
        for block in r["msg"]["message"]["content"]
        if block["type"] == "tool_use"
    }


def tool_results(name):
    return [
        (index, r["msg"], block)
        for index, r in enumerate(records(name))
        if r["dir"] == "recv" and r["msg"]["type"] == "user"
        for block in block_contents(r["msg"]["message"]["content"])
        if block["type"] == "tool_result"
    ]


def block_contents(content):
    return content if isinstance(content, list) else []


def test_a_subagents_edit_result_arrives_after_the_parents_result():
    found = records("subagent_edit.jsonl")
    names = tool_names("subagent_edit.jsonl")
    first_result = next(i for i, r in enumerate(found) if r["msg"]["type"] == "result")
    edits = [
        (index, msg)
        for index, msg, block in tool_results("subagent_edit.jsonl")
        if names[block["tool_use_id"]] == "Edit"
    ]
    assert len(edits) == 1
    index, msg = edits[0]
    assert index > first_result
    assert msg["agent_id"]
    assert names[msg["parent_tool_use_id"]] == "Agent"


def test_a_stale_write_is_refused_and_a_stale_edit_is_not():
    names = tool_names("stale_write.jsonl")
    outcomes = {
        (names[block["tool_use_id"]], bool(block.get("is_error")))
        for _, _, block in tool_results("stale_write.jsonl")
    }
    assert outcomes == {("Read", False), ("Write", True), ("Edit", False)}


def test_the_gate_hooks_block_is_absent_from_the_default_stream():
    hooks = {
        r["msg"].get("hook_event")
        for r in records("gate_hook_blocks.jsonl")
        if r["msg"]["type"] == "system"
    }
    assert "SessionStart" in hooks
    assert "PostToolUse" not in hooks


def test_hook_events_carry_the_gate_hooks_block():
    outputs = [
        json.loads(r["msg"]["output"])
        for r in records("gate_hook_blocks_hook_events.jsonl")
        if r["msg"].get("subtype") == "hook_response"
        and r["msg"]["hook_event"] == "PostToolUse"
        and r["msg"]["output"]
    ]
    assert [o["decision"] for o in outputs] == ["block"]
    assert "@<citekey> not found in ledger" in outputs[0]["reason"]
