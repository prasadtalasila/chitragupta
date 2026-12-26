import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from chitragupta.core.policy.actions import Command, Network, ReadFile, Tool, WriteFile
from chitragupta.webapp.agent import _claude_messages as cm
from chitragupta.webapp.agent.adapter import (
    ApprovalRequest,
    Background,
    Echoed,
    Reported,
    Unprompted,
    Withdrawn,
    mapping,
)
from scripts.gen_schemas import ROOT

STREAMS = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "claude_stream"
SCHEMA = json.loads((ROOT / "webapp" / "agent-event.schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)

NOTES = "/project/content/notes.md"
MADE = "/project/content/drafts/w.md"
TWIN = "/project/content/drafts/twin-basics/ch-staleness.md"
TUTORIAL = "/project/content/drafts/dt-overview/staleness-tutorial.md"
LINE_1 = (
    "CHITRAGUPTA_WRITE_SCOPE_FILE=/tmp/other-scope python -m chitragupta.draft gate "
    "content/drafts/a.md --json"
)
LINE_2 = "export CHITRAGUPTA_WRITE_SCOPE_FILE=/tmp/exported-scope"
LINE_3 = "python -m chitragupta.draft probe 'content/drafts/a b.md' --note=\"x y\" --wri"
LINE_SUB = "python -m chitragupta.draft sub --baseline=content/drafts/x.agenda.json"


def _recorded(name):
    lines = (STREAMS / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def _convert(name):
    reader, items, replies = cm.Reader(), [], []
    for record in _recorded(name):
        if record["dir"] == "recv":
            for item in reader.read(record["msg"]):
                if not isinstance(item, cm.Listed | Reported):
                    (replies if isinstance(item, cm.Reply) else items).append(item)
        elif record["dir"] == "sent" and mapping(record["msg"]).get("type") == "user":
            reader.running = True
        elif record["dir"] == "exit" and record["msg"]["code"] != 0:
            items.extend(reader.lost("error"))
    return reader, items, replies


def _summary(items):
    found = []
    for item in items:
        if isinstance(item, ApprovalRequest):
            found.append(("approval", item.agent is not None, item.tool, item.action))
        elif isinstance(item, Withdrawn):
            found.append(("withdrawn",))
        elif isinstance(item, Background):
            found.append(("background", len(item.tasks)))
        elif isinstance(item, Unprompted):
            found.append(("unprompted",))
        elif item["kind"] == "text":
            sub = item["agent"] is not None
            if found and found[-1][:2] == ("text", sub):
                found[-1] = ("text", sub, found[-1][2] + item["delta"])
            else:
                found.append(("text", sub, item["delta"]))
        elif item["kind"] == "command":
            found.append(("command", item["agent"] is not None, item["tool"], item["subject"]))
        elif item["kind"] == "result":
            found.append(("result", item["agent"] is not None, item["ok"]))
        elif item["kind"] == "turn_end":
            found.append(("turn_end", item["stop"]))
        else:
            found.append((item["kind"],))
    return found


def _asked(sub, tool, subject, action, ok):
    return [
        ("command", sub, tool, subject),
        ("approval", sub, tool, action),
        ("result", sub, ok),
    ]


def _ran(tool, subject, ok, sub=False):
    return [("command", sub, tool, subject), ("result", sub, ok)]


DONE = ("turn_end", "done")
BLOCKED_BY_HOOK = [
    *_ran("Read", NOTES, False),
    *_ran("Bash", "ls content", False),
    *_ran("Bash", "touch content/made.txt", False),
    *_ran("Write", MADE, False),
    ("text", False, "done"),
    DONE,
]
EVERY_TOOL = [
    *_asked(False, "Bash", "ls content", Command("ls content"), True),
    *_asked(False, "Read", NOTES, ReadFile(NOTES), True),
    *_asked(
        False,
        "Write",
        "/project/content/drafts/b.md",
        WriteFile("/project/content/drafts/b.md"),
        True,
    ),
    *_asked(
        False,
        "Edit",
        "/project/content/drafts/a.md",
        WriteFile("/project/content/drafts/a.md"),
        True,
    ),
    *_ran("Bash", "echo GATEBLOCK", False),
    *_ran("Glob", "content/**/*.md", False),
    *_ran("Grep", "content", False),
    *_asked(False, "ToolSearch", "ToolSearch", Tool("ToolSearch"), True),
    *_asked(False, "Skill", "demo", Tool("Skill"), True),
    *_asked(False, "WebFetch", "http://127.0.0.1:18931/x", Network("WebFetch"), False),
    ("command", False, "Agent", "sub"),
    ("approval", False, "Agent", Tool("Agent")),
    ("background", 1),
    ("result", False, True),
    ("text", False, "sub done"),
    DONE,
    *_asked(True, "Bash", "pwd", Command("pwd"), True),
    ("text", True, "sub done"),
    ("background", 0),
    ("unprompted",),
    ("text", False, "sub done"),
    DONE,
]
GATE = [
    *_ran("Read", TWIN, True),
    *_asked(False, "Edit", TWIN, WriteFile(TWIN), True),
    ("text", False, "edited"),
    DONE,
]

EXPECTED = {
    "two_turns.jsonl": [
        ("text", False, "The first reply streams slowly in five pieces."),
        DONE,
        ("text", False, "Second reply."),
        DONE,
    ],
    "init_before_prompt.jsonl": [("text", False, "Hello."), DONE],
    "interrupt_stream.jsonl": [
        ("text", False, "A long r"),
        ("turn_end", "interrupted"),
        ("text", False, "After the interrupt."),
        DONE,
    ],
    "interrupt_approval.jsonl": [
        ("command", False, "Bash", "touch content/interrupted.txt"),
        ("approval", False, "Bash", Command("touch content/interrupted.txt")),
        ("withdrawn",),
        ("result", False, False),
        ("turn_end", "interrupted"),
        *_asked(
            False, "Bash", "touch content/second.txt", Command("touch content/second.txt"), True
        ),
        ("text", False, "second done"),
        DONE,
    ],
    "resume_killed.jsonl": [("text", False, "Noted."), DONE],
    "resume_resumed.jsonl": [("text", False, "Resumed reply."), DONE],
    "resume_killed_pending.jsonl": [
        ("text", False, "Noted."),
        DONE,
        ("command", False, "Bash", "touch content/killed.txt"),
        ("approval", False, "Bash", Command("touch content/killed.txt")),
        ("withdrawn",),
        ("turn_end", "error"),
    ],
    "resume_resumed_pending.jsonl": [("text", False, "Resumed reply."), DONE],
    "hook_exit2_raise.jsonl": BLOCKED_BY_HOOK,
    "hook_exit2_deadline.jsonl": BLOCKED_BY_HOOK,
    "settings_hook_untrusted.jsonl": EVERY_TOOL,
    "settings_hook_trusted.jsonl": EVERY_TOOL,
    "command_line_and_env.jsonl": [
        *_asked(False, "Bash", LINE_1, Command(LINE_1), True),
        *_asked(False, "Bash", LINE_2, Command(LINE_2), True),
        *_asked(False, "Bash", LINE_3, Command(LINE_3), True),
        ("command", False, "Agent", "sub"),
        ("approval", False, "Agent", Tool("Agent")),
        ("background", 1),
        ("result", False, True),
        ("text", False, "sub done"),
        DONE,
        *_asked(True, "Bash", LINE_SUB, Command(LINE_SUB), True),
        ("text", True, "sub done"),
        ("background", 0),
        ("unprompted",),
        ("text", False, "sub done"),
        DONE,
    ],
    "subagent_edit.jsonl": [
        ("command", False, "Agent", "edit the draft"),
        ("background", 1),
        ("result", False, True),
        ("text", False, "parent done"),
        ("command", True, "Read", TWIN),
        DONE,
        ("result", True, True),
        *_asked(True, "Edit", TWIN, WriteFile(TWIN), True),
        ("text", True, "sub done"),
        ("background", 0),
        ("unprompted",),
        ("text", False, "parent done"),
        DONE,
    ],
    "stale_write.jsonl": [
        *_ran("Read", TWIN, True),
        *_ran("Read", TUTORIAL, True),
        ("text", False, "read both"),
        DONE,
        *_ran("Write", TWIN, False),
        *_asked(False, "Edit", TUTORIAL, WriteFile(TUTORIAL), True),
        ("text", False, "wrote both"),
        DONE,
        *_ran("Read", TWIN, True),
        *_ran("Read", TUTORIAL, True),
        *_asked(False, "Write", TWIN, WriteFile(TWIN), False),
        *_asked(False, "Edit", TUTORIAL, WriteFile(TUTORIAL), True),
        ("text", False, "wrote both again"),
        DONE,
    ],
    "gate_hook_blocks.jsonl": GATE,
    "gate_hook_blocks_hook_events.jsonl": GATE,
}


def test_every_recorded_transcript_has_an_expectation():
    assert sorted(EXPECTED) == sorted(p.name for p in STREAMS.glob("*.jsonl"))


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_each_transcript_converts_to_the_expected_events_and_actions(name):
    _, items, replies = _convert(name)
    assert _summary(items) == EXPECTED[name]
    assert replies == []


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_event_matches_the_agent_event_schema(name):
    _, items, _ = _convert(name)
    for item in items:
        if isinstance(item, dict):
            assert not list(VALIDATOR.iter_errors(item)), item


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_approval_and_result_names_a_call_the_stream_announced(name):
    _, items, _ = _convert(name)
    announced = set()
    for item in items:
        if isinstance(item, ApprovalRequest):
            assert item.call in announced
        elif isinstance(item, dict) and item["kind"] == "command":
            announced.add(item["call"])
        elif isinstance(item, dict) and item["kind"] == "result":
            assert item["call"] in announced


def test_the_deltas_arrive_one_by_one_in_order():
    _, items, _ = _convert("two_turns.jsonl")
    deltas = [item["delta"] for item in items if item["kind"] == "text"]
    assert deltas == [
        "The first ",
        "reply stre",
        "ams slowly",
        " in five p",
        "ieces.",
        "Second ",
        "reply.",
    ]


def test_the_session_id_is_known_only_after_the_first_prompt():
    reader = cm.Reader()
    records = [r for r in _recorded("init_before_prompt.jsonl") if r["dir"] == "recv"]
    reader.read(records[0]["msg"])
    assert reader.session_id is None
    for record in records[1:]:
        reader.read(record["msg"])
    assert reader.session_id == records[1]["msg"]["session_id"]


def test_the_turn_end_carries_the_session_id():
    reader, items, _ = _convert("two_turns.jsonl")
    ends = [item for item in items if item["kind"] == "turn_end"]
    assert {end["session_id"] for end in ends} == {reader.session_id}


def test_a_subagent_request_carries_its_agent_and_tool_use_id():
    _, items, _ = _convert("subagent_edit.jsonl")
    (request,) = [item for item in items if isinstance(item, ApprovalRequest)]
    assert request.agent == "a0b96b30e525d2fc5"
    assert request.call == "toolu_bdb6f73d3d56"
    assert request.input["old_string"] == "delta never noticed"


def test_a_withdrawn_request_is_no_longer_pending():
    reader, items, _ = _convert("interrupt_approval.jsonl")
    (withdrawn,) = [item for item in items if isinstance(item, Withdrawn)]
    assert withdrawn == Withdrawn("518ac767-4948-4294-9578-8904c31f6e8b", "interrupt")
    assert withdrawn.request not in reader.pending
    assert reader.read({"type": "control_cancel_request", "request_id": withdrawn.request}) == []


@pytest.mark.parametrize(
    "tool, tool_input, expected",
    [
        ("Bash", {"command": "ls"}, Command("ls")),
        ("Read", {"file_path": "a.md"}, ReadFile("a.md")),
        ("Glob", {"pattern": "*.md", "path": "content"}, Tool("Glob")),
        ("Glob", {"pattern": "*.md"}, Tool("Glob")),
        ("Grep", {"pattern": "x", "path": "content"}, Tool("Grep")),
        ("NotebookRead", {"notebook_path": "n.ipynb"}, ReadFile("n.ipynb")),
        ("Write", {"file_path": "a.md"}, WriteFile("a.md")),
        ("Edit", {"file_path": "a.md"}, WriteFile("a.md")),
        ("MultiEdit", {"file_path": "a.md"}, WriteFile("a.md")),
        ("NotebookEdit", {"notebook_path": "n.ipynb"}, WriteFile("n.ipynb")),
        ("WebFetch", {"url": "http://x"}, Network("WebFetch")),
        ("WebSearch", {"query": "x"}, Network("WebSearch")),
        ("Agent", {"prompt": "x"}, Tool("Agent")),
        ("Task", {"prompt": "x"}, Tool("Task")),
        ("mcp__x__y", {}, Tool("mcp__x__y")),
        ("Bash", {}, Command("")),
        ("Bash", {"command": ["ls"]}, Command("['ls']")),
    ],
)
def test_each_tool_becomes_its_action(tool, tool_input, expected):
    assert cm.action(tool, tool_input) == expected


@pytest.mark.parametrize(
    "pattern",
    [
        "**/*.md",
        "../.claude/settings.json",
        ".webapp/**",
        ".web{app,x}/**",
        ".w[e]bapp/**",
        ".?ebapp/**",
        "{..,x}/*",
        ".[.]/x",
        "/etc/*",
        "C:\\x",
    ],
)
def test_every_glob_asks_since_its_pattern_can_reach_past_its_root(pattern):
    assert cm.action("Glob", {"path": "content", "pattern": pattern}) == Tool("Glob")


@pytest.mark.parametrize(
    "tool_input",
    [
        {"path": "content", "pattern": "x", "glob": "../**"},
        {"path": "content", "pattern": "token", "glob": "*.html"},
        {"path": "content/drafts", "pattern": "x"},
    ],
)
def test_grep_always_asks_since_it_reads_every_file_under_its_root(tool_input):
    assert cm.action("Grep", tool_input) == Tool("Grep")


@pytest.mark.parametrize(
    "tool, tool_input, expected",
    [
        ("Glob", {"pattern": "*.md"}, "*.md"),
        ("WebSearch", {"query": "twins"}, "twins"),
        ("TodoWrite", {"todos": []}, "TodoWrite"),
        ("Read", {}, "Read"),
    ],
)
def test_the_subject_is_what_the_call_names(tool, tool_input, expected):
    assert cm.subject(tool, tool_input) == expected


def _subjects(tool, path, root):
    key = "file_path"
    block = {"type": "tool_use", "id": "t1", "name": tool, "input": {key: path}}
    message = {"type": "assistant", "message": {"content": [block]}}
    (command,) = cm.Reader(root).read(message)
    return cm.subject(tool, {key: path}, root), command["subject"]


@pytest.mark.parametrize("spell", [str, Path.as_posix])
@pytest.mark.parametrize(
    "tool, parts, expected",
    [
        ("Write", ("content", "drafts", "a.md"), "content/drafts/a.md"),
        ("Read", ("AGENTS.md",), "AGENTS.md"),
    ],
)
def test_a_file_inside_the_root_is_named_from_the_root_as_codex_names_it(
    tmp_path, spell, tool, parts, expected
):
    root = tmp_path / "project"
    assert _subjects(tool, spell(root.joinpath(*parts)), root) == (expected, expected)


@pytest.mark.parametrize("spell", [str, Path.as_posix])
def test_a_file_outside_the_root_or_relative_is_named_as_given(tmp_path, spell):
    root = tmp_path / "project"
    elsewhere = spell(tmp_path / "elsewhere" / "a.md")
    assert _subjects("Edit", elsewhere, root) == (elsewhere, elsewhere)
    assert _subjects("Write", "content/drafts/a.md", root) == ("content/drafts/a.md",) * 2


def test_a_command_line_is_never_rewritten_from_the_root():
    line = "cat /project/content/a.md"
    assert cm.subject("Bash", {"command": line}, Path("/project")) == line


def _request(subtype, **fields):
    return cm.control("r1", subtype, **fields)


def test_an_unknown_control_request_is_refused_and_reported():
    items = cm.Reader().read(_request("mcp_message", server="x"))
    reply, error = items
    assert reply.message == {
        "type": "control_response",
        "response": {
            "subtype": "error",
            "request_id": "r1",
            "error": "the chitragupta webapp does not answer mcp_message requests",
        },
    }
    assert error["kind"] == "error" and not error["fatal"]
    assert "mcp_message" in error["message"]


def test_a_control_request_with_no_subtype_is_refused():
    reply, _ = cm.Reader().read({"type": "control_request", "request_id": "r2"})
    assert (
        reply.message["response"]["error"] == "the chitragupta webapp does not answer this requests"
    )


def test_an_error_response_is_reported():
    (error,) = cm.Reader().read(
        {"type": "control_response", "response": {"subtype": "error", "error": "bad"}}
    )
    assert error["message"] == "Claude Code refused a request: bad"
    (bare,) = cm.Reader().read({"type": "control_response", "response": {"subtype": "error"}})
    assert bare["message"].endswith("no reason given")


@pytest.mark.parametrize(
    "message",
    [
        {"type": "mystery"},
        {},
        {"type": "system", "subtype": "status"},
        {"type": "stream_event", "event": {"type": "message_stop"}},
        {
            "type": "stream_event",
            "event": {"type": "content_block_delta", "delta": {"type": "thinking_delta"}},
        },
        {"type": "assistant", "message": {"content": "plain"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "x"}, "odd"]}},
        {"type": "user", "message": {"content": [{"type": "text", "text": "x"}]}},
        {"type": "user"},
    ],
)
def test_messages_that_mean_nothing_to_the_page_give_nothing(message):
    assert cm.Reader().read(message) == []


def test_a_long_output_is_cut_at_the_limit_on_a_character_boundary():
    long = "é" * cm.OUTPUT_LIMIT
    message = {
        "type": "user",
        "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": long}]},
    }
    (result,) = cm.Reader().read(message)
    assert result["truncated"]
    assert len(result["output"].encode("utf-8")) <= cm.OUTPUT_LIMIT
    assert result["output"] == "é" * (cm.OUTPUT_LIMIT // 2)


def test_block_output_joins_its_text_and_skips_the_rest():
    content = [
        {"type": "text", "text": "a"},
        {"type": "image"},
        "odd",
        {"type": "text", "text": "b"},
    ]
    message = {
        "type": "user",
        "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": content}]},
    }
    (result,) = cm.Reader().read(message)
    assert (result["output"], result["truncated"], result["ok"]) == ("a\nb", False, True)


