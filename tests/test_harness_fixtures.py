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
# Recorded without `thread/started`, `serverRequest/resolved` and a command's end.
CX_TERMINAL = (CX_START - {"recv thread/started"}) | {"sent request:config/read", "note"}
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
    "known_safe.jsonl": CX_START
    | {
        "sent request:config/read",
        "recv request:item/commandExecution/requestApproval",
        "sent decision:decline",
        "recv item/completed:commandExecution:declined",
        "note",
    },
    "known_safe_code_mode.jsonl": CX_START
    | {
        "sent request:config/read",
        "recv request:item/commandExecution/requestApproval",
        "recv item/completed:commandExecution:declined",
        "note",
    },
    "tools_offered.jsonl": CX_START | {"sent request:config/read", "note"},
    "extras_off.jsonl": {
        "sent request:initialize",
        "recv response",
        "sent initialized",
        "sent request:config/read",
        "sent request:thread/start",
        "sent eof",
        "exit",
    },
    "terminal_stdin.jsonl": CX_TERMINAL
    | {
        "recv request:item/commandExecution/requestApproval",
        "sent decision:accept",
        "recv item/started:commandExecution",
    },
    "terminal_off.jsonl": CX_TERMINAL,
    "decline.jsonl": CX_START
    | {
        "recv request:item/commandExecution/requestApproval",
        "recv request:item/fileChange/requestApproval",
        "sent decision:decline",
        "recv item/completed:commandExecution:declined",
        "recv item/completed:fileChange:declined",
        "note",
    },
    "probe_asked.jsonl": CX_START
    | {
        "sent request:config/read",
        "sent request:hooks/list",
        "recv request:item/commandExecution/requestApproval",
        "sent decision:decline",
        "recv item/completed:commandExecution:declined",
        "note",
    },
    "probe_unasked.jsonl": CX_START
    | {"recv item/started:commandExecution", "recv item/completed:commandExecution", "note"},
    "project_layer_trusted.jsonl": CX_START
    | {
        "sent request:config/read",
        "sent request:hooks/list",
        "recv item/completed:commandExecution",
    },
    "project_layer_untrusted.jsonl": CX_START
    | {
        "sent request:config/read",
        "recv request:item/commandExecution/requestApproval",
        "sent decision:decline",
        "note",
    },
    "project_layer_auto_trust.jsonl": CX_START
    | {"sent request:config/read", "recv item/completed:commandExecution", "note"},
    "project_layer_keys.jsonl": CX_START | {"sent request:config/read", "note"},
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


OPENCODE = REPO_ROOT / "tests" / "fixtures" / "harness_payloads" / "opencode_serve"
ID_PREFIXES = ("ses_", "per_", "msg_", "prt_")

OC_START = {
    "stdout",
    "sent GET event",
    "recv 200 GET event",
    "event server.connected",
    "sent GET config",
    "recv 200 GET config",
}
OC_NEW = {"sent POST session", "recv 200 POST session", "event session.created"}
OC_TURN = {
    "sent POST session {id} prompt_async",
    "recv 204 POST session {id} prompt_async",
    "event message.updated:user",
    "event message.updated:assistant",
    "event message.part.updated:text",
    "event session.status:busy",
    "event session.status:idle",
    "event session.idle",
}
OC_ASK = {
    "event permission.asked",
    "sent POST permission {id} reply",
    "recv 200 POST permission {id} reply",
    "event permission.replied",
}
OC_SESSION = OC_START | OC_NEW | OC_TURN
OC_ABORT = {
    "sent POST session {id} abort",
    "recv 200 POST session {id} abort",
    "event session.error:MessageAbortedError",
}
OC_BOOT = {
    "stdout",
    "sent GET global health",
    "recv 200 GET global health",
    "sent GET config",
    "recv 200 GET config",
    "note",
    "exit",
}
OC_PORT = {"stdout", "recv 200 GET global health", "recv 401 GET global health", "note", "exit"}
OC_RULES = OC_START | OC_TURN | {"sent GET experimental tool ids", "sent GET mcp", "note"}
OC_SCOPE = OC_SESSION | OC_ASK | {"event permission.asked:bash", "note"}
OC_CHILD = (
    OC_SESSION
    | OC_ASK
    | {
        "event session.created:child",
        "event permission.asked:task",
        "event permission.asked:edit:child",
        "event message.part.updated:tool:bash:completed:child",
        "event message.part.updated:tool:task:completed",
        "note",
    }
)

