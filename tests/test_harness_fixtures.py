import json
import shlex
from pathlib import Path, PurePosixPath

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


CODEX = REPO_ROOT / "tests" / "fixtures" / "harness_payloads" / "codex_app_server"
SCOPE_KEY = "shell_environment_policy.set.CHITRAGUPTA_WRITE_SCOPE_FILE"

CX_START = {
    "sent request:initialize",
    "recv response",
    "sent initialized",
    "sent request:thread/start",
    "recv thread/started",
    "sent request:turn/start",
    "recv turn/started",
    "recv turn/completed:completed",
}
CX_RESUME = (CX_START - {"sent request:thread/start", "recv thread/started"}) | {
    "sent request:thread/resume"
}
CX_COMMAND = {
    "recv item/started:commandExecution",
    "recv request:item/commandExecution/requestApproval",
    "sent decision:accept",
    "recv serverRequest/resolved",
    "recv item/completed:commandExecution",
}
CX_PATCH = {
    "recv item/started:fileChange",
    "recv request:item/fileChange/requestApproval",
    "sent decision:accept",
    "recv item/completed:fileChange",
}
CX_SUBAGENT = {
    "recv request:item/commandExecution/requestApproval:subagent",
    "recv item/completed:commandExecution:subagent",
    "recv turn/completed:completed:subagent",
}

CX_REQUIRED = {
    "two_turns.jsonl": CX_START
    | {"recv item/agentMessage/delta", "recv item/completed:agentMessage", "sent eof", "exit"},
    "command_and_patch.jsonl": CX_START | CX_COMMAND | CX_PATCH | {"recv turn/diff/updated"},
    "patch_streaming.jsonl": CX_START | CX_PATCH | {"recv item/fileChange/patchUpdated"},
    "scope_env_only.jsonl": CX_START | CX_COMMAND | {"note"},
    "scope_config_only.jsonl": CX_START | CX_COMMAND | {"note"},
    "scope_env_and_config.jsonl": CX_START | CX_COMMAND | {"note"},
    "scope_env_default_policy.jsonl": CX_START | CX_COMMAND | {"note"},
    "interrupt_stream.jsonl": CX_START
    | {
        "recv item/agentMessage/delta",
        "sent request:turn/interrupt",
        "recv turn/completed:interrupted",
    },
    "interrupt_approval.jsonl": CX_START
    | CX_COMMAND
    | {"sent request:turn/interrupt", "recv turn/completed:interrupted", "note"},
    "resume_killed.jsonl": CX_START | {"exit"},
    "resume_resumed.jsonl": CX_RESUME | CX_COMMAND | {"note"},
    "resume_killed_pending.jsonl": CX_START
    | {"recv request:item/commandExecution/requestApproval", "exit"},
    "resume_resumed_pending.jsonl": CX_RESUME | CX_COMMAND | {"note"},
    "webapp_home.jsonl": CX_START
    | CX_COMMAND
    | CX_PATCH
    | {
        "sent request:config/read",
        "sent request:hooks/list",
        "recv hook/started",
        "recv hook/completed",
        "note",
    },
    "person_home.jsonl": CX_START
    | {
        "recv item/started:commandExecution",
        "recv item/completed:commandExecution",
        "recv mcpServer/startupStatus/updated",
        "note",
    },
    "subagent_v1.jsonl": CX_START
    | CX_COMMAND
    | CX_SUBAGENT
    | {"recv item/started:collabAgentToolCall", "recv item/completed:collabAgentToolCall", "note"},
    "subagent_v2.jsonl": CX_START
    | CX_COMMAND
    | CX_SUBAGENT
    | {"recv item/started:subAgentActivity", "recv item/completed:subAgentActivity", "note"},
    "decline.jsonl": CX_START
    | {
        "recv request:item/commandExecution/requestApproval",
        "recv request:item/fileChange/requestApproval",
        "sent decision:decline",
        "recv item/completed:commandExecution:declined",
        "recv item/completed:fileChange:declined",
        "note",
    },
}