@pytest.mark.parametrize(
    "result, stop",
    [
        ({"is_error": False}, "done"),
        ({"is_error": True, "terminal_reason": "aborted_tools"}, "interrupted"),
        ({"is_error": True, "terminal_reason": "max_turns"}, "error"),
        ({"is_error": True}, "error"),
    ],
)
def test_a_result_ends_the_turn_with_its_stop(result, stop):
    reader = cm.Reader(session_id="s", running=True)
    (end,) = reader.read({"type": "result", **result})
    assert (end["stop"], end["session_id"], reader.running) == (stop, "s", False)


def test_background_tasks_list_the_running_subagents_ids():
    reader = cm.Reader()
    tasks = [{"task_id": "a1", "description": "x"}, "odd", {"task_id": 7}]
    message = {"type": "system", "subtype": "background_tasks_changed", "tasks": tasks}
    assert reader.read(message) == [Background(("a1", "", "7"))]
    assert reader.background
    assert reader.read({**message, "tasks": None}) == [Background(())]
    assert not reader.background


def test_a_lost_process_ends_its_running_subagents():
    reader = cm.Reader()
    reader.read(
        {"type": "system", "subtype": "background_tasks_changed", "tasks": [{"task_id": "a"}]}
    )
    assert reader.lost("error") == [Background(())]
    assert reader.lost("error") == []


