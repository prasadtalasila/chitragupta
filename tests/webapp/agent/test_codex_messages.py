import json
import os
import shutil
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy.actions import Command, Layout, Network, Tool, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ
from chitragupta.webapp.agent import _codex_messages as cx
from chitragupta.webapp.agent import _codex_shell as shell
from chitragupta.webapp.agent._codex_calls import REFUSED
from chitragupta.webapp.agent._codex_values import OUTPUT_LIMIT
from chitragupta.webapp.agent.adapter import ApprovalRequest, Background, Withdrawn

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "harness_payloads"
CODEX = FIXTURES / "codex_app_server"
ROOT = Path("/project")
REAL_TRUSTED = shell.trusted
POSIX = pytest.mark.skipif(sys.platform == "win32", reason="the login shell is the POSIX account's")


def _replayed(name, root=ROOT):
    reader, found = cx.Reader(root), []
    text = (CODEX / name).read_text(encoding="utf-8").replace(ROOT.as_posix(), root.as_posix())
    for line in text.splitlines():
        record = json.loads(line)
        message = record["msg"]
        if record["dir"] == "recv" and "method" in message:
            if reader.thread_id is None and message["method"] == "thread/started":
                reader.thread_id = message["params"]["thread"]["id"]
            read = reader.request if "id" in message else reader.notification
            found += read(message)
        decision = (message.get("result") or {}).get("decision")
        if record["dir"] == "sent" and decision:
            reader.take(f"{reader.generation}.{message['id']}", decision == "accept")
    return reader, found


def _events(items, kind=None):
    return [i for i in items if isinstance(i, dict) and kind in (None, i["kind"])]


def _requests(items):
    return [i for i in items if isinstance(i, ApprovalRequest)]


def test_the_wrapped_line_is_unwrapped_and_cwd_elsewhere_is_named():
    _, items = _replayed("command_and_patch.jsonl")
    commands = [r.action for r in _requests(items) if r.tool == "shell"]
    assert commands == [
        Command("cat content/drafts/dt-overview/survey.md"),
        Command("cd /project/content/drafts && ls"),
        Command("cd /project/content && pwd"),
    ]


def test_each_patch_names_its_paths_from_item_started():
    _, items = _replayed("command_and_patch.jsonl")
    patches = [r.actions for r in _requests(items) if r.tool == "apply_patch"]
    drafts = "/project/content/drafts"
    assert patches == [
        (WriteFile(f"{drafts}/new-a.md"),),
        (WriteFile(f"{drafts}/new-a.md"),),
        (WriteFile(f"{drafts}/new-a.md"), WriteFile(f"{drafts}/new-b.md")),
        (WriteFile(f"{drafts}/new-b.md"),),
        (WriteFile(f"{drafts}/two-a.md"), WriteFile("/project/content/notes-two.md")),
    ]
    assert all(r.action == r.actions[0] and r.agent is None for r in _requests(items))


def test_the_calls_become_command_and_result_events(tmp_path):
    _, items = _replayed("command_and_patch.jsonl", tmp_path / "project")
    commands = _events(items, "command")
    assert [(c["tool"], c["subject"]) for c in commands][:2] == [
        ("shell", "cat content/drafts/dt-overview/survey.md"),
        ("shell", "ls"),
    ]
    assert commands[-1]["subject"] == "content/drafts/two-a.md, content/notes-two.md"
    results = _events(items, "result")
    assert len(results) == 8 and all(r["ok"] for r in results)
    assert results[1]["output"] == "dt-overview\ntwin-basics\n"
    assert results[-1]["output"] == "content/drafts/two-a.md\ncontent/notes-two.md"
    assert {r["call"] for r in results} == {c["call"] for c in commands}


def test_a_declined_call_gives_a_failed_result_as_claude_codes_does():
    _, items = _replayed("decline.jsonl")
    assert len(_requests(items)) == 2
    results = _events(items, "result")
    assert [(r["ok"], r["output"]) for r in results] == [(False, REFUSED)] * 2
    assert {r["call"] for r in results} == {r.call for r in _requests(items)}


