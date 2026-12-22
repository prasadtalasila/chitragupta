import json
from pathlib import Path

import pytest

from chitragupta.core.policy.actions import Command, Layout, ReadFile, Search, Tool, WriteFile
from chitragupta.core.policy import opencode_calls as oa
from chitragupta.webapp.agent import _opencode_items as oi
from chitragupta.webapp.agent._codex_messages import OUTPUT_LIMIT
from chitragupta.webapp.agent import _opencode_messages as om
from chitragupta.webapp.agent.adapter import ApprovalRequest, Withdrawn

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads" / "opencode_serve"
ROOT = Path("/project")
SES = "ses_main"


def _layout(root=ROOT, tmp=Path("/nowhere")):
    return Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=tmp / "chitragupta-webapp-abc123",
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=tmp / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        opencode_home=tmp / "share" / "opencode" / "chitragupta-webapp",
    )


def _records(name, root=ROOT):
    text = (FIXTURES / name).read_text(encoding="utf-8").replace(ROOT.as_posix(), root.as_posix())
    return [json.loads(line) for line in text.splitlines()]


def _replay(name, answer=True, reader=None, root=ROOT):
    reader = reader or om.Reader(_layout(root))
    items = []
    for record in _records(name, root):
        message = record["msg"]
        if record["dir"] == "recv" and message["path"] == "/session" and reader.session_id is None:
            reader.session_id = message["body"]["id"]
        if record["dir"] == "sent" and message["path"].endswith("/prompt_async"):
            reader.running = True
        if record["dir"] != "event":
            continue
        for item in reader.read(message):
            items.append(item)
            if isinstance(item, ApprovalRequest) and answer is not None:
                reader.take(item.request, answer)
    return reader, items


def _kinds(items, kind):
    return [i for i in items if isinstance(i, dict) and i["kind"] == kind]


def _of(items, kind):
    return [i for i in items if isinstance(i, kind)]


def test_a_streamed_reply_is_its_deltas_and_the_prompt_is_never_echoed():
    _, items = _replay("two_turns.jsonl")
    text = "".join(i["delta"] for i in _kinds(items, "text"))
    assert text.startswith("Streaming reply in five pieces.")
    assert "PROBE" not in text
    assert len(_kinds(items, "text")) >= 5
    ends = _kinds(items, "turn_end")
    assert [e["stop"] for e in ends] == ["done", "done"]
    assert ends[0]["session_id"].startswith("ses_")


def test_each_tool_call_is_a_command_a_request_and_a_result(tmp_path):
    root = tmp_path / "project"
    notes = (root / "content" / "notes.md").as_posix()
    _, items = _replay("two_turns.jsonl", root=root)
    commands = _kinds(items, "command")
    assert [(c["tool"], c["subject"]) for c in commands] == [
        ("bash", "ls content"),
        ("read", "content/notes.md"),
        ("edit", "content/notes.md"),
    ]
    requests = _of(items, ApprovalRequest)
    assert [r.actions for r in requests] == [
        (Command("ls content"),),
        (ReadFile(notes),),
        (WriteFile(notes),),
    ]
    assert [r.call for r in requests] == [c["call"] for c in commands]
    assert all(r.agent is None for r in requests)
    results = _kinds(items, "result")
    assert [r["ok"] for r in results] == [True, True, True]
    assert results[2]["output"] == "Edit applied successfully."


def test_the_recorded_tools_convert(tmp_path):
    root = tmp_path / "project"
    _, items = _replay("tools.jsonl", root=root)
    replies = _of(items, oi.Reply)
    assert [r.reply for r in replies if r.reply == "once"] == ["once", "once", "once"]
    requests = {r.tool: r for r in _of(items, ApprovalRequest)}
    assert requests["doom_loop"].actions == (Tool("doom_loop"),)
    assert requests["doom_loop"].call is None
    assert requests["todowrite"].actions == (Tool("TodoWrite"),)
    assert requests["skill"].actions == (Tool("Skill"),)
    cds = [r for r in _of(items, ApprovalRequest) if r.tool == "bash"]
    assert Command("cd content && pwd") in [r.action for r in cds]
    searches = [r.actions for r in _of(items, ApprovalRequest) if r.tool in ("glob", "grep")]
    drafts = (root / "content" / "drafts").as_posix()
    assert searches == [(Search(drafts),), (Search(str(root)),)] * 2
    assert _kinds(items, "refusal") == []
    failed = [r for r in _kinds(items, "result") if not r["ok"]]
    assert any("unavailable tool" in r["output"] for r in failed)
    assert any("rule which prevents" in r["output"] for r in failed)
    assert _of(items, oi.Tripped) == []