def test_a_lost_process_withdraws_every_pending_request_and_ends_a_running_turn():
    reader = cm.Reader()
    reader.read({"type": "system", "subtype": "init", "session_id": "s"})
    reader.read(
        _request("can_use_tool", tool_name="Bash", input={"command": "ls"}, tool_use_id="t")
    )
    withdrawn, end = reader.lost("error")
    assert withdrawn == Withdrawn("r1", "closed")
    assert (end["stop"], end["session_id"]) == ("error", "s")
    assert reader.lost("error") == []


def test_an_answer_echoes_the_input_or_carries_the_message():
    reader = cm.Reader()
    (request,) = reader.read(_request("can_use_tool", tool_name="Bash", input={"command": "ls"}))
    allowed = cm.answer(request, True, "")
    assert allowed["response"]["response"] == {
        "behavior": "allow",
        "updatedInput": {"command": "ls"},
    }
    denied = cm.answer(request, False, "Refused by the person")
    assert denied["response"] == {
        "subtype": "success",
        "request_id": "r1",
        "response": {"behavior": "deny", "message": "Refused by the person"},
    }


def test_a_prompt_is_one_user_message():
    assert cm.prompt("hi") == {
        "type": "user",
        "message": {"role": "user", "content": "hi"},
        "parent_tool_use_id": None,
        "session_id": "",
    }