def test_deltas_stream_and_a_streamed_message_is_not_repeated():
    _, items = _replayed("two_turns.jsonl")
    texts = _events(items, "text")
    assert len(texts) > 2 and all(t["agent"] is None for t in texts)
    ends = _events(items, "turn_end")
    assert [e["stop"] for e in ends] == ["done", "done"]


def test_a_whole_message_without_deltas_is_sent_once():
    reader = cx.Reader(ROOT, thread_id="t")
    done = {"type": "agentMessage", "id": "m1", "text": "whole"}
    found = reader.notification(
        {"method": "item/completed", "params": {"item": done, "threadId": "t"}}
    )
    assert [e["delta"] for e in found] == ["whole"]
    empty = {"type": "agentMessage", "id": "m2", "text": ""}
    assert reader.notification({"method": "item/completed", "params": {"item": empty}}) == []


def test_an_interrupted_turn_ends_interrupted():
    reader, items = _replayed("interrupt_approval.jsonl")
    assert [e["stop"] for e in _events(items, "turn_end")] == ["interrupted", "done"]
    assert reader.running is False


def test_a_subagents_calls_carry_its_thread_and_spawn_shows_as_agent():
    reader, items = _replayed("subagent_v1.jsonl")
    spawn = next(c for c in _events(items, "command") if c["tool"] == "Agent")
    assert spawn["agent"] is None and spawn["subject"].startswith("child task")
    (request,) = _requests(items)
    assert request.agent and request.agent != reader.thread_id
    assert request.action == Command("python3 -m chitragupta.draft child")
    assert [e["agent"] for e in _events(items, "turn_end")] == [None]


def test_a_spawned_agent_runs_in_the_background_until_its_turn_completes():
    reader, items = _replayed("subagent_v1.jsonl")
    (request,) = _requests(items)
    found = [i for i in items if isinstance(i, Background) or i is request]
    assert found == [Background((request.agent,)), request, Background(())]
    assert items.index(found[0]) < items.index(_events(items, "turn_end")[0])


def test_a_lost_process_ends_its_spawned_agents():
    reader = cx.Reader(ROOT, thread_id="t")
    started = {"threadId": "sub", "turn": {"status": "inProgress"}}
    reader.notification({"method": "turn/started", "params": started})
    assert reader.lost("error") == [Background(())]
    assert reader.lost("error") == []


def test_an_unmapped_item_trips_once():
    _, items = _replayed("subagent_v2.jsonl")
    tripped = [i for i in items if isinstance(i, cx.Tripped)]
    assert [t.kind for t in tripped] == ["subAgentActivity", "subAgentActivity"]
    reader = cx.Reader(ROOT, thread_id="t")
    item = {"type": "webSearch", "id": "w1"}
    for method in ("item/started", "item/completed"):
        found = reader.notification(
            {"method": method, "params": {"item": item, "threadId": "t", "turnId": "u"}}
        )
        assert found == ([cx.Tripped("webSearch", "t", "u")] if method == "item/started" else [])
    other = {"type": "imageView", "id": "i1"}
    found = reader.notification({"method": "item/completed", "params": {"item": other}})
    assert found == [cx.Tripped("imageView", None, None)]


def test_every_recorded_message_is_read_without_error():
    for path in sorted(CODEX.glob("*.jsonl")):
        _replayed(path.name)


def _request(reader, method, rpc=0, **params):
    return reader.request({"method": method, "id": rpc, "params": {"threadId": "t", **params}})


