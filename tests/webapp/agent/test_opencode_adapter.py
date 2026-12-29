import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from tests.webapp.agent.agent_app import eventually

from chitragupta.core.policy.actions import Command, Layout, WriteFile
from chitragupta.core.policy.scope import VARIABLE
from chitragupta.webapp.agent import (
    _local_http,
    _opencode_items,
    _opencode_plugin_files,
    _resume,
    opencode,
    opencode_home,
)
from chitragupta.webapp.agent import _opencode_server as server_
from chitragupta.webapp.agent.adapter import ApprovalRequest, Reported, Withdrawn
from tests.webapp.agent.adapter_kit import drafts_project, jsonl_lines

FAKE = Path(__file__).with_name("fake_opencode.py")
WAIT = 20


@pytest.fixture
def state(tmp_path, monkeypatch):
    directory = tmp_path / "state"
    directory.mkdir()
    monkeypatch.setenv("FAKE_OPENCODE_STATE", str(directory))
    monkeypatch.delenv("FAKE_OPENCODE_SETUP", raising=False)
    monkeypatch.setenv("OPENCODE_CONFIG", str(tmp_path / "persons-own.json"))
    return directory


@pytest.fixture
def root(tmp_path):
    return drafts_project(tmp_path)


def _setup(monkeypatch, **setup):
    monkeypatch.setenv("FAKE_OPENCODE_SETUP", json.dumps(setup))


def _adapter(tmp_path, root, program=None):
    scope_dir = tmp_path / "chitragupta-webapp-scope"
    scope_dir.mkdir(exist_ok=True)
    layout = Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=scope_dir,
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        opencode_home=opencode_home.home_path(),
    )
    found = opencode.OpenCodeAdapter(
        program or (sys.executable, str(FAKE)),
        cwd=root,
        scope_file=scope_dir / "scope-0123456789abcdef",
        layout=layout,
    )
    found.hold = 0.3
    return found


_lines = jsonl_lines


def _sent(state, method, path=""):
    return [
        r
        for r in _lines(state, "requests.jsonl")
        if r["method"] == method and r["path"].startswith(path)
    ]


def _steps(*steps):
    return json.dumps(list(steps))


async def _until(stream, done):
    found = []
    while True:
        item = await asyncio.wait_for(anext(stream), WAIT)
        found.append(item)
        if done(item):
            return found


def _kind(name):
    return lambda item: isinstance(item, dict) and item["kind"] == name


_turn_end = _kind("turn_end")
_ready = _kind("session")


def _asked(item):
    return isinstance(item, ApprovalRequest)


def _kinds(items):
    return [item["kind"] if isinstance(item, dict) else type(item).__name__ for item in items]


def _run(body):
    return asyncio.run(asyncio.wait_for(body(), 60))


async def _started(adapter, stream, resume=None):
    await adapter.start(resume)
    assert adapter.note == opencode.NOTE
    return await _until(stream, _ready)