OC_REQUIRED = {
    "two_turns.jsonl": OC_SESSION
    | OC_ASK
    | {
        "event message.part.delta",
        "event permission.asked:bash",
        "event permission.asked:read",
        "event permission.asked:edit",
        "event message.part.updated:tool:bash:pending",
        "event message.part.updated:tool:bash:running",
        "event message.part.updated:tool:edit:completed",
        "note",
        "exit",
    },
    "tools.jsonl": OC_SESSION
    | OC_ASK
    | {
        "event permission.asked:external_directory",
        "event permission.asked:glob",
        "event permission.asked:grep",
        "event permission.asked:edit",
        "event permission.asked:todowrite",
        "event permission.asked:skill",
        "event permission.asked:doom_loop",
        "event message.part.updated:tool:write:completed",
        "event message.part.updated:tool:invalid:completed",
        "event message.part.updated:tool:skill:error",
        "note",
    },
    "apply_patch.jsonl": OC_SESSION
    | OC_ASK
    | {
        "event permission.asked:edit",
        "event message.part.updated:tool:apply_patch:completed",
        "note",
    },
    "rules_no_session_ruleset.jsonl": OC_RULES
    | OC_NEW
    | {
        "event message.part.updated:tool:bash:completed",
        "event message.part.updated:tool:probe:completed",
        "event permission.asked:fake_fake_mcp_tool",
    },
    "rules_session_ruleset.jsonl": OC_RULES
    | OC_NEW
    | OC_ASK
    | {
        "event permission.asked:bash",
        "event permission.asked:fake_fake_mcp_tool",
        "event message.part.updated:tool:invalid:completed",
    },
    "rules_mcp_denied.jsonl": OC_RULES
    | OC_NEW
    | OC_ASK
    | {"event permission.asked:bash", "event message.part.updated:tool:invalid:completed"},
    "scope_env_only.jsonl": OC_SCOPE,
    "scope_shell_env_only.jsonl": OC_SCOPE,
    "scope_env_and_shell_env.jsonl": OC_SCOPE,
    "interrupt_stream.jsonl": OC_SESSION | OC_ABORT | {"event message.part.delta", "note"},
    "interrupt_approval.jsonl": OC_SESSION
    | OC_ABORT
    | OC_ASK
    | {"event message.part.updated:tool:bash:error", "sent GET permission", "note"},
    "interrupt_child.jsonl": OC_SESSION
    | OC_ABORT
    | OC_ASK
    | {
        "event session.created:child",
        "event permission.asked:task",
        "event permission.asked:bash:child",
        "event session.error:MessageAbortedError:child",
        "event message.part.updated:tool:task:error",
        "sent GET permission",
        "note",
    },
    "resume_killed.jsonl": OC_SESSION | OC_ASK | {"exit"},
    "resume_resumed.jsonl": OC_START
    | OC_TURN
    | OC_ASK
    | {
        "sent GET session {id}",
        "sent PATCH session {id}",
        "recv 200 PATCH session {id}",
        "recv 200 GET api permission saved",
        "note",
    },
    "always_reply.jsonl": OC_SESSION | OC_ASK | {"recv 200 GET api permission saved", "exit"},
    "always_restarted.jsonl": OC_START
    | OC_TURN
    | OC_ASK
    | {"sent PATCH session {id}", "recv 200 GET api permission saved"},
    "subagent.jsonl": OC_CHILD | {"event permission.asked:bash:child"},
    "subagent_config_allow.jsonl": OC_CHILD,
    "first_start.jsonl": OC_BOOT,
    "second_start.jsonl": OC_BOOT | OC_NEW | OC_TURN | OC_ASK,
    "offline_start.jsonl": OC_BOOT,
    "offline_second_start.jsonl": OC_BOOT | OC_NEW | OC_TURN | OC_ASK,
    "plugins.jsonl": OC_SESSION
    | OC_ASK
    | {
        "event message.part.updated:tool:edit:error",
        "event message.part.updated:tool:bash:error",
        "event message.part.updated:tool:write:error",
        "note",
    },
    "cost_without_plugin.jsonl": {"stdout", "note", "exit"},
    "cost_with_plugin.jsonl": {"stdout", "note", "exit"},
    "auth_link.jsonl": {"note", "exit"},
    "port_first.jsonl": OC_PORT,
    "port_second.jsonl": OC_PORT,
}