@pytest.mark.parametrize(
    "params, action",
    [
        ({"kind": "command", "command": "/bin/zsh -lc ls"}, Command("ls")),
        ({"kind": "command", "command": "/usr/bin/bash -c 'cat a b'"}, Command("cat a b")),
        ({"kind": "command", "command": "sh -c ls", "cwd": "/project"}, Command("sh -c ls")),
        (
            {"kind": "command", "command": "pwsh -Command Get-Item"},
            Command("pwsh -Command Get-Item"),
        ),
        ({"kind": "command", "command": "/bin/fish -c ls"}, Command("/bin/fish -c ls")),
        ({"kind": "command", "command": "/bin/zsh -lc 'a' b"}, Command("/bin/zsh -lc 'a' b")),
        ({"kind": "command", "command": "/bin/zsh -lc 'open"}, Command("/bin/zsh -lc 'open")),
        ({"kind": "humanCommand", "command": "/bin/zsh -lc ls"}, Command("ls")),
        ({"kind": "writeStdin", "command": "x"}, Tool("write_stdin")),
        (
            {"kind": "command", "command": "ls", "networkApprovalContext": {"host": "x"}},
            Network("shell"),
        ),
        ({"kind": "command", "command": "ls", "cwd": "/tmp/a b"}, Command("cd '/tmp/a b' && ls")),
    ],
)
def test_each_command_request_field_maps_to_its_action(params, action):
    reader = cx.Reader(ROOT, thread_id="t", generation=3)
    (request,) = _request(reader, "item/commandExecution/requestApproval", 7, itemId="c1", **params)
    assert request.actions == (action,)
    assert (request.request, request.call, request.agent, request.tool) == (
        "3.7",
        "c1",
        None,
        "shell",
    )
    assert reader.take("3.7", True) == 7 and reader.take("3.7", True) is None


@pytest.fixture
def host_shells(monkeypatch):
    pwd = pytest.importorskip("pwd")
    account = type("Account", (), {"pw_shell": "/opt/login/zsh"})()
    monkeypatch.setattr(shell, "trusted", REAL_TRUSTED)
    monkeypatch.setattr(shell, "WINDOWS", False)
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: account)
    monkeypatch.setattr(shell.shutil, "which", {"zsh": "/bin/zsh"}.get)
    monkeypatch.setattr(shell, "_root_owned", lambda path: path in ("/opt/login/zsh", "/bin/zsh"))


def _layout(tmp_path):
    root = tmp_path / "project"
    (root / "content").mkdir(parents=True)
    (root / "content" / "a.md").write_text("a\n", encoding="utf-8")
    return root, Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=tmp_path / "chitragupta-webapp-k3j9x2",
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
    )


@POSIX
@pytest.mark.usefixtures("host_shells")
@pytest.mark.parametrize(
    "program",
    [
        "./evil/bash",
        "evil/zsh",
        "bash",
        "/tmp/evil/zsh",
        "/opt/login/bash",
        "/opt/login/fish",
        "/bin/../bin/zsh",
        "/opt/login/../login/zsh",
        "//bin/zsh",
        "/usr/bin/zsh",
    ],
)
def test_a_program_merely_named_like_a_shell_is_judged_whole(tmp_path, program):
    root, layout = _layout(tmp_path)
    line = f"{program} -lc 'cat content/a.md'"
    found = shell.action({"kind": "command", "command": line}, root)
    assert found == Command(line)
    assert decide(found, READ, layout).verdict == "ask"


@POSIX
@pytest.mark.usefixtures("host_shells")
@pytest.mark.parametrize("program", ["/bin/zsh", "/opt/login/zsh"])
def test_the_literal_login_shell_or_a_listed_shell_is_unwrapped(tmp_path, program):
    root, layout = _layout(tmp_path)
    line = f"{program} -lc 'cat content/a.md'"
    found = shell.action({"kind": "command", "command": line}, root)
    assert found == Command("cat content/a.md")
    assert decide(found, READ, layout).reason == "read_root"


def _host_shell():
    found = shutil.which("bash") or shutil.which("sh")
    if not found or not os.path.isabs(found):
        pytest.skip("no shell on PATH")
    return found


@POSIX
def test_a_link_to_a_real_shell_is_never_unwrapped(tmp_path, monkeypatch):
    monkeypatch.setattr(shell, "trusted", REAL_TRUSTED)
    monkeypatch.setattr(shell, "WINDOWS", False)
    real = _host_shell()
    link = tmp_path / "x" / os.path.basename(real)
    link.parent.mkdir()
    link.symlink_to(real)
    assert shell.unwrap(f"{link} -lc ls") == f"{link} -lc ls"
    monkeypatch.setattr(shell.shutil, "which", lambda name: str(link))
    assert str(link) not in shell.shells()
    assert shell.unwrap(f"{link} -lc ls") == f"{link} -lc ls"