def test_a_request_before_its_input_is_held_and_released_by_the_input():
    _, items = _replay("tools.jsonl")
    held = _of(items, oi.Held)
    assert held
    released = {r.request for r in _of(items, ApprovalRequest)}
    released |= {r.request for r in _of(items, oi.Reply)}
    assert {h.request for h in held} <= released


def test_a_patch_writes_every_file_it_names():
    _, items = _replay("apply_patch.jsonl")
    (first, *_rest) = [r for r in _of(items, ApprovalRequest) if r.tool == "apply_patch"]
    paths = {a.path for a in first.actions}
    assert {"content/moved.md"} <= paths
    assert all(isinstance(a, WriteFile) for a in first.actions)


def _replay_interrupted(name):
    reader, items = om.Reader(_layout()), []
    for record in _records(name):
        message = record["msg"]
        if record["dir"] == "recv" and message["path"] == "/session":
            reader.session_id = message["body"]["id"]
        if record["dir"] == "sent" and message["path"].endswith("/prompt_async"):
            reader.running = True
        if record["dir"] == "sent" and message["path"].endswith("/abort"):
            items += reader.interrupted()
        if record["dir"] == "event":
            for item in reader.read(message):
                items.append(item)
                if isinstance(item, ApprovalRequest) and _kinds(items, "turn_end"):
                    reader.take(item.request, True)
    return items


def test_an_interrupt_refuses_what_waits_and_the_turn_ends_interrupted():
    items = _replay_interrupted("interrupt_approval.jsonl")
    withdrawn = _of(items, Withdrawn)
    assert [w.by for w in withdrawn] == ["interrupt"]
    assert oi.Reply(withdrawn[0].request, "reject", oi.BY_INTERRUPT) in items
    ends = _kinds(items, "turn_end")
    assert [e["stop"] for e in ends] == ["interrupted", "done"]
    assert not _kinds(items, "error")
    failed = [r for r in _kinds(items, "result") if not r["ok"]]
    assert [r["output"] for r in failed] == [oi.BY_INTERRUPT]


def test_a_streamed_turn_interrupted_ends_once_and_keeps_its_deltas():
    items = _replay_interrupted("interrupt_stream.jsonl")
    assert [e["stop"] for e in _kinds(items, "turn_end")] == ["interrupted", "done"]
    first = "".join(i["delta"] for i in _kinds(items, "text"))
    assert first.startswith("A reply st")
    assert first.count("A reply st") == 1


def test_a_request_between_an_abort_and_the_idle_is_refused_with_no_card():
    reader = om.Reader(_layout(), session_id=SES, running=True)
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    assert reader.interrupted() == []
    found = reader.read(_asked("p1", "c1"))
    assert found[0] == oi.Reply("p1", "reject", oi.BY_INTERRUPT)
    assert found[1]["kind"] == "refusal" and found[1]["by"] == "interrupt"
    assert found[1]["subject"] == "ls"
    (result,) = reader.read(_part("c1", "bash", "error", {"command": "ls"}, error="aborted"))
    assert (result["kind"], result["ok"], result["output"]) == ("result", False, oi.BY_INTERRUPT)
    (end,) = reader.read(_idle())
    assert end["stop"] == "interrupted"
    assert reader.read(_idle()) == []
    assert reader.read(_asked("p2", "c1"))[0] == oi.Reply("p2", "reject", oi.NO_TOOL)


def test_a_subagents_events_name_it():
    reader, items = _replay("subagent.jsonl")
    assert reader.children
    child = next(iter(reader.children))
    agents = {r.agent for r in _of(items, ApprovalRequest)}
    assert child in agents
    assert any(c["agent"] == child for c in _kinds(items, "command"))
    assert [e["agent"] for e in _kinds(items, "turn_end")] == [None]