def oc_records(name):
    text = (OPENCODE / name).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def oc_events(name):
    return [r["msg"] for r in oc_records(name) if r["dir"] == "event"]


def oc_notes(name):
    return [r["msg"] for r in oc_records(name) if r["dir"] == "note"]


def route(path):
    words = [w for w in path.split("?")[0].split("/") if w]
    return " ".join("{id}" if w.startswith(ID_PREFIXES) else w for w in words)


def oc_root(name):
    for r in oc_records(name):
        if r["dir"] == "sent" and r["msg"]["path"].endswith("prompt_async"):
            return r["msg"]["path"].split("/")[2]
    return None


def event_kind(msg):
    props = msg["properties"]
    kind = msg["type"]
    if kind == "message.part.updated":
        part = props["part"]
        kind += ":" + part["type"]
        if part["type"] == "tool":
            kind += f":{part['tool']}:{part['state']['status']}"
    elif kind == "message.updated":
        kind += ":" + props["info"]["role"]
    elif kind == "session.status":
        kind += ":" + props["status"]["type"]
    elif kind == "permission.asked":
        kind += ":" + props["permission"]
    elif kind == "session.error":
        kind += ":" + props["error"]["name"]
    return kind


def oc_kinds_of(record, root):
    msg = record["msg"]
    head = record["dir"]
    if head == "sent":
        return [f"sent {msg['method']} {route(msg['path'])}"]
    if head == "recv":
        return [f"recv {msg['status']} {msg['method']} {route(msg['path'])}"]
    if head != "event":
        return [head]
    kind = event_kind(msg)
    found = [f"event {msg['type']}", f"event {kind}"]
    session = msg["properties"].get("sessionID")
    if root and session and session != root:
        found.append(f"event {kind}:child")
    return found


def asked(name):
    return [
        e["properties"]
        for e in oc_events(name)
        if e["type"] == "permission.asked" and "tool" in e["properties"]
    ]


def asked_without_a_tool(name):
    return [
        e["properties"]
        for e in oc_events(name)
        if e["type"] == "permission.asked" and "tool" not in e["properties"]
    ]


def tool_parts(name, status=None):
    return [
        e["properties"]["part"]
        for e in oc_events(name)
        if e["type"] == "message.part.updated"
        and e["properties"]["part"]["type"] == "tool"
        and (status is None or e["properties"]["part"]["state"]["status"] == status)
    ]


def tool_of_call(name):
    return {p["callID"]: p["tool"] for p in tool_parts(name)}


def test_every_opencode_transcript_is_listed():
    assert sorted(p.name for p in OPENCODE.glob("*.jsonl")) == sorted(OC_REQUIRED)


def test_opencode_readme_names_every_transcript():
    readme = (OPENCODE / "README.md").read_text(encoding="utf-8")
    assert [name for name in OC_REQUIRED if f"`{name}`" not in readme] == []