@POSIX
def test_a_shell_the_user_owns_is_never_trusted(tmp_path):
    copy = tmp_path / "bash"
    copy.write_text("", encoding="utf-8")
    assert not shell._root_owned(str(copy))
    assert not shell._root_owned(str(tmp_path / "missing"))
    assert not shell._root_owned(str(tmp_path))


@POSIX
def test_the_hosts_listed_shells_are_literal_and_wholly_roots(monkeypatch):
    monkeypatch.setattr(shell, "trusted", REAL_TRUSTED)
    monkeypatch.setattr(shell, "WINDOWS", False)
    for path in shell.shells():
        assert os.path.normpath(path) == path and os.stat(path).st_uid == 0
        assert shell.trusted(path) is (os.path.basename(path) in shell.SHELLS)


@POSIX
def test_a_system_shell_reached_through_roots_links_is_trusted(monkeypatch):
    monkeypatch.setattr(shell, "trusted", REAL_TRUSTED)
    monkeypatch.setattr(shell, "WINDOWS", False)
    linked = [p for p in ("/bin/sh", "/bin/bash", "/usr/bin/sh") if os.path.islink(p)]
    if not linked or not shell._root_owned(linked[0]):
        pytest.skip("no root-owned shell behind a symbolic link on this host")
    assert shell.unwrap(f"{linked[0]} -c ls") == "ls"


def test_no_line_is_unwrapped_on_windows(monkeypatch):
    monkeypatch.setattr(shell, "trusted", REAL_TRUSTED)
    monkeypatch.setattr(shell, "WINDOWS", True)
    assert shell.shells() == frozenset()
    assert shell.unwrap("/bin/zsh -lc ls") == "/bin/zsh -lc ls"


def _started(reader, item, changes):
    item = {"type": "fileChange", "id": item, "changes": changes}
    reader.notification({"method": "item/started", "params": {"item": item, "threadId": "t"}})


ADD = [{"path": "/project/content/a.md", "kind": {"type": "add"}}]


def test_a_patch_never_announced_or_with_no_changes_is_declined():
    reader = cx.Reader(ROOT, thread_id="t")
    _started(reader, "empty", [])
    for item in ("unseen", "empty"):
        reply, error = _request(reader, "item/fileChange/requestApproval", 4, itemId=item)
        assert reply == cx.Reply({"jsonrpc": "2.0", "id": 4, "result": {"decision": "decline"}})
        assert error["kind"] == "error" and "announced" in error["message"]
    assert reader.pending == {}


def test_a_patch_asking_for_a_root_is_declined():
    reader = cx.Reader(ROOT, thread_id="t")
    _started(reader, "p1", ADD)
    reply, error = _request(
        reader, "item/fileChange/requestApproval", 5, itemId="p1", grantRoot="/"
    )
    assert reply.message["result"] == {"decision": "decline"}
    assert "widen" in error["message"]


def test_a_patch_updated_after_it_started_withdraws_its_pending_request():
    reader = cx.Reader(ROOT, thread_id="t", generation=1)
    reader.notification({"method": "item/fileChange/patchUpdated", "params": {"itemId": "p1"}})
    _started(reader, "p1", ADD)
    (request,) = _request(reader, "item/fileChange/requestApproval", 2, itemId="p1")
    found = reader.notification(
        {"method": "item/fileChange/patchUpdated", "params": {"itemId": "p1"}}
    )
    assert found == [cx.Reply(cx.answer(2, False)), Withdrawn(request.request, "policy")]
    assert reader.pending == {} and reader.waiting == {}
    assert (
        reader.notification({"method": "item/fileChange/patchUpdated", "params": {"itemId": "p1"}})
        == []
    )


@pytest.mark.parametrize("method", sorted(cx.REFUSING))
def test_each_other_known_request_gets_its_refusing_form(method):
    reader = cx.Reader(ROOT, thread_id="t")
    reply, refusal = _request(reader, method, 9, itemId="x")
    assert reply.message == {"jsonrpc": "2.0", "id": 9, "result": cx.REFUSING[method]}
    assert (refusal["kind"], refusal["by"], refusal["subject"]) == ("refusal", "policy", method)