def test_a_call_the_plugin_refused_is_a_failed_result_and_no_trip():
    _, items = _replay("plugins.jsonl")
    failed = [r for r in _kinds(items, "result") if not r["ok"]]
    assert sum("prototype hook" in r["output"] for r in failed) == 2
    assert any("citation gate" in r["output"] for r in failed)
    assert not _of(items, oi.Tripped)


def _part(call, tool, status, args=None, *, session=SES, output="", error=""):
    state = {"status": status, "input": args or {}}
    state |= {"output": output} if status == "completed" else {}
    state |= {"error": error} if status == "error" else {}
    part = {"type": "tool", "tool": tool, "callID": call, "sessionID": session, "state": state}
    return {"type": "message.part.updated", "properties": {"part": part}}


def _asked(request, call, *, session=SES, permission="bash", patterns=()):
    props = {"id": request, "sessionID": session, "permission": permission}
    props |= {"patterns": list(patterns), "metadata": {}, "always": ["*"]}
    props |= {"tool": {"messageID": "m", "callID": call}} if call is not None else {}
    return {"type": "permission.asked", "properties": props}


def _idle(session=SES):
    return {"type": "session.idle", "properties": {"sessionID": session}}


def _reader():
    return om.Reader(_layout(), session_id=SES, running=True)


def test_a_call_that_completes_without_the_webapps_once_trips_once():
    reader = _reader()
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    assert reader.read(_part("c1", "bash", "completed", {"command": "ls"})) == [oi.Tripped("bash")]
    assert reader.read(_part("c1", "bash", "completed", {"command": "ls"})) == []


def test_a_declined_call_that_completes_anyway_trips():
    reader = _reader()
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    (request,) = reader.read(_asked("p1", "c1"))
    reader.take(request.request, False, "no")
    assert reader.read(_part("c1", "bash", "completed", {"command": "ls"})) == [oi.Tripped("bash")]


def test_an_unknown_tool_trips_once_and_an_empty_call_id_always():
    reader = _reader()
    assert reader.read(_part("c1", "task", "running")) == [oi.Tripped("task")]
    assert reader.read(_part("c1", "task", "completed")) == []
    assert reader.read(_part("", "bash", "completed", {"command": "ls"})) == [oi.Tripped("bash")]
    assert reader.read(_part("", "bash", "completed", {"command": "ls"})) == [oi.Tripped("bash")]


def test_a_request_whose_input_never_comes_is_refused_at_the_limit():
    reader = _reader()
    reader.read(_part("c1", "bash", "pending"))
    assert reader.read(_asked("p1", "c1")) == [oi.Held("p1")]
    reply, error = reader.expire("p1")
    assert reply == oi.Reply("p1", "reject", oi.NO_INPUT)
    assert error["kind"] == "error" and not error["fatal"]
    assert reader.expire("p1") == []
    assert reader.read(_part("c1", "bash", "running", {"command": "ls"})) == [
        {"kind": "command", "seq": 0, "agent": None, "call": "c1", "tool": "bash", "subject": "ls"}
    ]
    (result,) = reader.read(_part("c1", "bash", "error", {"command": "ls"}, error="x"))
    assert (result["call"], result["ok"], result["output"]) == ("c1", False, oi.NO_INPUT)


@pytest.mark.parametrize("args", [None, "not an object"])
def test_a_held_request_whose_running_part_has_no_input_is_refused_not_raised(args):
    reader = _reader()
    reader.read(_part("c1", "bash", "pending"))
    assert reader.read(_asked("p1", "c1")) == [oi.Held("p1")]
    command, reply, error = reader.read(_part("c1", "bash", "running", args))
    assert command["kind"] == "command"
    assert reply == oi.Reply("p1", "reject", oi.NO_INPUT)
    assert error["kind"] == "error" and error["message"] == oi.NO_INPUT
    assert reader.held == {} and reader.pending == {}
    assert reader.expire("p1") == []
    (result,) = reader.read(_part("c1", "bash", "error", error="x"))
    assert (result["call"], result["ok"], result["output"]) == ("c1", False, oi.NO_INPUT)


def test_a_held_request_is_refused_by_an_interrupt():
    reader = _reader()
    reader.read(_part("c1", "bash", "pending"))
    reader.read(_asked("p1", "c1"))
    reply, refusal = reader.interrupted()
    assert reply == oi.Reply("p1", "reject", oi.BY_INTERRUPT)
    assert refusal["by"] == "interrupt" and refusal["subject"] == "bash"
    assert reader.held == {}