@pytest.mark.parametrize("name", sorted(OC_REQUIRED))
def test_opencode_line_is_one_record(name):
    found = oc_records(name)
    assert found
    assert {r["dir"] for r in found} <= {"sent", "recv", "event", "stdout", "note", "exit"}
    assert all(isinstance(r["t"], (int, float)) and r["msg"]["type"] for r in found)
    assert all(isinstance(r["msg"]["properties"], dict) for r in found if r["dir"] == "event")
    assert all({"method", "path"} <= set(r["msg"]) for r in found if r["dir"] in ("sent", "recv"))


@pytest.mark.parametrize("name", sorted(OC_REQUIRED))
def test_opencode_transcript_holds_what_s4_relies_on(name):
    root = oc_root(name)
    found = {k for r in oc_records(name) for k in oc_kinds_of(r, root)}
    assert OC_REQUIRED[name] - found == set()


@pytest.mark.parametrize("name", sorted(OC_REQUIRED))
def test_opencode_transcript_names_no_model_or_secret(name):
    text = (OPENCODE / name).read_text(encoding="utf-8")
    assert text
    for word in ("gpt-", "dummy", "standin", "Basic "):
        assert word not in text
    assert "OPENCODE_SERVER_PASSWORD=<non-empty>" not in text or name == "scope_env_only.jsonl"


def test_opencode_deltas_build_the_text_before_its_part_ends():
    events = oc_events("two_turns.jsonl")
    deltas = [
        (i, e["properties"]) for i, e in enumerate(events) if e["type"] == "message.part.delta"
    ]
    assert len(deltas) >= 5
    part_id = deltas[0][1]["partID"]
    ended = next(
        i
        for i, e in enumerate(events)
        if e["type"] == "message.part.updated"
        and e["properties"]["part"]["id"] == part_id
        and "end" in e["properties"]["part"].get("time", {})
    )
    mine = [d for i, d in deltas if d["partID"] == part_id]
    assert all(i < ended for i, d in deltas if d["partID"] == part_id)
    assert {d["field"] for d in mine} == {"text"}
    assert "".join(d["delta"] for d in mine) == events[ended]["properties"]["part"]["text"]


def test_opencode_prompt_parts_belong_to_a_user_message():
    for name in ("two_turns.jsonl", "interrupt_stream.jsonl", "subagent.jsonl"):
        sent = [
            r["msg"]["body"]["parts"][0]["text"]
            for r in oc_records(name)
            if r["dir"] == "sent" and r["msg"]["path"].endswith("prompt_async")
        ]
        roles = {
            e["properties"]["info"]["id"]: e["properties"]["info"]["role"]
            for e in oc_events(name)
            if e["type"] == "message.updated"
        }
        parts = {
            e["properties"]["part"].get("text"): e["properties"]["part"]["messageID"]
            for e in oc_events(name)
            if e["type"] == "message.part.updated" and e["properties"]["part"]["type"] == "text"
        }
        assert sent
        assert [roles[parts[text]] for text in sent] == ["user"] * len(sent)


def test_opencode_a_turn_is_bounded_by_busy_and_idle():
    kinds = [event_kind(e) for e in oc_events("two_turns.jsonl")]
    busy = [i for i, k in enumerate(kinds) if k == "session.status:busy"]
    idle = [i for i, k in enumerate(kinds) if k == "session.idle"]
    assert len(idle) == 2
    assert busy[0] < idle[0] < busy[-1] < idle[1]


def test_opencode_each_request_names_a_tool_call_announced_before_it():
    total = 0
    input_later = 0
    for name in sorted(OC_REQUIRED):
        seen = {}
        for e in oc_events(name):
            props = e["properties"]
            if e["type"] == "message.part.updated" and props["part"]["type"] == "tool":
                seen.setdefault(props["part"]["callID"], set()).add(
                    props["part"]["state"]["status"]
                )
            if e["type"] == "permission.asked":
                assert {"id", "sessionID", "permission", "patterns", "metadata", "always"} <= set(
                    props
                )
                if "tool" not in props:
                    assert props["permission"] == "doom_loop"
                    continue
                call = props["tool"]["callID"]
                assert "pending" in seen[call]
                total += 1
                input_later += "running" not in seen[call]
    assert total > 50
    assert input_later > 0