def test_two_prompts_share_one_server_and_one_session(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        assert adapter.resume is None
        assert adapter.environment is os.environ
        opening = await _started(adapter, stream)
        assert adapter.note is None
        await adapter.send(_steps({"text": "one two three", "chunks": 3}))
        first = await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        second = await _until(stream, _turn_end)
        await adapter.stop()
        assert await anext(stream, "ended") == "ended"
        return adapter, opening, first, second

    adapter, opening, first, second = _run(body)
    assert _kinds(opening) == ["session"]
    assert [i["delta"] for i in first if i["kind"] == "text"] == ["one t", "wo th", "ree"]
    assert "one two three" in "".join(i["delta"] for i in second if i["kind"] == "text")
    assert "PROBE" not in json.dumps(first)
    assert first[-1]["stop"] == second[-1]["stop"] == "done"
    assert first[-1]["session_id"] == adapter.session_id
    home = opencode_home.home_path()
    assert adapter.resume == _resume.opencode(home / "data", adapter.session_id)
    assert adapter.environment["XDG_DATA_HOME"] == str(home / "data")
    _assert_started_in_the_home(state, tmp_path, root, home)
    _assert_the_ruleset(state)


def _assert_started_in_the_home(state, tmp_path, root, home):
    (process,) = _lines(state, "processes.jsonl")
    assert process["argv"] == ["serve", "--port", "0", "--hostname", "127.0.0.1"]
    env = process["env"]
    assert env["XDG_CONFIG_HOME"] == str(home / "config")
    assert env["XDG_DATA_HOME"] == str(home / "data")
    assert env["XDG_STATE_HOME"] == str(home / "state")
    assert env["OPENCODE_DISABLE_AUTOUPDATE"] == "1"
    assert len(env["OPENCODE_SERVER_PASSWORD"]) >= 32
    assert env[VARIABLE] == str(tmp_path / "chitragupta-webapp-scope" / "scope-0123456789abcdef")
    assert "OPENCODE_CONFIG" not in env
    assert process["cwd"] == str(root)
    scope_dir = tmp_path / "chitragupta-webapp-scope"
    assert not (scope_dir / "scope-0123456789abcdef.layout.json").exists()


def _assert_the_ruleset(state):
    (created,) = _sent(state, "post", "/session")[:1]
    assert created["body"]["title"] == "chitragupta webapp"
    rules = created["body"]["permission"]
    assert rules[0] == {"permission": "*", "pattern": "*", "action": "ask"}
    assert rules[-2:] == [
        {"permission": "task", "pattern": "*", "action": "deny"},
        {"permission": "skill", "pattern": "customize-opencode", "action": "deny"},
    ]
    assert {"permission": "probe", "pattern": "*", "action": "deny"} in rules
    assert {"permission": "skill", "pattern": "survey-writer", "action": "deny"} in rules


def test_an_allowed_call_runs_and_a_refused_one_does_not_and_no_reply_is_ever_always(
    tmp_path, root, state
):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        steps = _steps(
            {"tool": "bash", "input": {"command": "ls content"}},
            {"tool": "bash", "input": {"command": "rm -rf content"}},
        )
        await adapter.send(steps)
        items = await _until(stream, _asked)
        first = items[-1]
        await adapter.answer(first, True)
        await adapter.answer(first, False)
        items += await _until(stream, _asked)
        await adapter.answer(items[-1], False, "Refused by the test.")
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return first, items

    first, items = _run(body)
    assert (first.action, first.tool, first.agent) == (Command("ls content"), "bash", None)
    results = [i for i in items if isinstance(i, dict) and i["kind"] == "result"]
    assert [r["ok"] for r in results] == [True, False]
    assert results[1]["output"] == "Refused by the test."
    replies = [r["body"] for r in _lines(state, "replies.jsonl")]
    assert replies == [{"reply": "once"}, {"reply": "reject", "message": "Refused by the test."}]
    assert all(r["body"]["reply"] in ("once", "reject") for r in _lines(state, "replies.jsonl"))


def test_a_request_before_its_input_is_held_then_judged_and_one_whose_input_never_comes_is_refused(
    tmp_path, root, state
):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        steps = _steps(
            {"tool": "bash", "input": {"command": "ls"}, "order": "request_first"},
            {"tool": "bash", "input": {"command": "ls"}, "order": "never"},
        )
        await adapter.send(steps)
        items = await _until(stream, _asked)
        await adapter.answer(items[-1], True)
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert items[[i for i, x in enumerate(items) if _asked(x)][0]].action == Command("ls")
    errors = [i for i in items if isinstance(i, dict) and i["kind"] == "error"]
    assert [e["message"] for e in errors] == [_opencode_items.NO_INPUT]
    replies = [r["body"] for r in _lines(state, "replies.jsonl")]
    assert replies == [{"reply": "once"}, {"reply": "reject", "message": _opencode_items.NO_INPUT}]


def test_an_external_directory_request_is_answered_once_before_the_tools_own(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        step = {"tool": "read", "input": {"filePath": "/elsewhere/x"}, "external": True}
        await adapter.send(_steps(step))
        items = await _until(stream, _asked)
        await adapter.answer(items[-1], False)
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return items

    _run(body)
    replies = [r["body"]["reply"] for r in _lines(state, "replies.jsonl")]
    assert replies == ["once", "reject"]


def test_an_interrupt_refuses_what_waits_aborts_and_the_next_prompt_works(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        await adapter.send(_steps({"tool": "bash", "input": {"command": "touch content/x"}}))
        items = await _until(stream, _asked)
        await adapter.interrupt()
        items += await _until(stream, _turn_end)
        await adapter.send(_steps({"text": "after"}))
        after = await _until(stream, _turn_end)
        await adapter.stop()
        return items, after

    items, after = _run(body)
    request = next(i for i in items if _asked(i))
    assert Withdrawn(request.request, "interrupt") in items
    assert items[-1]["stop"] == "interrupted"
    assert [i["kind"] for i in after if isinstance(i, dict)] == ["text", "turn_end"]
    assert after[-1]["stop"] == "done"
    assert _sent(state, "post", "/session/")[1]["path"].endswith("/abort")
    replies = [r["body"] for r in _lines(state, "replies.jsonl")]
    assert replies == [{"reply": "reject", "message": _opencode_items.BY_INTERRUPT}]


def test_a_crashed_server_ends_the_turn_and_the_next_prompt_resumes_the_session(
    tmp_path, root, state
):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        session = adapter.session_id
        crashed = adapter._server.process
        await adapter.send(_steps({"text": "remember this"}))
        await _until(stream, _turn_end)
        crash = {"tool": "bash", "input": {"command": "ls"}, "exit_while_asking": 9}
        await adapter.send(_steps(crash))
        items = await _until(stream, _asked)
        items += await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        after = await _until(stream, _turn_end)
        await adapter.stop()
        return session, adapter.session_id, items, after, crashed.returncode

    before, now, items, after, code = _run(body)
    assert before == now
    assert _kinds(items)[-3:] == ["Withdrawn", "error", "turn_end"]
    assert code == 9 or sys.platform == "win32"
    assert f"(exit code {code})." in items[-2]["message"] and not items[-2]["fatal"]
    assert items[-1]["stop"] == "error"
    assert "remember this" in "".join(i.get("delta", "") for i in after if isinstance(i, dict))
    assert len(_lines(state, "processes.jsonl")) == 2
    (patched,) = _sent(state, "patch", "/session/")
    assert patched["body"]["permission"][0]["action"] == "ask"


def test_a_resume_that_is_not_found_starts_a_new_conversation(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        items = await _started(adapter, stream, resume="ses_gone")
        await adapter.stop()
        return adapter, items

    adapter, items = _run(body)
    assert items[0]["message"] == server_.NOT_RESUMED.format(id="ses_gone")
    assert adapter.session_id != "ses_gone"


def test_a_patch_that_does_not_keep_the_rules_refuses_the_resume(
    tmp_path, root, state, monkeypatch
):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        session = adapter.session_id
        await adapter.stop()
        _setup(monkeypatch, patch_wrong=True, post_echo_extra=[{"permission": "x"}])
        again = _adapter(tmp_path, root)
        stream = again.messages()
        items = await _started(again, stream, resume=session)
        await again.send("hello")
        items += [await asyncio.wait_for(anext(stream), WAIT)]
        await again.stop()
        return items

    items = _run(body)
    assert _kinds(items) == ["error", "session", "error"]
    assert items[0]["fatal"] and server_.NOT_KEPT in items[0]["message"]
    assert items[2]["fatal"]


def test_a_new_session_whose_rules_are_not_echoed_is_refused(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, post_echo_extra=[{"permission": "x"}])

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        items = await _started(adapter, stream)
        await adapter.stop()
        return items

    items = _run(body)
    assert server_.NOT_KEPT in items[0]["message"]


@pytest.mark.parametrize(
    "setup, said",
    [
        ({"config": {"share": "auto"}}, 'share is "auto", not "disabled"'),
        ({"config": {"permission": {"*": "allow"}}}, 'permission["*"] is "allow"'),
        ({"no_ready": True}, server_.NOT_READY),
        ({"exit_at_start": True}, "refusing to start"),
    ],
)
def test_a_server_off_the_webapps_settings_is_refused_and_no_prompt_is_sent(
    tmp_path, root, state, monkeypatch, setup, said
):
    _setup(monkeypatch, **setup)
    monkeypatch.setattr(server_, "READY_FILE_WAIT", 0.2)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        items = await _started(adapter, stream)
        await adapter.send("hello")
        items.append(await asyncio.wait_for(anext(stream), WAIT))
        await adapter.stop()
        return items

    items = _run(body)
    assert _kinds(items) == ["error", "session", "error"]
    assert items[0]["fatal"] and said in items[0]["message"]
    assert items[2] == items[0]
    assert not _sent(state, "post", "/session")


def test_a_saved_permission_is_deleted(tmp_path, root, state, monkeypatch, capsys):
    _setup(monkeypatch, saved=["sav_1"])

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        await adapter.stop()

    _run(body)
    assert _lines(state, "deleted.jsonl") == ["sav_1"]
    assert "deleted a permission" in capsys.readouterr().err


def test_a_slow_project_is_starting_until_ready_and_one_past_the_limit_is_refused(
    tmp_path, root, state, monkeypatch
):
    gate = tmp_path / "go"
    _setup(monkeypatch, held=str(gate))

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await eventually(lambda: _sent(state, "get", "/config"))
        noted = adapter.note
        gate.touch()
        await _until(stream, _ready)
        ready = adapter.note
        await adapter.stop()
        gate.unlink()
        late = _adapter(tmp_path, root)
        late.ready_timeout = 0.2
        stream = late.messages()
        items = await _started(late, stream)
        await late.stop()
        return noted, ready, items

    noted, ready, items = _run(body)
    assert noted == opencode.NOTE and ready is None
    assert items[0]["message"].startswith(server_.SLOW.format(seconds=0.2))


def test_an_event_stream_that_does_not_open_in_time_is_refused(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, slow_events=2)

    async def body():
        adapter = _adapter(tmp_path, root)
        adapter.ready_timeout = 0.3
        stream = adapter.messages()
        items = await _started(adapter, stream)
        await adapter.stop()
        return items

    items = _run(body)
    assert items[0]["fatal"]
    assert items[0]["message"].startswith(server_.SLOW.format(seconds=0.3))


def test_a_server_that_never_names_its_port_is_refused(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, silent=True)
    monkeypatch.setattr(server_, "PORT_TIMEOUT", 0.5)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        items = await _started(adapter, stream)
        await adapter.stop()
        return items

    items = _run(body)
    assert "within 0.5 s" in items[0]["message"]


def test_a_program_that_cannot_run_is_refused(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root, program=(str(tmp_path / "no-such-opencode"),))
        stream = adapter.messages()
        items = await _started(adapter, stream)
        await adapter.stop()
        return items

    items = _run(body)
    assert items[0]["fatal"] and "could not start" in items[0]["message"]


def test_a_wrong_password_is_refused_by_the_server(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        client = _local_http.Client(adapter._server.port, "wrong")
        with pytest.raises(_local_http.HttpError) as caught:
            await client.call("GET", "/config")
        await adapter.stop()
        return caught.value.status

    assert _run(body) == 401


def test_a_question_a_call_with_no_tool_and_a_patch_over_two_files(tmp_path, root, state):
    patch = "*** Begin Patch\n*** Add File: content/a.md\n+a\n*** Add File: content/b.md\n+b\n"

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        steps = _steps(
            {"question": True},
            {"tool": "bash", "input": {"command": "ls"}, "no_tool": True},
            {"tool": "apply_patch", "input": {"patchText": patch}, "as": "edit"},
        )
        await adapter.send(steps)
        items = await _until(stream, _asked)
        await adapter.answer(items[-1], False)
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    request = next(i for i in items if _asked(i))
    assert request.actions == (WriteFile("content/a.md"), WriteFile("content/b.md"))
    refusal = next(i for i in items if isinstance(i, dict) and i["kind"] == "refusal")
    assert refusal["message"] == _opencode_items.QUESTION
    assert [q["action"] for q in _lines(state, "questions.jsonl")] == ["reject"]
    error = next(i for i in items if isinstance(i, dict) and i["kind"] == "error")
    assert error["message"] == _opencode_items.NO_TOOL


@pytest.mark.parametrize("step", [{"unknown": "probe"}, {"unasked": "bash"}])
def test_a_tool_that_ran_without_asking_stops_the_turn(tmp_path, root, state, step):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        await adapter.send(_steps(step))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    tool = step.get("unknown") or step.get("unasked")
    errors = [i["message"] for i in items if isinstance(i, dict) and i["kind"] == "error"]
    assert errors == [_opencode_items.TRIPPED.format(tool=tool)]
    assert items[-1]["stop"] == "interrupted"
    assert _sent(state, "post", "/session/")[-1]["path"].endswith("/abort")


def test_a_session_error_and_an_unreadable_event_are_errors(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        await adapter.send(_steps({"raw": "not json"}, {"error": "the model is down"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    errors = [i["message"] for i in items if isinstance(i, dict) and i["kind"] == "error"]
    assert errors[0].endswith("is not JSON; it was skipped.")
    assert "the model is down" in errors[1]
    assert items[-1]["stop"] == "error"


def test_an_event_the_reader_cannot_read_is_an_error_and_the_pump_goes_on(
    tmp_path, root, state, monkeypatch
):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        real = adapter._reader.read

        def broken(event):
            if event.get("type") == "message.part.delta":
                raise RuntimeError("odd shape")
            return real(event)

        monkeypatch.setattr(adapter._reader, "read", broken)
        await adapter.send(_steps({"text": "hi"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert "odd shape" in items[0]["message"]
    assert items[-1]["stop"] == "done"


def test_the_event_stream_ending_ends_the_server_and_the_turn(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        await adapter.send(_steps({"end_stream": True}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = _run(body)
    assert items[-2]["kind"] == "error" and "exited unexpectedly" in items[-2]["message"]
    assert items[-1]["stop"] == "error"


def test_stopping_mid_turn_withdraws_and_ends_the_turn_with_no_error(tmp_path, root, state):
    scope_file = tmp_path / "chitragupta-webapp-scope" / "scope-0123456789abcdef"

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        assert _opencode_plugin_files.ready(scope_file)
        await adapter.send(_steps({"tool": "bash", "input": {"command": "ls"}}))
        items = await _until(stream, _asked)
        await adapter.stop()
        rest = [item async for item in stream]
        return items, rest

    items, rest = _run(body)
    assert _kinds(rest) == ["Withdrawn", "turn_end"]
    assert rest[-1]["stop"] == "interrupted"
    assert not list(scope_file.parent.glob("*.opencode-plugin.*"))


def test_kill_ends_the_server_at_once_and_a_failed_prompt_ends_the_turn(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        adapter.kill()
        stream = adapter.messages()
        await _started(adapter, stream)
        adapter._reader.session_id = "ses/../gone"
        await adapter.send("hello")
        items = await _until(stream, _turn_end)
        adapter.kill()
        await adapter.stop()
        return items

    items = _run(body)
    assert _kinds(items) == ["error", "turn_end"]
    assert "did not take the prompt" in items[0]["message"]
    assert items[-1]["stop"] == "error"


def test_answering_after_the_server_is_gone_is_harmless(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        await adapter.send(_steps({"tool": "bash", "input": {"command": "ls"}}))
        request = (await _until(stream, _asked))[-1]
        adapter._client = None
        await adapter.answer(request, True)
        await adapter.interrupt()
        await adapter.stop()

    _run(body)


def test_a_prompt_before_start_starts_the_server_and_an_idle_interrupt_sends_nothing(
    tmp_path, root, state
):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.interrupt()
        await adapter.send(_steps({"text": "hi"}))
        items = await _until(stream, _turn_end)
        await adapter.interrupt()
        await adapter.stop()
        return items

    items = _run(body)
    assert _kinds(items) == ["session", "text", "turn_end"]
    assert not [r for r in _lines(state, "requests.jsonl") if r["path"].endswith("/abort")]


def test_stopping_while_it_starts_reports_nothing(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, held=str(tmp_path / "never"))

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await eventually(lambda: _sent(state, "get", "/config"))
        await adapter.stop()
        return [item async for item in stream]

    assert _kinds(_run(body)) == ["session"]


def test_stopping_an_adapter_never_started_ends_its_stream(tmp_path, root, state):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.stop()
        return [item async for item in stream]

    assert _run(body) == []


def test_a_server_that_ignores_terminate_is_killed(tmp_path, root, state, monkeypatch):
    monkeypatch.setattr(opencode, "STOP_GRACE", 0.2)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        process = adapter._server.process
        monkeypatch.setattr(process, "terminate", lambda: None)
        adapter._ended(None)
        await adapter.stop()
        return process.returncode

    assert _run(body) is not None


@pytest.mark.parametrize("stage", ["launch", "ready", "open_session"])
def test_stopping_during_any_stage_of_the_start_leaves_no_server(
    tmp_path, root, state, monkeypatch, stage
):
    launched = []
    real_launch, real = server_.launch, getattr(server_, stage)
    done, release = asyncio.Event(), asyncio.Event()

    async def launch(*args):
        launched.append(await real_launch(*args))
        return launched[-1]

    async def held(*args):
        found = await (launch(*args) if stage == "launch" else real(*args))
        done.set()
        await release.wait()
        return found

    monkeypatch.setattr(server_, "launch", launch)
    monkeypatch.setattr(server_, stage, held)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await done.wait()
        stopping = asyncio.create_task(adapter.stop())
        while not adapter._stopping:
            await asyncio.sleep(0)
        release.set()
        await stopping
        return [item async for item in stream], launched[0].process

    items, process = _run(body)
    assert _kinds(items) == ["session"]
    assert process.returncode is not None


def test_killing_while_it_launches_leaves_no_process(tmp_path, root, state, monkeypatch):
    launched, release = [], asyncio.Event()
    real_launch = server_.launch

    async def launch(*args):
        launched.append(await real_launch(*args))
        await release.wait()
        return launched[-1]

    monkeypatch.setattr(server_, "launch", launch)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await adapter.start()
        await eventually(lambda: launched)
        adapter.kill()
        process = launched[0].process
        code = await asyncio.wait_for(process.wait(), WAIT)
        release.set()
        await adapter.stop()
        return code, [item async for item in stream]

    code, items = _run(body)
    assert code is not None
    assert _kinds(items) == ["session"]


@pytest.mark.parametrize(
    "method, path, answer",
    [
        ("GET", "/config", None),
        ("GET", "/config", []),
        ("GET", "/api/permission/saved", []),
        ("GET", "/api/permission/saved", {"data": ["sav_1"]}),
        ("POST", "/session", "ses_1"),
        ("POST", "/session", []),
    ],
)
def test_an_answer_of_an_unexpected_shape_fails_the_start_and_leaves_no_server(
    tmp_path, root, state, monkeypatch, method, path, answer
):
    real = _local_http.Client.call

    async def call(self, method_, path_, body=None, timeout=_local_http.CALL_TIMEOUT):
        if (method_, path_) == (method, path):
            return answer
        return await real(self, method_, path_, body, timeout)

    monkeypatch.setattr(_local_http.Client, "call", call)

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        items = await _started(adapter, stream)
        process = adapter._server.process
        await adapter.send("hello")
        items.append(await asyncio.wait_for(anext(stream), WAIT))
        await adapter.stop()
        return items, process

    items, process = _run(body)
    assert _kinds(items) == ["error", "session", "error"]
    assert items[0]["fatal"] and items[2] == items[0]
    assert process.returncode is not None
    assert not _sent(state, "post", "/session/")


class _Held:
    returncode = None

    def terminate(self):
        pass

    def kill(self):
        pass

    def wait(self):
        return asyncio.get_running_loop().create_future()


def test_a_server_whose_pipes_stay_open_still_ends_and_says_nothing(monkeypatch):
    monkeypatch.setattr(server_, "PIPE_WAIT", 0.1)

    async def body():
        stderr = asyncio.get_running_loop().create_future()
        server = server_.Server(_Held(), "pw", stderr)
        await server.end(0.1)
        said = await server.said()
        stderr.cancel()
        return said

    assert _run(body) == ""


PROVIDERS = [
    {
        "id": "hub",
        "name": "Hub",
        "models": {
            "org/model-a": {"name": "Model A", "variants": {"low": {}, "high": {}}},
            "model-b": {},
        },
    }
]


def test_the_models_wait_for_the_start_and_carry_their_variants(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, providers=PROVIDERS)

    async def body():
        adapter = _adapter(tmp_path, root)
        await adapter.start()
        found = await adapter.models()
        await adapter.stop()
        return found

    assert _run(body) == [
        {
            "id": "hub/org/model-a",
            "name": "Model A (Hub)",
            "resolved": None,
            "efforts": ["low", "high"],
        },
        {"id": "hub/model-b", "name": "model-b (Hub)", "resolved": None, "efforts": []},
    ]


def test_an_opencode_that_did_not_start_offers_no_models(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, config={"share": "auto"})

    async def body():
        adapter = _adapter(tmp_path, root)
        await adapter.start()
        found = await adapter.models()
        await adapter.stop()
        return found

    assert _run(body) == []


@pytest.mark.parametrize(
    ("choice", "carried"),
    [
        (None, {}),
        (
            {"model": "hub/org/model-a", "effort": "high"},
            {"model": {"providerID": "hub", "modelID": "org/model-a"}, "variant": "high"},
        ),
        (
            {"model": "hub/model-b", "effort": None},
            {"model": {"providerID": "hub", "modelID": "model-b"}},
        ),
    ],
)
def test_every_prompt_carries_the_choice_and_nothing_else(tmp_path, root, state, choice, carried):
    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        if choice:
            await adapter.choose(choice)
        for text in ("one", "two"):
            await adapter.send(text)
            await _until(stream, _turn_end)
        await adapter.stop()

    _run(body)
    sent = [r["body"] for r in _sent(state, "post") if r["path"].endswith("/prompt_async")]
    assert [{k: v for k, v in b.items() if k != "parts"} for b in sent] == [carried] * 2


def test_the_sessions_model_is_reported_once(tmp_path, root, state, monkeypatch):
    _setup(monkeypatch, ran={"providerID": "hub", "modelID": "model-b"})

    async def body():
        adapter = _adapter(tmp_path, root)
        stream = adapter.messages()
        await _started(adapter, stream)
        found = []
        for text in ("one", "two"):
            await adapter.send(text)
            found += await _until(stream, _turn_end)
        await adapter.stop()
        return [item for item in found if isinstance(item, Reported)]

    assert _run(body) == [Reported("hub/model-b")]
