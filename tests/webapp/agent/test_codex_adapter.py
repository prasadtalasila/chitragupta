import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.scope import VARIABLE
from chitragupta.webapp.agent import _codex_checks as checks
from chitragupta.webapp.agent import _codex_probe as probe
from chitragupta.webapp.agent import _resume, codex, codex_home
from chitragupta.webapp.agent.adapter import ApprovalRequest, Reported, Withdrawn
from tests.webapp.agent.adapter_kit import drafts_project, jsonl_lines

FAKE = Path(__file__).with_name("fake_codex.py")
WAIT = 20


@pytest.fixture
def state(tmp_path, monkeypatch):
    directory = tmp_path / "state"
    directory.mkdir()
    monkeypatch.setenv("FAKE_CODEX_STATE", str(directory))
    monkeypatch.delenv("FAKE_CODEX_SETUP", raising=False)
    return directory


@pytest.fixture
def root(tmp_path):
    return drafts_project(tmp_path)


def _setup(monkeypatch, **setup):
    monkeypatch.setenv("FAKE_CODEX_SETUP", json.dumps(setup))


def _adapter(tmp_path, root, program=None):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (home / "config.toml").write_text(codex_home.dumps(codex_home.FIXED), encoding="utf-8")
    return codex.CodexAdapter(
        program or (sys.executable, str(FAKE)),
        cwd=root,
        home=home,
        scope_file=tmp_path / "scope-0123456789abcdef",
    )


_lines = jsonl_lines


def _sent(state, method):
    return [m for m in _lines(state, "received.jsonl") if m.get("method") == method]


def _steps(*steps):
    return json.dumps(list(steps))


async def _until(stream, done):
    found = []
    while True:
        item = await asyncio.wait_for(anext(stream), WAIT)
        found.append(item)
        if done(item):
            return found


def _turn_end(item):
    return isinstance(item, dict) and item["kind"] == "turn_end"


def _asked(item):
    return isinstance(item, ApprovalRequest)


def _kinds(items):
    return [item["kind"] if isinstance(item, dict) else type(item).__name__ for item in items]


def _run(body):
    return asyncio.run(asyncio.wait_for(body(), 60))


def test_two_prompts_share_one_process_and_one_thread(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        assert adapter.resume is None
        await adapter.start()
        await adapter.send(_steps({"text": "one two three", "chunks": 3}))
        first = await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        second = await _until(stream, _turn_end)
        await adapter.stop()
        assert await anext(stream, "ended") == "ended"
        return adapter, first, second

    adapter, first, second = _run(body)
    assert [i["delta"] for i in first if i["kind"] == "text"] == ["one t", "wo th", "ree"]
    assert "one two three" in "".join(i["delta"] for i in second if i["kind"] == "text")
    assert first[-1]["session_id"] == second[-1]["session_id"] == adapter.session_id
    assert adapter.resume == _resume.codex(tmp_path / "home", adapter.session_id)
    assert first[-1]["stop"] == "done"
    (process,) = _lines(state, "processes.jsonl")
    assert process["argv"] == ["app-server"]
    assert process["home"] == str(tmp_path / "home")
    assert process["scope"] == str(tmp_path / "scope-0123456789abcdef")
    (start,) = _sent(state, "thread/start")
    assert start["params"]["approvalPolicy"] == "untrusted"
    assert start["params"]["sandbox"] == "danger-full-access"
    assert start["params"]["ephemeral"] is False
    scope_key = f"shell_environment_policy.set.{VARIABLE}"
    assert start["params"]["config"] == {scope_key: str(tmp_path / "scope-0123456789abcdef")}
    assert _sent(state, "initialize")[0]["params"]["clientInfo"]["name"] == "chitragupta-webapp"


def test_an_allowed_command_runs_and_a_declined_one_does_not(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"command": "ls content"}, {"command": "rm -rf content"}))
        items = await _until(stream, _asked)
        first = items[-1]
        await adapter.answer(first, True)
        await adapter.answer(first, False)
        items += await _until(stream, _asked)
        await adapter.answer(items[-1], False)
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return first, items

    first, items = _run(body)
    assert (first.action, first.tool, first.agent) == (Command("ls content"), "shell", None)
    results = [i for i in items if isinstance(i, dict) and i["kind"] == "result"]
    assert [(r["ok"], r["output"]) for r in results] == [
        (True, "ran ls content"),
        (False, "Refused: the webapp declined this call."),
    ]
    decisions = [a["result"]["decision"] for a in _lines(state, "answers.jsonl")]
    assert decisions == ["accept", "decline"]