def test_opencode_write_asks_as_edit_and_an_outside_path_asks_twice():
    tools = tool_of_call("tools.jsonl")
    requests = asked("tools.jsonl")
    writes = [r for r in requests if tools[r["tool"]["callID"]] == "write"]
    assert {r["permission"] for r in writes} == {"external_directory", "edit"}
    outside = [i for i, r in enumerate(requests) if r["permission"] == "external_directory"]
    assert len(outside) == 3
    for i in outside:
        follower = requests[i + 1]
        assert follower["tool"]["callID"] == requests[i]["tool"]["callID"]
        assert follower["permission"] == tools[follower["tool"]["callID"]].replace("write", "edit")


def test_opencode_bash_request_omits_the_workdir():
    with_workdir = {
        p["callID"]
        for p in tool_parts("tools.jsonl", "completed")
        if "workdir" in p["state"]["input"]
    }
    requests = [
        r
        for r in asked("tools.jsonl")
        if r["permission"] == "bash" and r["tool"]["callID"] in with_workdir
    ]
    assert len(requests) == 3
    assert all(set(r["metadata"]) == {"command"} for r in requests)


def test_opencode_glob_and_grep_patterns_are_not_paths():
    requests = [r for r in asked("tools.jsonl") if r["permission"] in ("glob", "grep")]
    assert len(requests) == 4
    assert all(r["patterns"] == [r["metadata"]["pattern"]] for r in requests)


def test_opencode_doom_loop_names_the_repeated_call():
    loops = asked_without_a_tool("tools.jsonl")
    assert [r["permission"] for r in loops] == ["doom_loop"]
    assert loops[0]["patterns"] == ["bash"]
    assert loops[0]["metadata"]["input"]["command"] == "echo loop"


def test_opencode_a_denied_tool_is_not_offered():
    invalid = [
        p["state"]["input"]
        for p in tool_parts("tools.jsonl", "completed")
        if p["tool"] == "invalid"
    ]
    assert [i["tool"] for i in invalid] == ["webfetch"]
    denied_skill = [p for p in tool_parts("tools.jsonl", "error") if p["tool"] == "skill"]
    assert len(denied_skill) == 1
    assert denied_skill[0]["callID"] not in {r["tool"]["callID"] for r in asked("tools.jsonl")}


def test_opencode_apply_patch_asks_once_without_the_move_target():
    requests = asked("apply_patch.jsonl")
    assert [r["permission"] for r in requests] == ["edit", "edit"]
    files = requests[0]["metadata"]["files"]
    assert [f["type"] for f in files] == ["add", "update", "move", "delete"]
    moved = files[2]
    assert PurePosixPath(moved["movePath"]).name == "moved.md"
    assert all(PurePosixPath(p).name != "moved.md" for p in requests[0]["patterns"])
    assert len(requests[1]["metadata"]["files"]) == 2


def test_opencode_session_rule_beats_a_config_allow():
    def bash_asked(name):
        return any(r["permission"] == "bash" for r in asked(name))

    assert not bash_asked("rules_no_session_ruleset.jsonl")
    assert bash_asked("rules_session_ruleset.jsonl")
    assert bash_asked("rules_mcp_denied.jsonl")