@pytest.mark.parametrize("method", ["item/tool/call", "attestation/generate", "made/up", ""])
def test_any_other_request_is_refused_as_unsupported(method):
    reader = cx.Reader(ROOT, thread_id="t")
    reply, refusal = _request(reader, method, 9)
    assert reply.message["error"]["code"] == -32601
    assert "result" not in reply.message
    assert refusal["reason"] == "unsupported" and "#" not in refusal["message"]


def test_a_lost_process_withdraws_and_ends_a_running_turn():
    reader = cx.Reader(ROOT, thread_id="t", running=True)
    (request,) = _request(reader, "item/commandExecution/requestApproval", 1, command="ls")
    found = reader.lost("error")
    assert found[0] == Withdrawn(request.request, "closed")
    assert found[1]["kind"] == "turn_end" and found[1]["stop"] == "error"
    assert reader.lost("error") == []


def test_errors_that_retry_are_dropped_and_others_shown():
    reader = cx.Reader(ROOT, thread_id="t")
    retry = {"error": {"message": "x"}, "willRetry": True, "threadId": "t"}
    assert reader.notification({"method": "error", "params": retry}) == []
    final = {"error": {"message": "quota"}, "willRetry": False, "threadId": "other"}
    (event,) = reader.notification({"method": "error", "params": final})
    assert event["agent"] == "other" and "quota" in event["message"] and event["fatal"] is False
    (bare,) = reader.notification({"method": "error", "params": {"willRetry": False}})
    assert "no reason given" in bare["message"]


def test_a_failed_turn_and_another_threads_turn():
    reader = cx.Reader(ROOT, thread_id="t", running=True)
    other = {"threadId": "sub", "turn": {"status": "completed"}}
    assert reader.notification({"method": "turn/completed", "params": other}) == []
    assert reader.notification({"method": "turn/started", "params": other}) == [
        Background(("sub",))
    ]
    (end,) = reader.notification(
        {"method": "turn/completed", "params": {"threadId": "t", "turn": {"status": "failed"}}}
    )
    assert end["stop"] == "error"


def test_a_failed_command_and_a_long_output():
    reader = cx.Reader(ROOT, thread_id="t")
    item = {"type": "commandExecution", "id": "c", "status": "completed", "exitCode": 1}
    _allowed(reader, "c")
    (failed,) = _item(reader, "item/completed", item)
    assert failed["ok"] is False and failed["output"] == ""
    long = {**item, "exitCode": 0, "aggregatedOutput": "é" * OUTPUT_LIMIT}
    _allowed(reader, "c", 2)
    (cut,) = _item(reader, "item/completed", long)
    assert cut["truncated"] is True and len(cut["output"].encode()) <= OUTPUT_LIMIT


def test_an_answer_to_a_request_not_pending_records_nothing():
    reader = cx.Reader(ROOT, thread_id="t")
    assert reader.take("0.9", True) is None
    assert reader.calls.verdicts == {}


def test_a_path_outside_the_root_is_shown_whole():
    reader = cx.Reader(ROOT, thread_id="t")
    item = {"type": "fileChange", "id": "p", "changes": [{"path": "/elsewhere/x.md", "kind": {}}]}
    (event,) = reader.notification({"method": "item/started", "params": {"item": item}})
    assert event["subject"] == "/elsewhere/x.md"


def _item(reader, method, item, **params):
    message = {"method": method, "params": {"item": item, "threadId": "t", "turnId": "u", **params}}
    return reader.notification(message)


@pytest.mark.parametrize(
    "kind, status",
    [
        ("commandExecution", "completed"),
        ("commandExecution", "failed"),
        ("fileChange", "completed"),
    ],
)
def test_a_call_that_completes_without_a_request_trips(kind, status):
    reader = cx.Reader(ROOT, thread_id="t")
    item = {"type": kind, "id": "c1", "command": "/bin/zsh -lc 'cat x'", "changes": ADD}
    _item(reader, "item/started", item)
    found = _item(reader, "item/completed", {**item, "status": status, "exitCode": 0})
    refusal, tripped = found
    assert tripped == cx.Tripped(f"{kind} the webapp did not allow", "t", "u")
    assert (refusal["kind"], refusal["call"], refusal["by"]) == ("refusal", "c1", "policy")
    assert refusal["reason"] == "unasked"