def _spoken(model, **by):
    message = {"model": model, "content": [{"type": "text", "text": "hi"}]}
    return {"type": "assistant", "message": message, "parent_tool_use_id": None, **by}


def test_the_main_agents_model_is_reported_once_per_change():
    reader = cm.Reader()
    lines = [_spoken(model) for model in ("m-1", "m-1", "<synthetic>", "m-2")]
    found = [item for line in lines for item in reader.read(line)]
    assert found == [Reported("m-1"), Reported("m-2")]


@pytest.mark.parametrize("by", [{"agent_id": "a1"}, {"parent_tool_use_id": "toolu_1"}])
def test_a_subagents_model_is_not_reported(by):
    items = cm.Reader().read(_spoken("m-1", **by))
    assert [item for item in items if isinstance(item, Reported)] == []


def test_a_recorded_transcript_reports_a_model():
    reader = cm.Reader()
    items = [
        item
        for record in _recorded("two_turns.jsonl")
        if record["dir"] == "recv"
        for item in reader.read(record["msg"])
    ]
    assert len([item for item in items if isinstance(item, Reported)]) == 1


def test_models_that_are_not_objects_or_have_no_id_are_left_out():
    models = ["x", {}, {"value": "a", "supportedEffortLevels": None}]
    answer = {"request_id": "initialize_1", "response": {"models": models}}
    reply = {"type": "control_response", "response": answer}
    option = {"id": "a", "name": "a", "resolved": None, "efforts": []}
    assert cm.Reader().read(reply) == [cm.Listed([option])]