def test_opencode_a_deny_hides_a_custom_tool_and_an_mcp_tool_needs_its_own():
    def offered(name):
        return set(oc_notes(name)[0]["offered_tools"])

    assert {"probe", "fake_fake_mcp_tool"} <= offered("rules_no_session_ruleset.jsonl")
    assert "probe" not in offered("rules_session_ruleset.jsonl")
    assert "fake_fake_mcp_tool" in offered("rules_session_ruleset.jsonl")
    assert not {"probe", "fake_fake_mcp_tool"} & offered("rules_mcp_denied.jsonl")
    ids = next(
        r["msg"]["body"]
        for r in oc_records("rules_session_ruleset.jsonl")
        if r["dir"] == "recv" and route(r["msg"]["path"]) == "experimental tool ids"
    )
    assert "probe" in ids
    assert "fake_fake_mcp_tool" not in ids
    for name in ("rules_no_session_ruleset.jsonl", "rules_session_ruleset.jsonl"):
        listed = oc_notes(name)[0]["skills_listed"]
        assert listed
        assert "survey-writer" not in listed


@pytest.mark.parametrize(
    ("name", "scope", "password_length"),
    [
        ("scope_env_only.jsonl", "from-env.json", 43),
        ("scope_shell_env_only.jsonl", "from-plugin.json", 0),
        ("scope_env_and_shell_env.jsonl", "from-plugin.json", 0),
    ],
)
def test_opencode_scope_and_password_in_the_shell(name, scope, password_length):
    stubs = [n["stub"] for n in oc_notes(name) if "stub" in n]
    assert len(stubs) == 3
    assert {PurePosixPath(s["scope"]).name for s in stubs} == {scope}
    assert {s["password_length"] for s in stubs} == {password_length}
    line = next(
        p["state"]["input"]["command"]
        for p in tool_parts(name, "completed")
        if "gate 'a b'" in p["state"]["input"]["command"]
    )
    assert stubs[0]["orig_argv"][1:] == shlex.split(line)[1:]
    assert stubs[2]["orig_argv"][-1] == "after-export"


def test_opencode_shell_env_restores_the_persons_directories():
    restored = [n["stub"] for n in oc_notes("scope_shell_env_only.jsonl") if "stub" in n][0]
    inherited = [n["stub"] for n in oc_notes("scope_env_only.jsonl") if "stub" in n][0]
    assert set(restored["xdg"].values()) == {"", None}
    assert "chitragupta-webapp" in PurePosixPath(inherited["xdg"]["XDG_CONFIG_HOME"]).parts
    assert "chitragupta-webapp" not in PurePosixPath(restored["platformdirs"]["config"]).parts
    assert "chitragupta-webapp" in PurePosixPath(inherited["platformdirs"]["config"]).parts


def abort_index(name):
    return next(
        i
        for i, r in enumerate(oc_records(name))
        if r["dir"] == "sent" and r["msg"]["path"].endswith("abort")
    )


def after_abort(name):
    return [r["msg"] for r in oc_records(name)[abort_index(name) :] if r["dir"] == "event"]


def test_opencode_abort_mid_stream_ends_the_turn_with_an_aborted_error():
    root = oc_root("interrupt_stream.jsonl")
    kinds = [
        (event_kind(e), e["properties"].get("sessionID"))
        for e in after_abort("interrupt_stream.jsonl")
    ]
    error = kinds.index(("session.error:MessageAbortedError", root))
    idles = [i for i, k in enumerate(kinds) if k == ("session.idle", root)]
    assert len(idles) >= 3
    assert error < idles[0]
    assert oc_notes("interrupt_stream.jsonl")[-1]["second_file_exists"] is True


def test_opencode_abort_leaves_a_pending_request_and_a_late_reply_runs_nothing():
    pending = asked("interrupt_approval.jsonl")[0]["id"]
    listed = next(
        r["msg"]["body"]
        for r in oc_records("interrupt_approval.jsonl")
        if r["dir"] == "recv" and route(r["msg"]["path"]) == "permission"
    )
    assert pending in [p["id"] for p in listed]
    late = [
        r["msg"]
        for r in oc_records("interrupt_approval.jsonl")[abort_index("interrupt_approval.jsonl") :]
        if r["dir"] == "recv" and pending in r["msg"]["path"]
    ]
    assert [(m["status"], m["body"]) for m in late] == [(200, True)]
    assert oc_notes("interrupt_approval.jsonl")[0]["late_file_exists"] is False