@pytest.mark.parametrize(
    "method", ["item/commandExecution/outputDelta", "item/fileChange/outputDelta"]
)
def test_output_from_a_call_never_asked_trips_once(method):
    reader = cx.Reader(ROOT, thread_id="t")
    params = {"threadId": "t", "turnId": "u", "itemId": "c1", "delta": "secret"}
    first = reader.notification({"method": method, "params": params})
    assert [type(i).__name__ for i in first] == ["dict", "Tripped"]
    assert reader.notification({"method": method, "params": params}) == []
    item = {"type": "commandExecution", "id": "c1", "status": "completed", "exitCode": 0}
    assert _item(reader, "item/completed", item) == []


def test_a_patch_declined_for_no_paths_still_counts_as_asked():
    reader = cx.Reader(ROOT, thread_id="t")
    _request(reader, "item/fileChange/requestApproval", 0, itemId="p9")
    item = {"type": "fileChange", "id": "p9", "status": "declined"}
    assert _item(reader, "item/completed", item) == []


def test_every_recorded_call_was_asked_before_it_ran():
    for path in sorted(CODEX.glob("*.jsonl")):
        if path.name == "person_home.jsonl":
            continue
        _, items = _replayed(path.name)
        unasked = [i for i in items if isinstance(i, cx.Tripped) and "approval" in i.kind]
        assert unasked == [], path.name


def test_a_call_run_by_a_persons_rule_without_a_request_trips():
    _, items = _replayed("person_home.jsonl")
    assert (
        cx.Tripped("commandExecution the webapp did not allow", *_ids("person_home.jsonl")) in items
    )


def _ids(name):
    for line in (CODEX / name).read_text(encoding="utf-8").splitlines():
        message = json.loads(line)["msg"]
        if message.get("method") == "item/completed":
            return message["params"]["threadId"], message["params"]["turnId"]
    return None


def _allowed(reader, call, rpc=0):
    (request,) = _request(reader, "item/commandExecution/requestApproval", rpc, itemId=call)
    reader.take(request.request, True)
    return request


def _delta(reader, call, thread="t"):
    params = {"threadId": thread, "turnId": "u", "itemId": call, "delta": "x"}
    return reader.notification({"method": "item/commandExecution/outputDelta", "params": params})


def _done(reader, call, status="completed"):
    item = {"type": "commandExecution", "id": call, "status": status, "exitCode": 0}
    return _item(reader, "item/completed", item)


def _names(items):
    return [type(i).__name__ for i in items]


def test_a_call_that_was_allowed_completes_normally_and_its_output_is_quiet():
    reader = cx.Reader(ROOT, thread_id="t")
    _allowed(reader, "c1")
    assert _delta(reader, "c1") == []
    (result,) = _done(reader, "c1")
    assert result["kind"] == "result"
    assert reader.calls.verdicts == {}


@pytest.mark.parametrize("item_id", [None, ""])
def test_a_request_with_no_item_id_never_counts_as_asked(item_id):
    reader = cx.Reader(ROOT, thread_id="t")
    (request,) = _request(reader, "item/commandExecution/requestApproval", 0, itemId=item_id)
    reader.take(request.request, True)
    for _ in range(2):
        assert _names(_done(reader, item_id)) == ["dict", "Tripped"]


def test_another_request_naming_an_item_does_not_count_as_asked():
    reader = cx.Reader(ROOT, thread_id="t")
    _request(reader, "item/tool/requestUserInput", 0, itemId="c1")
    assert _names(_done(reader, "c1")) == ["dict", "Tripped"]


@pytest.mark.parametrize("then", [_delta, _done])
def test_a_declined_call_that_streams_output_or_completes_trips(then):
    reader = cx.Reader(ROOT, thread_id="t")
    (request,) = _request(reader, "item/commandExecution/requestApproval", 0, itemId="c1")
    reader.take(request.request, False)
    assert _names(then(reader, "c1")) == ["dict", "Tripped"]