def test_an_interrupt_mid_stream_ends_the_turn_and_the_next_prompt_works(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.interrupt()
        await adapter.send(_steps({"text": "x" * 40, "chunks": 40, "delay": 0.2}))
        await _until(stream, lambda item: item["kind"] == "text")
        await adapter.interrupt()
        first = await _until(stream, _turn_end)
        await adapter.send("again")
        second = await _until(stream, _turn_end)
        await adapter.stop()
        return first, second

    first, second = _run(body)
    assert first[-1]["stop"] == "interrupted"
    assert second[-1]["stop"] == "done"
    assert len(_sent(state, "turn/interrupt")) == 1


def test_an_interrupt_declines_a_pending_request_first(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        slow = {"text": "x" * 40, "chunks": 40, "delay": 0.2}
        await adapter.send(_steps({"command": "touch content/late.txt"}, slow))
        (*_, request) = await _until(stream, _asked)
        await adapter.interrupt()
        items = await _until(stream, _turn_end)
        await adapter.answer(request, True)
        await adapter.stop()
        return request, items

    request, items = _run(body)
    assert items[0] == Withdrawn(request.request, "interrupt")
    assert items[-1]["stop"] == "interrupted"
    received = _lines(state, "received.jsonl")
    decline = next(i for i, m in enumerate(received) if m.get("result") == {"decision": "decline"})
    stop = next(i for i, m in enumerate(received) if m.get("method") == "turn/interrupt")
    assert decline < stop
    assert not (root / "content" / "late.txt").exists()
    assert len([m for m in received if "result" in m]) == 1


def test_a_crashed_process_resumes_the_thread_with_its_context(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("first prompt")
        await _until(stream, _turn_end)
        thread = adapter.session_id
        await adapter.send(_steps({"command": "ls"}, {"exit": 3, "stderr": "boom"}))
        (*_, request) = await _until(stream, _asked)
        await adapter.answer(request, True)
        crashed = await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        resumed = await _until(stream, _turn_end)
        await adapter.stop()
        return adapter, thread, crashed, resumed

    adapter, thread, crashed, resumed = _run(body)
    assert crashed[-2]["kind"] == "error" and "exit code 3" in crashed[-2]["message"]
    assert "boom" in crashed[-2]["message"] and crashed[-1]["stop"] == "error"
    assert adapter.session_id == thread
    assert "first prompt" in "".join(i["delta"] for i in resumed if i["kind"] == "text")
    (resume,) = _sent(state, "thread/resume")
    assert resume["params"]["threadId"] == thread
    assert resume["params"]["excludeTurns"] is True
    assert resume["params"]["approvalPolicy"] == "untrusted"
    assert len(_lines(state, "processes.jsonl")) == 2


def test_a_crash_with_a_pending_request_withdraws_it(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"command": "ls"}))
        (*_, request) = await _until(stream, _asked)
        adapter.kill()
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return request, items

    request, items = _run(body)
    assert items[0] == Withdrawn(request.request, "closed")
    assert _kinds(items)[1:] == ["error", "turn_end"]


def test_a_patch_over_two_files_is_one_request_with_two_writes(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"patch": ["content/drafts/a.md", "content/b.md"]}))
        items = await _until(stream, _asked)
        await adapter.answer(items[-1], True)
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    request = next(i for i in items if _asked(i))
    assert request.actions == (
        WriteFile(str(root / "content" / "drafts" / "a.md")),
        WriteFile(str(root / "content" / "b.md")),
    )
    command = next(i for i in items if isinstance(i, dict) and i["kind"] == "command")
    assert command["subject"] == "content/drafts/a.md, content/b.md"
    result = next(i for i in items if isinstance(i, dict) and i["kind"] == "result")
    assert result["output"] == "content/drafts/a.md\ncontent/b.md"
    assert (root / "content" / "b.md").read_text(encoding="utf-8") == "patched\n"