def test_opencode_abort_during_a_child_lets_the_parent_take_one_more_step():
    root = oc_root("interrupt_child.jsonl")
    events = after_abort("interrupt_child.jsonl")
    errors = [e["properties"]["sessionID"] for e in events if e["type"] == "session.error"]
    assert errors
    assert root not in errors
    first_idle = next(
        i
        for i, e in enumerate(events)
        if e["type"] == "session.idle" and e["properties"]["sessionID"] == root
    )
    parent_text = [
        e
        for e in events[:first_idle]
        if e["type"] == "message.part.delta" and e["properties"]["sessionID"] == root
    ]
    assert parent_text
    assert oc_notes("interrupt_child.jsonl")[0]["child_late_file_exists"] is False


def test_opencode_resume_appends_the_ruleset_and_keeps_the_context():
    sent = next(
        r["msg"]["body"]["permission"]
        for r in oc_records("resume_resumed.jsonl")
        if r["dir"] == "sent" and r["msg"]["method"] == "PATCH"
    )
    echoed = next(
        r["msg"]["body"]["permission"]
        for r in oc_records("resume_resumed.jsonl")
        if r["dir"] == "recv" and r["msg"]["method"] == "PATCH"
    )
    original = next(
        r["msg"]["body"]["permission"]
        for r in oc_records("resume_killed.jsonl")
        if r["dir"] == "sent" and route(r["msg"]["path"]) == "session"
    )
    assert echoed == original + sent
    assert oc_root("resume_killed.jsonl") == oc_root("resume_resumed.jsonl")
    result = oc_notes("resume_resumed.jsonl")[-1]
    assert len(result["model_saw_user_texts"]) == 3
    assert result["model_saw_tool_results"][-1] == "[Tool execution was interrupted]"
    assert result["killed_file_exists"] is False


def test_opencode_post_session_echoes_the_ruleset_it_was_sent():
    records = oc_records("two_turns.jsonl")
    sent = next(
        r["msg"]["body"]
        for r in records
        if r["dir"] == "sent" and route(r["msg"]["path"]) == "session"
    )
    echoed = next(
        r["msg"]["body"]
        for r in records
        if r["dir"] == "recv" and route(r["msg"]["path"]) == "session"
    )
    assert sent["permission"]
    assert echoed["permission"] == sent["permission"]


def test_opencode_always_is_held_in_memory_and_saves_nothing():
    for name in ("always_reply.jsonl", "always_restarted.jsonl"):
        saved = [
            r["msg"]["body"]
            for r in oc_records(name)
            if r["dir"] == "recv" and route(r["msg"]["path"]) == "api permission saved"
        ]
        assert saved == [{"data": []}]
    first = asked("always_reply.jsonl")
    ran = [p["state"]["input"]["command"] for p in tool_parts("always_reply.jsonl", "completed")]
    assert len(first) == 1
    assert ran == ["echo always-one", "echo always-two"]
    assert [r["permission"] for r in asked("always_restarted.jsonl")] == ["bash"]


def child_rulesets(name):
    return [
        e["properties"]["info"]["permission"]
        for e in oc_events(name)
        if e["type"] == "session.created" and e["properties"]["info"].get("parentID")
    ]


def test_opencode_a_child_gets_the_denies_but_not_the_ask_rule():
    root = oc_root("subagent.jsonl")
    children = [
        e["properties"]["info"]
        for e in oc_events("subagent.jsonl")
        if e["type"] == "session.created" and e["properties"]["info"].get("parentID")
    ]
    assert [c["parentID"] for c in children] == [root]
    rules = child_rulesets("subagent.jsonl")[0]
    ask_all = {"permission": "*", "pattern": "*", "action": "ask"}
    assert ask_all not in rules
    assert {"permission": "task", "pattern": "*", "action": "deny"} in rules
    assert {"permission": "webfetch", "pattern": "*", "action": "deny"} in rules
    child_asks = [r["permission"] for r in asked("subagent.jsonl") if r["sessionID"] != root]
    assert child_asks == ["bash", "edit"]