def test_a_request_with_no_tool_or_for_a_call_not_seen_is_refused():
    reader = _reader()
    for event in (_asked("p1", None), _asked("p2", "never")):
        reply, error = reader.read(event)
        assert reply.reply == "reject" and reply.message == oi.NO_TOOL
        assert error["kind"] == "error"


def test_a_call_refused_before_decide_is_rejected_and_fails_with_its_message():
    reader = _reader()
    reader.read(_part("c1", "skill", "running", {"name": "customize-opencode"}))
    reply, refusal = reader.read(_asked("p1", "c1", permission="skill"))
    assert reply == oi.Reply("p1", "reject", oa.OWN_SKILL)
    assert refusal["reason"] == "refused" and refusal["subject"] == "customize-opencode"
    (result,) = reader.read(_part("c1", "skill", "error", error="rejected"))
    assert (result["ok"], result["output"]) == (False, oa.OWN_SKILL)
    assert reader.read(_part("c1", "skill", "error", error="rejected"))[-1]["output"] == "rejected"


def test_a_rejected_call_never_announced_fails_with_nothing_said():
    reader = _reader()
    reader.read(_part("c1", "bash", "pending"))
    reader.read(_asked("p1", "c1"))
    reader.interrupted()
    assert reader.read(_part("c1", "bash", "error", error="aborted")) == []


def test_a_call_the_person_denied_fails_with_what_it_was_told():
    reader = _reader()
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    (request,) = reader.read(_asked("p1", "c1"))
    reader.take(request.request, False, "Refused by the person.")
    (result,) = reader.read(_part("c1", "bash", "error", {"command": "ls"}, error="rejected"))
    assert (result["ok"], result["output"]) == (False, "Refused by the person.")


def test_a_writes_request_patterns_are_passed_to_the_actions():
    reader = _reader()
    reader.read(_part("c1", "write", "running", {"filePath": "/project/content/a.md"}))
    (request,) = reader.read(_asked("p1", "c1", permission="edit", patterns=["content/b.md", 3]))
    assert request.actions == (WriteFile("/project/content/a.md"), WriteFile("content/b.md"))


def test_a_question_is_rejected_with_a_refusal():
    reader = _reader()
    event = {"type": "question.asked", "properties": {"id": "q1", "sessionID": SES}}
    reject, refusal = reader.read(event)
    assert reject == oi.RejectQuestion("q1")
    assert refusal["message"] == oi.QUESTION and refusal["by"] == "policy"
    assert reader.read({"type": "question.asked", "properties": {"sessionID": SES}}) == []


def test_another_sessions_events_and_unknown_types_are_ignored():
    reader = _reader()
    assert reader.read(_part("c1", "bash", "running", {"command": "ls"}, session="other")) == []
    assert reader.read(_asked("p1", "c1", session="other")) == []
    assert (
        reader.read({"type": "question.asked", "properties": {"id": "q", "sessionID": "x"}}) == []
    )
    assert reader.read({"type": "session.error", "properties": {"sessionID": "x"}}) == []
    assert reader.read({"type": "plugin.added", "properties": {}}) == []
    assert reader.read("not an event") == []
    assert reader.read(_idle("other")) == []


def test_a_session_error_is_an_error_and_ends_the_turn_in_error():
    reader = _reader()
    event = {
        "type": "session.error",
        "properties": {
            "sessionID": SES,
            "error": {"name": "APIError", "data": {"message": "down"}},
        },
    }
    (error,) = reader.read(event)
    assert "down" in error["message"] and not error["fatal"]
    bare = {"type": "session.error", "properties": {"sessionID": SES, "error": {}}}
    assert "no reason given" in reader.read(bare)[0]["message"]
    (end,) = reader.read(_idle())
    assert end["stop"] == "error"


def test_an_idle_with_no_turn_running_is_dropped():
    reader = om.Reader(_layout(), session_id=SES)
    assert reader.read(_idle()) == []