def test_a_declined_call_that_completes_declined_fails_with_the_refusal_sent():
    reader = cx.Reader(ROOT, thread_id="t")
    (request,) = _request(reader, "item/commandExecution/requestApproval", 0, itemId="c1")
    reader.take(request.request, False, "Refused by the person.")
    (result,) = _done(reader, "c1", "declined")
    assert (result["call"], result["ok"], result["output"]) == (
        "c1",
        False,
        "Refused by the person.",
    )
    assert result["truncated"] is False


def test_a_patch_declined_for_a_root_fails_with_its_reason():
    reader = cx.Reader(ROOT, thread_id="t")
    _started(reader, "p1", ADD)
    _, error = _request(reader, "item/fileChange/requestApproval", 5, itemId="p1", grantRoot="/")
    (result,) = _item(
        reader, "item/completed", {"type": "fileChange", "id": "p1", "status": "declined"}
    )
    assert (result["ok"], result["output"]) == (False, error["message"])


def test_a_refusal_is_forgotten_at_its_threads_turn_end_and_with_the_process():
    reader = cx.Reader(ROOT, thread_id="t")
    for rpc, call in ((0, "c1"), (1, "c2")):
        (request,) = _request(reader, "item/commandExecution/requestApproval", rpc, itemId=call)
        reader.take(request.request, False, "no")
    reader.notification({"method": "turn/completed", "params": {"threadId": "t", "turn": {}}})
    assert reader.calls.refusals == {}
    (request,) = _request(reader, "item/commandExecution/requestApproval", 2, itemId="c3")
    reader.take(request.request, False, "no")
    reader.lost("error")
    assert reader.calls.refusals == {}


def test_output_while_the_request_still_waits_trips():
    reader = cx.Reader(ROOT, thread_id="t")
    _request(reader, "item/commandExecution/requestApproval", 0, itemId="c1")
    assert _names(_delta(reader, "c1")) == ["dict", "Tripped"]


def test_an_allowed_id_does_not_carry_to_another_thread():
    reader = cx.Reader(ROOT, thread_id="t")
    _allowed(reader, "c1")
    assert _names(_delta(reader, "c1", thread="sub")) == ["dict", "Tripped"]


def test_an_item_id_reused_after_a_restart_trips():
    reader = cx.Reader(ROOT, thread_id="t", running=True)
    _allowed(reader, "c1")
    reader.lost("error")
    reader.generation += 1
    assert _names(_done(reader, "c1")) == ["dict", "Tripped"]


def test_an_item_id_reused_after_its_turn_ended_trips_each_turn():
    reader = cx.Reader(ROOT, thread_id="t", running=True)
    _allowed(reader, "c1")
    for _ in range(2):
        reader.notification({"method": "turn/completed", "params": {"threadId": "t", "turn": {}}})
        assert _names(_delta(reader, "c1")) == ["dict", "Tripped"]


def test_every_automatic_approval_review_trips():
    reader = cx.Reader(ROOT, thread_id="t")
    method = "item/autoApprovalReview/started"
    for review in ("r1", "r2", None, None):
        params = {"threadId": "t", "turnId": "u", "reviewId": review}
        found = reader.notification({"method": method, "params": params})
        assert found == [cx.Tripped("autoApprovalReview", "t", "u")]
    again = {"threadId": "t", "turnId": "u", "reviewId": "r1"}
    assert reader.notification({"method": method, "params": again}) == []


def test_an_answer_after_the_turn_ended_does_not_allow_the_call():
    reader = cx.Reader(ROOT, thread_id="t", running=True)
    (request,) = _request(reader, "item/commandExecution/requestApproval", 0, itemId="c1")
    reader.notification({"method": "turn/completed", "params": {"threadId": "t", "turn": {}}})
    assert reader.take(request.request, True) == 0
    assert _names(_done(reader, "c1")) == ["dict", "Tripped"]


def test_a_patch_with_no_item_id_is_declined_and_remembered_nowhere():
    reader = cx.Reader(ROOT, thread_id="t")
    reply, error = _request(reader, "item/fileChange/requestApproval", 3)
    assert reply.message["result"] == {"decision": "decline"} and error["kind"] == "error"
    assert reader.calls.verdicts == {}