def codex_records(name):
    text = (CODEX / name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def messages(name, direction="recv"):
    return [r["msg"] for r in codex_records(name) if r["dir"] == direction]


def root_thread(name):
    for msg in messages(name):
        if "thread" in (msg.get("result") or {}):
            return msg["result"]["thread"]["id"]
    return None


def notes(name):
    return [r["msg"] for r in codex_records(name) if r["dir"] == "note"]


def is_jsonrpc(msg):
    if msg.get("type") == "eof":
        return True
    if isinstance(msg.get("method"), str):
        return "result" not in msg and "error" not in msg
    return "id" in msg and len({"result", "error"} & set(msg)) == 1


def codex_kinds_of(record, root):
    msg = record["msg"]
    head = record["dir"]
    if head not in ("sent", "recv"):
        return [msg["type"]]
    if msg.get("type") == "eof":
        return ["sent eof"]
    method = msg.get("method")
    if method is None:
        decision = (msg.get("result") or {}).get("decision")
        return (
            [f"sent decision:{decision}"] if head == "sent" and decision else [f"{head} response"]
        )
    params = msg.get("params") or {}
    kind = f"{head} request:{method}" if "id" in msg else f"{head} {method}"
    if method in ("item/started", "item/completed"):
        kind += ":" + params["item"]["type"]
        if params["item"].get("status") == "declined":
            kind += ":declined"
    if method == "turn/completed":
        kind += ":" + params["turn"]["status"]
    thread = params.get("threadId")
    if thread and thread != root:
        return [kind, kind + ":subagent"]
    return [kind]


def approvals(name, method):
    return [m for m in messages(name) if m.get("method") == method and "id" in m]


def items(name, event, kind):
    return [
        m["params"]["item"]
        for m in messages(name)
        if m.get("method") == event and m["params"]["item"]["type"] == kind
    ]


def test_every_codex_transcript_is_listed():
    assert sorted(p.name for p in CODEX.glob("*.jsonl")) == sorted(CX_REQUIRED)


def test_codex_readme_names_every_transcript():
    readme = (CODEX / "README.md").read_text(encoding="utf-8")
    assert [name for name in CX_REQUIRED if f"`{name}`" not in readme] == []


@pytest.mark.parametrize("name", sorted(CX_REQUIRED))
def test_codex_line_is_one_jsonrpc_message(name):
    found = codex_records(name)
    assert found
    assert {r["dir"] for r in found} <= {"sent", "recv", "note", "exit"}
    assert all(is_jsonrpc(r["msg"]) for r in found if r["dir"] in ("sent", "recv"))


@pytest.mark.parametrize("name", sorted(CX_REQUIRED))
def test_codex_transcript_holds_what_s3_relies_on(name):
    root = root_thread(name)
    found = {k for r in codex_records(name) for k in codex_kinds_of(r, root)}
    assert CX_REQUIRED[name] - found == set()


@pytest.mark.parametrize("name", sorted(CX_REQUIRED))
def test_codex_transcript_names_no_model(name):
    text = (CODEX / name).read_text(encoding="utf-8")
    assert "gpt-" not in text
    assert "dummy" not in text


def test_codex_deltas_arrive_before_their_message_completes():
    seen = [k for r in codex_records("two_turns.jsonl") for k in codex_kinds_of(r, None)]
    assert seen.index("recv item/agentMessage/delta") < seen.index(
        "recv item/completed:agentMessage"
    )


def test_codex_item_started_precedes_each_approval():
    started = []
    asked = []
    for msg in messages("command_and_patch.jsonl"):
        if msg.get("method") == "item/started":
            started.append(msg["params"]["item"]["id"])
        if "requestApproval" in (msg.get("method") or ""):
            asked.append(msg["params"]["itemId"] in started)
    assert asked == [True] * 8


def test_codex_command_is_wrapped_in_a_login_shell():
    requests = approvals("command_and_patch.jsonl", "item/commandExecution/requestApproval")
    assert len(requests) == 3
    for request in requests:
        words = shlex.split(request["params"]["command"])
        assert len(words) == 3
        assert PurePosixPath(words[0]).name in ("bash", "zsh", "sh")
        assert words[1] == "-lc"
    cwds = {PurePosixPath(r["params"]["cwd"]) for r in requests}
    assert len(cwds) == 3


def test_codex_patch_paths_are_absolute_and_grant_root_is_null():
    changes = [
        c
        for i in items("command_and_patch.jsonl", "item/started", "fileChange")
        for c in i["changes"]
    ]
    kinds = {c["kind"]["type"] for c in changes}
    assert kinds == {"add", "update", "delete"}
    assert all(PurePosixPath(c["path"]).is_absolute() for c in changes)
    moved = [c["kind"]["move_path"] for c in changes if c["kind"].get("move_path")]
    assert moved and all(PurePosixPath(p).is_absolute() for p in moved)
    requests = approvals("command_and_patch.jsonl", "item/fileChange/requestApproval")
    assert [r["params"]["grantRoot"] for r in requests] == [None] * 5


def test_codex_patch_updated_comes_before_the_item_with_relative_paths():
    seen = messages("patch_streaming.jsonl")
    updates = [i for i, m in enumerate(seen) if m.get("method") == "item/fileChange/patchUpdated"]
    first_file = next(
        i
        for i, m in enumerate(seen)
        if m.get("method") == "item/started" and m["params"]["item"]["type"] == "fileChange"
    )
    assert max(updates) < first_file
    paths = [c["path"] for i in updates for c in seen[i]["params"]["changes"]]
    assert paths and not any(PurePosixPath(p).is_absolute() for p in paths)


def test_codex_unwrapped_line_is_the_childs_argv():
    request = approvals("scope_env_only.jsonl", "item/commandExecution/requestApproval")[0]
    line = shlex.split(request["params"]["command"])[2]
    ran = notes("scope_env_only.jsonl")[0]
    assert ran["orig_argv"] == shlex.split(line)


@pytest.mark.parametrize(
    "name",
    [
        "scope_env_only.jsonl",
        "scope_env_default_policy.jsonl",
        "scope_config_only.jsonl",
        "scope_env_and_config.jsonl",
    ],
)
def test_codex_scope_reaches_the_shell_and_its_child(name):
    start = next(m for m in messages(name, "sent") if m.get("method") == "thread/start")
    configured = (start["params"].get("config") or {}).get(SCOPE_KEY)
    scopes = [n["scope"] for n in notes(name)]
    assert len(scopes) == 2
    if configured:
        assert scopes == [configured, configured]
    else:
        assert {PurePosixPath(s).name for s in scopes} == {"from-env.json"}


def test_codex_interrupt_resolves_the_pending_request_after_the_turn():
    seen = messages("interrupt_approval.jsonl")
    pending = approvals("interrupt_approval.jsonl", "item/commandExecution/requestApproval")[0]
    interrupted = next(
        i
        for i, m in enumerate(seen)
        if m.get("method") == "turn/completed" and m["params"]["turn"]["status"] == "interrupted"
    )
    resolved = next(
        i
        for i, m in enumerate(seen)
        if m.get("method") == "serverRequest/resolved" and m["params"]["requestId"] == pending["id"]
    )
    assert interrupted < resolved
    completed = {
        i["id"] for i in items("interrupt_approval.jsonl", "item/completed", "commandExecution")
    }
    assert pending["params"]["itemId"] not in completed
    assert notes("interrupt_approval.jsonl")[-1]["late_file_exists"] is False


def test_codex_resume_keeps_the_thread_and_still_asks():
    for killed, resumed in (
        ("resume_killed.jsonl", "resume_resumed.jsonl"),
        ("resume_killed_pending.jsonl", "resume_resumed_pending.jsonl"),
    ):
        resume = next(m for m in messages(resumed, "sent") if m.get("method") == "thread/resume")
        assert resume["params"]["threadId"] == root_thread(killed) == root_thread(resumed)
        result = notes(resumed)[-1]
        assert result["command_asked"] == ["item/commandExecution/requestApproval"]
        assert result["killed_file_exists"] is False


def test_codex_subagent_asks_on_the_same_connection_under_its_own_thread():
    root = root_thread("subagent_v1.jsonl")
    spawned = items("subagent_v1.jsonl", "item/completed", "collabAgentToolCall")[0]
    asked = {
        r["params"]["threadId"]
        for r in approvals("subagent_v1.jsonl", "item/commandExecution/requestApproval")
    }
    assert asked == set(spawned["receiverThreadIds"])
    assert root not in asked
    v2 = items("subagent_v2.jsonl", "item/started", "subAgentActivity")[0]
    assert {
        r["params"]["threadId"]
        for r in approvals("subagent_v2.jsonl", "item/commandExecution/requestApproval")
    } == {v2["agentThreadId"]}


def test_codex_decline_writes_nothing():
    result = notes("decline.jsonl")[-1]
    assert result["declined_txt_exists"] is False
    assert result["declined_md_exists"] is False
    assert result["notes_unchanged"] is True
    assert all("rejected" in output for output in result["model_received"])