def _text_part(part, *, message="m1", text="", end=False, synthetic=False, kind="text"):
    found = {"id": part, "messageID": message, "sessionID": SES, "type": kind, "text": text}
    found |= {"time": {"start": 1, "end": 2}} if end else {"time": {"start": 1}}
    found |= {"synthetic": True} if synthetic else {}
    return {"type": "message.part.updated", "properties": {"part": found}}


def _assistant(message="m1"):
    info = {"id": message, "sessionID": SES, "role": "assistant"}
    return {"type": "message.updated", "properties": {"info": info}}


def test_a_text_part_with_no_deltas_is_sent_whole_and_others_are_dropped():
    reader = _reader()
    reader.read(_assistant())
    assert reader.read(_text_part("t1", text="Hello", end=True)) == [
        {"kind": "text", "seq": 0, "agent": None, "delta": "Hello"}
    ]
    assert reader.read(_text_part("t2", text="x", end=True, synthetic=True)) == []
    assert reader.read(_text_part("t3", text="x", end=True, kind="reasoning")) == []
    assert reader.read(_text_part("t4", message="user", text="x", end=True)) == []
    assert reader.read(_text_part("t5", text="", end=True)) == []
    delta = {
        "type": "message.part.delta",
        "properties": {"sessionID": SES, "partID": "t9", "field": "text", "delta": "r"},
    }
    assert reader.read(delta) == []


def test_a_long_output_is_clipped():
    reader = _reader()
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    (request,) = reader.read(_asked("p1", "c1"))
    reader.take(request.request, True)
    (result,) = reader.read(_part("c1", "bash", "completed", {"command": "ls"}, output="é" * 20000))
    assert result["truncated"] and len(result["output"].encode()) <= OUTPUT_LIMIT


def test_taking_a_request_twice_answers_once():
    reader = _reader()
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    (request,) = reader.read(_asked("p1", "c1"))
    assert reader.take("p1", True) == "p1"
    assert reader.take("p1", True) is None


def test_a_lost_server_withdraws_its_requests_and_ends_the_turn():
    reader = _reader()
    reader.read(_part("c1", "bash", "running", {"command": "ls"}))
    reader.read(_asked("p1", "c1"))
    assert reader.lost("error") == [Withdrawn("p1", "closed"), reader.turn_end("error")]
    assert reader.lost("error") == []


@pytest.mark.parametrize(
    "tool, args, expected",
    [
        ("bash", {"command": "ls"}, "ls"),
        ("read", {"filePath": "/project/content/a.md"}, "content/a.md"),
        ("glob", {"pattern": "*.md", "path": "/project/content"}, "*.md in content"),
        ("grep", {"pattern": "x"}, "x"),
        ("apply_patch", {"patchText": "*** Begin Patch\n*** Add File: a.md\n"}, "a.md"),
        ("apply_patch", {"patchText": "nonsense"}, "apply_patch"),
        ("skill", {"name": "survey-writer"}, "survey-writer"),
        ("todowrite", {}, "todowrite"),
    ],
)
def test_the_subject_names_the_call(tmp_path, tool, args, expected):
    root = tmp_path / "project"
    args = {key: value.replace(ROOT.as_posix(), root.as_posix()) for key, value in args.items()}
    assert oi.subject(tool, args, root) == expected


@pytest.mark.parametrize("named", [str, Path.as_posix])
def test_a_path_under_the_root_is_shown_relative_in_either_separator(tmp_path, named):
    root = tmp_path / "project"
    path = named(root / "content" / "a.md")
    assert oi.subject("read", {"filePath": path}, root) == "content/a.md"


def test_a_part_in_a_state_it_does_not_know_is_announced_and_nothing_more():
    reader = _reader()
    (command,) = reader.read(_part("c1", "bash", "queued"))
    assert command["kind"] == "command" and command["subject"] == "bash"
    assert reader.read(_part("c1", "bash", "queued")) == []


@pytest.mark.parametrize("info", [{"sessionID": "ses_kid"}, {"summary": True}])
def test_a_childs_or_a_summarys_model_is_not_reported(info):
    reader = om.Reader(_layout(), session_id=SES)
    reader.children.add("ses_kid")
    ran = {"id": "m", "sessionID": SES, "role": "assistant", "providerID": "p", "modelID": "x"}
    event = {"type": "message.updated", "properties": {"info": ran | info}}
    assert reader.read(event) == []