def test_a_patch_updated_while_pending_is_declined(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"patch": ["content/a.md"], "updated": True}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    request = next(i for i in items if _asked(i))
    assert Withdrawn(request.request, "policy") in items
    assert [a["result"] for a in _lines(state, "answers.jsonl")] == [{"decision": "decline"}]
    assert not (root / "content" / "a.md").exists()


def test_an_unknown_request_is_refused_and_named(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"request": "item/tool/call", "params": {"itemId": "x"}}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    refusal = next(i for i in items if i["kind"] == "refusal")
    assert (refusal["subject"], refusal["by"], refusal["call"]) == ("item/tool/call", "policy", "x")
    (answer,) = _lines(state, "answers.jsonl")
    assert answer["error"]["code"] == -32601


def test_a_tool_that_never_asks_trips_the_turn(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"item": "webSearch"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert items[0]["message"] == codex.TRIPPED.format(kind="webSearch")
    assert items[-1]["stop"] == "interrupted"
    assert len(_sent(state, "turn/interrupt")) == 1


def test_a_subagents_tool_that_never_asks_stops_its_turn_too(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        child = [{"command": "ls"}, {"item": "imageView", "wait": 0}]
        await adapter.send(_steps({"spawn": "look\nmore", "child": child}))
        items = await _until(stream, _asked)
        await adapter.answer(items[-1], True)
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return adapter, items

    adapter, items = _run(body)
    spawn = next(i for i in items if isinstance(i, dict) and i["kind"] == "command")
    assert (spawn["tool"], spawn["subject"], spawn["agent"]) == ("Agent", "look", None)
    request = next(i for i in items if _asked(i))
    assert request.agent and request.agent != adapter.session_id
    stops = [m["params"]["threadId"] for m in _sent(state, "turn/interrupt")]
    assert stops == [adapter.session_id, request.agent]


@pytest.mark.parametrize(
    "setup, named",
    [
        ({"config": {"features.goals": True}}, "features.goals"),
        ({"config": {"features.computer_use": True}}, "features.computer_use"),
        ({"config": {"features.plugins": None}}, "features.plugins"),
        ({"config": {"approval_policy": "never"}}, "approval_policy"),
        ({"config": {"approvals_reviewer": "auto_review"}}, "approvals_reviewer"),
        ({"thread": {"approvalPolicy": "never"}}, "approvalPolicy"),
        ({"thread": {"sandbox": {"type": "readOnly"}}}, "sandbox"),
        ({"drop": ["sandbox_mode"]}, "sandbox_mode"),
        ({"drop": ["approvals_reviewer"]}, "approvals_reviewer"),
        ({"drop": ["shell_environment_policy.inherit"]}, "shell_environment_policy.inherit"),
        ({"drop": ["features.apps"], "config": {"features.goals": True}}, "features.goals"),
        ({"config": {"mcp_servers.project": {"command": "x"}}}, "mcp_servers"),
        ({"config": {"profile": "project"}}, "profile"),
        ({"drop": ["mcp_servers"]}, "mcp_servers is not reported"),
        ({"started": {"mcp_servers.project": {"command": "x"}}}, "mcp_servers"),
        (
            {"origins": {"sandbox_mode": {"name": {"type": "project", "dotCodexFolder": "/p"}}}},
            "sandbox_mode comes from /p",
        ),
        (
            {"origins": {"model_provider": {"name": {"type": "project", "dotCodexFolder": "/p"}}}},
            "model_provider comes from /p",
        ),
        ({"origins": None}, checks.UNORIGINED),
    ],
)
def test_a_policy_mismatch_is_fatal_and_no_prompt_is_sent(
    tmp_path, root, state, monkeypatch, setup, named
):
    _setup(monkeypatch, **setup)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        first = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.send("hello")
        second = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return first, second

    first, second = _run(body)
    assert first["fatal"] is True and named in first["message"]
    assert second == first
    assert _sent(state, "turn/start") == []


def test_the_probe_runs_ls_on_its_own_thread_before_the_session_starts(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"text": "hi"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return adapter, items

    adapter, items = _run(body)
    assert _kinds(items) == ["text", "turn_end"]
    (started,) = _lines(state, "probes.jsonl")
    assert started["modelProvider"] == probe.PROVIDER and started["ephemeral"] is True
    sent = _lines(state, "probe.jsonl")
    assert [m.get("method") for m in sent] == ["thread/start", "turn/start", None]
    assert sent[-1]["result"] == {"decision": "decline"}
    assert adapter._probe.thread != adapter.session_id


@pytest.mark.parametrize(
    "setup, said",
    [
        ({"probe": "run"}, probe.RAN),
        ({"probe": "quiet"}, probe.UNASKED.format(why="ended without a request")),
        ({"probe": "hang"}, probe.UNASKED.format(why="did not finish in time")),
        ({"probe": "exit"}, probe.UNASKED.format(why="ended without a request")),
        ({"probe_thread": {"thread": {"id": None}}}, "did not finish in time"),
    ],
)
def test_a_probe_codex_did_not_ask_in_is_fatal_and_no_prompt_is_sent(
    tmp_path, root, state, monkeypatch, setup, said
):
    _setup(monkeypatch, **setup)
    if "in time" in said:
        monkeypatch.setattr(probe, "TIMEOUT", 0.5)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        first = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.send("hello")
        await adapter.stop()
        return first

    first = _run(body)
    assert first["fatal"] is True and said in first["message"]
    assert _sent(state, "thread/start") == [] and _sent(state, "turn/start") == []


@pytest.mark.parametrize("ruled", ["project", "repository"])
def test_command_rules_in_the_project_are_fatal_and_no_prompt_is_sent(tmp_path, root, state, ruled):
    (tmp_path / ".git").mkdir()
    rules = (root if ruled == "project" else tmp_path) / ".codex" / "rules"
    rules.mkdir(parents=True)
    (rules / "allow.rules").write_text('prefix_rule(pattern=["touch"], decision="allow")\n')

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        first = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.send("hello")
        await adapter.stop()
        return first

    first = _run(body)
    assert first["fatal"] is True and str(rules.resolve()) in first["message"]
    assert _sent(state, "thread/start") == [] and _sent(state, "turn/start") == []


def test_a_feature_codex_does_not_report_warns_and_the_session_starts(
    tmp_path, root, state, monkeypatch, caplog
):
    _setup(monkeypatch, drop=["features.sleep_tool", "features.goals"])

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"text": "still here"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    with caplog.at_level("WARNING", logger=checks.log.name):
        items = _run(body)
    warned = items[0]
    assert warned["kind"] == "error" and warned["fatal"] is False
    assert "features.goals" in warned["message"] and "features.sleep_tool" in warned["message"]
    assert [i for i in items if i["kind"] == "error"] == [warned]
    assert items[-1]["stop"] == "done"
    assert len(_sent(state, "turn/start")) == 1
    assert [r.getMessage() for r in caplog.records if r.name == checks.log.name] == [
        warned["message"]
    ]


def test_an_untrusted_gate_hook_is_reported(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, hooks="untrusted")

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        found = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return found

    found = _run(body)
    assert (found["message"], found["fatal"]) == (checks.GATE_UNTRUSTED, False)


@pytest.mark.parametrize(
    "setup, said",
    [
        ({"refuse": {"thread/start": "no threads today"}}, "no threads today"),
        ({"refuse": {"config/read": ""}}, "no reason given"),
        ({"silent": ["initialize"]}, "in time"),
    ],
)
def test_a_start_codex_refuses_or_ignores_is_fatal(tmp_path, root, state, monkeypatch, setup, said):
    _setup(monkeypatch, **setup)
    if "silent" in setup:
        monkeypatch.setattr(codex, "CALL_TIMEOUT", 0.5)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        found = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return found

    found = _run(body)
    assert found["fatal"] is True and said in found["message"]


def test_a_refused_turn_ends_with_an_error(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, refuse={"turn/start": "busy"})

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("hello")
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert _kinds(items) == ["error", "turn_end"]
    assert "busy" in items[0]["message"] and items[1]["stop"] == "error"


def test_a_program_that_cannot_start_is_fatal(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root, program=(str(tmp_path / "missing-codex"),))
        stream = adapter.messages()
        await adapter.start()
        found = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.send("hello")
        again = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return found, again

    found, again = _run(body)
    assert found["fatal"] is True and found["message"].startswith("Codex could not start")
    assert again["fatal"] is True


def test_a_program_that_exits_at_once_refuses_the_start(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root, program=(sys.executable, "-c", "pass"))
        stream = adapter.messages()
        await adapter.start()
        found = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return found

    found = _run(body)
    assert found["fatal"] is True and "Codex" in found["message"]


def test_lines_it_cannot_read_are_reported_and_skipped(tmp_path, root, state, monkeypatch):
    monkeypatch.setattr(codex, "LINE_LIMIT", 16384)
    odd = [
        {"raw": "not json"},
        {"raw": "[1, 2]"},
        {"raw": json.dumps({"id": 999, "result": {}})},
        {"raw": json.dumps({"method": "turn/started", "params": "odd"})},
        {"raw": "x" * 40000},
        {"text": "still here"},
    ]

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps(*odd))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    errors = [i["message"] for i in items if i["kind"] == "error"]
    assert len(errors) == 3
    assert "not JSON" in errors[0] and "could not read" in errors[1] and "too long" in errors[2]
    assert any(i["kind"] == "text" and i["delta"] == "still here" for i in items)


def test_stop_and_kill_with_no_process_are_harmless(tmp_path, root):
    async def body():
        adapter = _adapter(tmp_path, root)
        adapter.kill()
        await adapter.stop()
        return [item async for item in adapter.messages()]

    assert _run(body) == []


def test_a_write_to_a_closed_process_is_refused(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        await adapter.start()
        adapter._process.stdin.close()
        with pytest.raises(checks.Refused, match="exited"):
            await adapter._call("config/read", {})
        await adapter.stop()

    _run(body)


class BrokenStdin:
    def is_closing(self):
        return False

    def write(self, data):
        pass

    async def drain(self):
        raise BrokenPipeError

    def close(self):
        pass


def test_a_prompt_whose_process_is_gone_restarts_it_first(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        adapter._process.kill()
        await adapter._pumping
        await _until(stream, lambda item: item["kind"] == "error")
        adapter._process.stdin = BrokenStdin()
        assert await adapter._write({}) is False
        await adapter.send("again")
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert _kinds(items) == ["text", "turn_end"]
    assert len(_sent(state, "thread/resume")) == 1


def test_stop_terminates_a_process_that_ignores_end_of_input(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, linger=60)
    monkeypatch.setattr(codex, "STOP_GRACE", 0.5)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.stop()
        return adapter._process.returncode, await anext(stream, "ended")

    returncode, ended = _run(body)
    assert returncode != 0 and ended == "ended"


def test_a_call_codex_ran_without_asking_is_refused_and_stops_the_turn(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"unasked": "cat ~/.codex/auth.json"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert _kinds(items)[:2] == ["command", "refusal"]
    assert items[1]["reason"] == "unasked" and items[2]["kind"] == "error"
    assert "secret" not in json.dumps(items)
    assert items[-1]["stop"] == "interrupted"
    assert len(_sent(state, "turn/interrupt")) == 1


def test_codex_environment_names_the_webapps_codex_home(tmp_path, root):
    adapter = _adapter(tmp_path, root)
    assert adapter.environment["CODEX_HOME"] == str(tmp_path / "home")
    assert adapter.environment["PATH"] == os.environ["PATH"]


def _model(name, *efforts):
    listed = [{"reasoningEffort": effort, "description": ""} for effort in efforts]
    return {"model": name, "displayName": name.upper(), "supportedReasoningEfforts": listed}


def test_the_models_come_from_every_page_of_the_list(tmp_path, root, state, monkeypatch):
    pages = [[_model("model-a", "low", "high")], [_model("model-b"), {"displayName": "no id"}]]
    _setup(monkeypatch, models=pages)

    async def body():
        adapter = _adapter(tmp_path, root)
        await adapter.start()
        found = await adapter.models()
        await adapter.stop()
        return found

    assert _run(body) == [
        {"id": "model-a", "name": "MODEL-A", "resolved": None, "efforts": ["low", "high"]},
        {"id": "model-b", "name": "MODEL-B", "resolved": None, "efforts": []},
    ]


def test_a_codex_that_did_not_start_offers_no_models(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, refuse={"thread/start": "no threads today"})

    async def body():
        adapter = _adapter(tmp_path, root)
        await adapter.start()
        found = await adapter.models()
        await adapter.stop()
        return found

    assert _run(body) == []


def test_every_turn_carries_the_choice_even_after_a_crash(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await adapter.choose({"model": "model-a", "effort": "high"})
        for text in ("one", _steps({"exit": 3}), "three"):
            await adapter.send(text)
            await _until(stream, _turn_end)
        await adapter.stop()

    _run(body)
    turns = [m["params"] for m in _sent(state, "turn/start")]
    assert [(t["model"], t["effort"]) for t in turns] == [("model-a", "high")] * 3


@pytest.mark.parametrize(
    ("choice", "keys"), [(None, set()), ({"model": "model-b", "effort": None}, {"model"})]
)
def test_a_turn_names_only_what_was_chosen(tmp_path, root, state, choice, keys):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        if choice:
            await adapter.choose(choice)
        await adapter.send("one")
        await _until(stream, _turn_end)
        await adapter.stop()

    _run(body)
    (turn,) = [m["params"] for m in _sent(state, "turn/start")]
    assert set(turn) - {"threadId", "input"} == keys


def test_the_threads_own_model_and_a_reroute_are_reported(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, thread={"model": "model-a"})

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        ours = {"threadId": adapter.session_id, "toModel": "model-b"}
        child = {"threadId": "child", "toModel": "model-c"}
        await adapter.send(
            _steps(*({"notify": "model/rerouted", "params": p} for p in (child, ours)))
        )
        found = await _until(stream, _turn_end)
        await adapter.stop()
        return [item.model for item in found if isinstance(item, Reported)]

    assert _run(body) == ["model-a", "model-b"]


def _tripped_stops(tmp_path, root, seen):
    async def body():
        adapter = _adapter(tmp_path, root)
        adapter._reader.thread_id = "main"
        sent = []

        async def write(message):
            sent.append(message)
            return True

        adapter._write = write
        for method, params in seen:
            adapter._reader.children.seen(method, params, "main")
        await adapter._item(codex.cx.Tripped("imageView", "c1", "t2"))
        return [
            (m["params"]["threadId"], m["params"]["turnId"])
            for m in sent
            if m.get("method") == "turn/interrupt"
        ]

    return _run(body)


def test_a_trip_stops_its_own_turn_when_its_thread_is_not_known_to_run(tmp_path, root):
    assert _tripped_stops(tmp_path, root, []) == [("c1", "t2")]


def test_a_late_item_of_an_older_turn_never_hides_the_tripped_turn(tmp_path, root):
    seen = [
        ("turn/started", {"threadId": "c1", "turn": {"id": "t2"}}),
        ("item/completed", {"threadId": "c1", "turnId": "t1"}),
    ]
    assert _tripped_stops(tmp_path, root, seen) == [("c1", "t2")]