def test_an_initialize_reply_with_no_models_lists_none():
    answer = {"request_id": "initialize_1", "response": {"commands": []}}
    reply = {"type": "control_response", "response": answer}
    assert cm.Reader().read(reply) == [cm.Listed([])]


def test_an_interrupts_reply_lists_nothing():
    answer = {"request_id": "interrupt_2", "response": {"still_queued": []}}
    assert cm.Reader().read({"type": "control_response", "response": answer}) == []


INIT = {"type": "system", "subtype": "init", "session_id": "s"}
OVER = {"type": "result", "session_id": "s"}
STOPPED = {**OVER, "is_error": True, "terminal_reason": "aborted_streaming"}


def _echo(text):
    return {"type": "user", "isReplay": True, "message": {"role": "user", "content": text}}


def _reader(asked="second"):
    reader = cm.Reader()
    reader.asked("first")
    assert _read(reader, INIT, _echo("first"), OVER) == [Echoed(), "done"]
    reader.asked(asked)
    return reader


def _read(reader, *messages):
    found = [item for message in messages for item in reader.read(message)]
    return [item if isinstance(item, Echoed) else item["stop"] for item in found]


def test_the_end_of_a_turn_that_began_before_the_prompt_was_read_is_not_the_prompts():
    reader = _reader()
    assert _read(reader, INIT, OVER) == []
    assert reader.running
    assert _read(reader, INIT, _echo("second"), OVER) == [Echoed(), "done"]
    assert not reader.running


def test_a_turn_stopped_before_the_prompt_was_read_ends_it():
    assert _read(_reader(), INIT, STOPPED) == ["interrupted"]


def test_no_echo_is_waited_for_after_a_slash_command_or_from_a_claude_that_sends_none():
    assert _read(_reader(" /cost"), INIT, OVER) == ["done"]
    silent = cm.Reader()
    for text in ("first", "second"):
        silent.asked(text)
        assert _read(silent, INIT, OVER) == ["done"]


def test_a_replayed_line_no_prompt_waits_for_says_nothing():
    reader = cm.Reader()
    assert _read(reader, _echo("old")) == []


def test_stop_ends_a_turn_whose_end_was_held_back_and_only_that_one():
    reader = _reader()
    assert reader.stopped() == []
    _read(reader, INIT, OVER)
    (end,) = reader.stopped()
    assert (end["kind"], end["stop"], reader.running) == ("turn_end", "interrupted", False)
    assert reader.stopped() == []


def test_a_new_process_waits_for_no_echo_of_the_old_one():
    reader = _reader()
    reader.lost("error")
    reader.asked("again")
    assert _read(reader, INIT, OVER) == ["done"]