def test_opencode_a_config_allow_reaches_a_childs_bash():
    root = oc_root("subagent_config_allow.jsonl")
    child_asks = [
        r["permission"] for r in asked("subagent_config_allow.jsonl") if r["sessionID"] != root
    ]
    child_bash = [
        p
        for p in tool_parts("subagent_config_allow.jsonl", "completed")
        if p["sessionID"] != root and p["tool"] == "bash"
    ]
    assert child_asks == ["edit"]
    assert len(child_bash) == 1
    stub = [n["stub"] for n in oc_notes("subagent_config_allow.jsonl") if "stub" in n]
    assert stub[0]["password_length"] == 0


def boot(name):
    merged = {}
    for note in oc_notes(name):
        merged.update(note)
    return merged


def test_opencode_first_start_waits_for_the_install_and_offline_does_not():
    first = boot("first_start.jsonl")
    assert first["config_answered_at"] > 60
    assert first["health_answered_at"] < 5
    assert first["home_node_modules"] and first["project_node_modules"]
    for name in ("second_start.jsonl", "offline_start.jsonl", "offline_second_start.jsonl"):
        assert boot(name)["config_answered_at"] < 10
    offline = boot("offline_start.jsonl")
    assert offline["plugin_ready_file"] is True
    assert not offline["home_node_modules"]
    assert "turn_finished_at" in boot("offline_second_start.jsonl")
    for name in ("first_start.jsonl", "offline_start.jsonl"):
        assert boot(name)["direct_connections_outside_loopback"] == []


def test_opencode_a_plugin_throw_reaches_the_model_without_a_request():
    errors = {p["tool"]: p for p in tool_parts("plugins.jsonl", "error")}
    asked_calls = {r["tool"]["callID"] for r in asked("plugins.jsonl")}
    assert set(errors) == {"edit", "bash", "write"}
    assert errors["bash"]["callID"] not in asked_calls
    assert errors["write"]["callID"] not in asked_calls
    assert errors["edit"]["callID"] in asked_calls
    assert "Stand-in citation gate" in errors["edit"]["state"]["error"]
    assert "never allows" in errors["bash"]["state"]["error"]
    assert boot("plugins.jsonl")["planted_exists"] is False


def test_opencode_the_hook_costs_tens_of_milliseconds_a_call():
    spawned = [x["ms"] for x in boot("cost_with_plugin.jsonl")["plugin_log"] if "ms" in x]
    assert len(spawned) == 20
    assert max(spawned) < 200
    slower = (
        boot("cost_with_plugin.jsonl")["turn_seconds"]
        - boot("cost_without_plugin.jsonl")["turn_seconds"]
    )
    assert 0 < slower < 2


def test_opencode_port_line_and_a_second_port():
    lines = [
        r["msg"]["line"]
        for name in ("port_first.jsonl", "port_second.jsonl")
        for r in oc_records(name)
        if r["dir"] == "stdout"
    ]
    assert len(lines) == 2
    ports = [int(line.rsplit(":", 1)[1]) for line in lines]
    assert all(
        line == f"opencode server listening on http://127.0.0.1:{p}"
        for line, p in zip(lines, ports)
    )
    assert ports[0] == 4096
    assert ports[1] != 4096


def test_opencode_auth_is_written_through_the_link():
    result = boot("auth_link.jsonl")
    assert result["link_is_still_a_link"] is True
    assert result["link_target_unchanged"] is True
    assert set(result["before_keys"]) < set(result["after_keys"])
    assert result["mode"] == "0o600"
