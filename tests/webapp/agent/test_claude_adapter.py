import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.scope import VARIABLE
from chitragupta.webapp.agent import _resume
from chitragupta.webapp.agent import claude
from chitragupta.webapp.agent.adapter import ApprovalRequest, Withdrawn
from tests.webapp.agent.agent_app import eventually

FAKE = Path(__file__).with_name("fake_claude.py")
WAIT = 20


@pytest.fixture
def state(tmp_path, monkeypatch):
    directory = tmp_path / "state"
    directory.mkdir()
    monkeypatch.setenv("FAKE_CLAUDE_STATE", str(directory))
    return directory


def _adapter(tmp_path, program=None):
    return claude.ClaudeAdapter(
        program or (sys.executable, str(FAKE)),
        cwd=tmp_path,
        settings=tmp_path / "claude-settings.json",
        scope_file=tmp_path / "scope-0123456789abcdef",
    )


def _runs(state):
    lines = (state / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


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


def _text(items):
    return "".join(
        item["delta"] for item in items if isinstance(item, dict) and item["kind"] == "text"
    )


def _kinds(items):
    return [item["kind"] if isinstance(item, dict) else type(item).__name__ for item in items]


def test_two_prompts_share_one_process_and_context(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        assert adapter.session_id is None and adapter.resume is None
        await adapter.send(_steps({"text": "one two three", "chunks": 3}))
        first = await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        second = await _until(stream, _turn_end)
        await adapter.stop()
        assert await anext(stream, "ended") == "ended"
        return adapter, first, second

    adapter, first, second = asyncio.run(body())
    assert [item["delta"] for item in first if item["kind"] == "text"] == ["one t", "wo th", "ree"]
    assert _kinds(first)[-1] == "turn_end"
    assert '"one two three"' in _text(second)
    assert first[-1]["session_id"] == second[-1]["session_id"] == adapter.session_id
    assert adapter.resume == _resume.claude(adapter.session_id)
    assert len(_runs(state)) == 1


def test_the_command_line_the_settings_and_the_scope_variable(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("hello")
        await _until(stream, _turn_end)
        await adapter.stop()

    asyncio.run(body())
    (run,) = _runs(state)
    assert run["argv"] == [*claude.FLAGS, "--settings", str(tmp_path / "claude-settings.json")]
    assert "--dangerously-skip-permissions" not in run["argv"]
    assert "--allowedTools" not in run["argv"]
    assert run["scope"] == str(tmp_path / "scope-0123456789abcdef")
    assert Path(run["cwd"]).resolve() == tmp_path.resolve()


def test_claude_starts_with_bash_held_to_the_project_directory(tmp_path, state, monkeypatch):
    monkeypatch.setenv("CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR", "0")

    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("hello")
        await _until(stream, _turn_end)
        await adapter.stop()

    asyncio.run(body())
    (run,) = _runs(state)
    assert run["keeps_directory"] == "1"


def test_an_approval_allowed_runs_with_its_input_and_one_denied_reaches_the_model(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        tool = {"tool": "Bash", "input": {"command": "ls content"}}
        await adapter.send(_steps(tool, tool))
        items = await _until(stream, lambda item: isinstance(item, ApprovalRequest))
        first = items[-1]
        await adapter.answer(first, True)
        await adapter.answer(first, False, "too late")
        items += await _until(stream, lambda item: isinstance(item, ApprovalRequest))
        await adapter.answer(items[-1], False, "Refused by the person")
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return first, items

    first, items = asyncio.run(body())
    assert first.action == Command("ls content")
    assert (first.tool, first.agent) == ("Bash", None)
    assert first.call.startswith("toolu_")
    results = [item for item in items if isinstance(item, dict) and item["kind"] == "result"]
    assert [(r["ok"], r["output"]) for r in results] == [
        (True, 'ran {"command": "ls content"}'),
        (False, "Refused by the person"),
    ]


def test_an_interrupt_ends_a_streaming_turn_and_the_next_prompt_works(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"text": "x" * 40, "chunks": 40, "delay": 0.2}))
        await _until(stream, lambda item: item["kind"] == "text")
        await adapter.interrupt()
        interrupted = await _until(stream, _turn_end)
        await adapter.send("after")
        after = await _until(stream, _turn_end)
        await adapter.stop()
        return interrupted, after

    interrupted, after = asyncio.run(body())
    assert interrupted[-1]["stop"] == "interrupted"
    assert len(_text(interrupted)) < 39
    assert (_text(after), after[-1]["stop"]) == ("after", "done")


def test_a_turn_begun_before_the_prompt_was_read_does_not_end_it(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"echo": True}, {"text": "one"}))
        await _until(stream, _turn_end)
        await adapter.send(
            _steps({"text": "stray"}, {"over": True}, {"echo": True}, {"text": "two"})
        )
        both = await _until(stream, _turn_end)
        await adapter.send(_steps({"text": "stray"}, {"over": True}, {"wait": 30}))
        await _until(stream, lambda item: _kinds([item]) == ["text"])
        await eventually(lambda: adapter._reader.held)
        await adapter.interrupt()
        stopped = await _until(stream, _turn_end)
        await adapter.stop()
        return both, stopped

    both, stopped = asyncio.run(body())
    assert _kinds(both) == ["text", "Echoed", "text", "turn_end"]
    assert stopped[-1]["stop"] == "interrupted"


def test_an_interrupt_withdraws_a_pending_approval(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"tool": "Bash", "input": {"command": "touch x"}}))
        (*_, request) = await _until(stream, lambda item: isinstance(item, ApprovalRequest))
        await adapter.interrupt()
        items = await _until(stream, _turn_end)
        await adapter.answer(request, True)
        await adapter.send("after")
        items += await _until(stream, _turn_end)
        await adapter.stop()
        return request, items

    request, items = asyncio.run(body())
    assert items[0] == Withdrawn(request.request)
    assert _kinds(items) == ["Withdrawn", "result", "turn_end", "text", "turn_end"]
    assert items[2]["stop"] == "interrupted"


def _asked(count):
    def done(items):
        return sum(isinstance(item, ApprovalRequest) for item in items) == count

    return done


async def _requests(stream, count):
    found = []
    while not _asked(count)(found):
        found.append(await asyncio.wait_for(anext(stream), WAIT))
    return [item for item in found if isinstance(item, ApprovalRequest)]


def test_two_approvals_wait_at_once_and_each_answer_reaches_its_own_call(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        together = [
            {"tool": "Bash", "input": {"command": "ls one"}},
            {"tool": "Bash", "input": {"command": "ls two"}},
        ]
        await adapter.send(_steps({"together": together}))
        first, second = await _requests(stream, 2)
        await adapter.answer(second, True)
        await adapter.answer(first, False, "Refused by the person")
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return first, second, items

    first, second, items = asyncio.run(body())
    assert (first.action, second.action) == (Command("ls one"), Command("ls two"))
    results = [item for item in items if isinstance(item, dict) and item["kind"] == "result"]
    assert [(r["call"], r["ok"], r["output"]) for r in results] == [
        (first.call, False, "Refused by the person"),
        (second.call, True, 'ran {"command": "ls two"}'),
    ]


def test_an_interrupt_withdraws_both_approvals_waiting_at_once(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        tool = {"tool": "Bash", "input": {"command": "touch x"}}
        await adapter.send(_steps({"together": [tool, tool]}))
        requests = await _requests(stream, 2)
        await adapter.interrupt()
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return requests, items

    requests, items = asyncio.run(body())
    assert items[:2] == [Withdrawn(request.request) for request in requests]
    assert _kinds(items)[2:] == ["result", "result", "turn_end"]
    assert items[-1]["stop"] == "interrupted"


def test_resume_starts_the_same_conversation_in_a_new_process(tmp_path, state):
    async def first_run():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("remember MARKER-7")
        await _until(stream, _turn_end)
        await adapter.stop()
        return adapter.session_id

    async def second_run(session_id):
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start(resume=session_id)
        assert adapter.session_id == session_id
        await adapter.send(_steps({"recall": True}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    session_id = asyncio.run(first_run())
    items = asyncio.run(second_run(session_id))
    assert "remember MARKER-7" in _text(items)
    assert items[-1]["session_id"] == session_id
    assert _runs(state)[1]["argv"][-2:] == ["--resume", session_id]


def test_an_unexpected_exit_ends_the_turn_and_the_next_prompt_resumes(tmp_path, state):
    async def crash():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("remember MARKER-9")
        await _until(stream, _turn_end)
        session_id = adapter.session_id
        await adapter.send(_steps({"text": "going"}, {"exit": 3, "stderr": "boom on stderr"}))
        crashed = await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        resumed = await _until(stream, _turn_end)
        await adapter.stop()
        return session_id, crashed, resumed

    session_id, crashed, resumed = asyncio.run(crash())
    assert _kinds(crashed) == ["text", "error", "turn_end"]
    error = crashed[1]
    assert "exit code 3" in error["message"] and "boom on stderr" in error["message"]
    assert not error["fatal"]
    assert crashed[-1]["stop"] == "error"
    assert "remember MARKER-9" in _text(resumed)
    runs = _runs(state)
    assert len(runs) == 2
    assert runs[1]["argv"][-2:] == ["--resume", session_id]


def test_a_crash_with_an_approval_pending_withdraws_it(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"tool": "Bash", "input": {"command": "ls"}}))
        (*_, request) = await _until(stream, lambda item: isinstance(item, ApprovalRequest))
        adapter._process.kill()
        items = await _until(stream, _turn_end)
        await adapter.answer(request, True)
        await adapter.stop()
        return request, items

    request, items = asyncio.run(body())
    assert items[0] == Withdrawn(request.request, "closed")
    assert _kinds(items) == ["Withdrawn", "error", "turn_end"]


def test_an_idle_crash_reports_an_error_and_ends_no_turn(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        adapter._process.kill()
        error = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.send("again")
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return error, items

    error, items = asyncio.run(body())
    assert error["kind"] == "error" and not error["fatal"]
    assert _text(items) == "again"
    assert "--resume" not in _runs(state)[-1]["argv"]


class BrokenStdin:
    def is_closing(self):
        return False

    def write(self, data):
        pass

    async def drain(self):
        raise BrokenPipeError

    def close(self):
        pass


def test_a_prompt_whose_write_fails_is_sent_again_after_a_restart(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        adapter._process.kill()
        await adapter._pumping
        adapter._process.stdin = BrokenStdin()
        original = adapter._alive
        adapter._alive = lambda: True
        await adapter.send("again")
        adapter._alive = original
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = asyncio.run(body())
    assert _kinds(items) == ["error", "text", "turn_end"]
    assert _text(items) == "again"


def test_an_unknown_control_request_is_refused(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"control": "mystery"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = asyncio.run(body())
    assert _kinds(items) == ["error", "text", "turn_end"]
    assert "mystery" in items[0]["message"]
    assert _text(items) == "answered error"


def test_a_line_that_is_not_json_is_reported_and_skipped(tmp_path, state):
    script = tmp_path / "noise.py"
    script.write_text(
        "import sys\nprint('not json', flush=True)\nprint('[1]', flush=True)\nsys.stdin.read()\n",
        encoding="utf-8",
    )

    async def body():
        adapter = _adapter(tmp_path, (sys.executable, str(script)))
        stream = adapter.messages()
        await adapter.start()
        error = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return error, await anext(stream, "ended")

    error, ended = asyncio.run(body())
    assert error["kind"] == "error" and "not JSON" in error["message"]
    assert ended == "ended"


def test_a_message_of_an_unexpected_shape_is_reported_and_reading_goes_on(tmp_path, state):
    script = tmp_path / "odd.py"
    script.write_text(
        "import sys\n"
        'print(\'{"type": "stream_event", "event": "odd"}\', flush=True)\n'
        'print(\'{"type": "result", "is_error": false}\', flush=True)\n'
        "sys.stdin.read()\n",
        encoding="utf-8",
    )

    async def body():
        adapter = _adapter(tmp_path, (sys.executable, str(script)))
        stream = adapter.messages()
        await adapter.start()
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = asyncio.run(body())
    assert _kinds(items) == ["error", "turn_end"]
    assert "could not read" in items[0]["message"]


def test_an_overlong_line_is_dropped_and_reading_goes_on(tmp_path, state, monkeypatch):
    monkeypatch.setattr(claude, "LINE_LIMIT", 1024)

    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"text": "y" * 4096}, {"text": "short"}))
        items = await _until(stream, _turn_end)
        await adapter.stop()
        return items

    items = asyncio.run(body())
    assert any(item["kind"] == "error" and "too long" in item["message"] for item in items)
    assert "short" in _text(items)


def test_a_program_that_cannot_start_is_a_fatal_error(tmp_path):
    async def body():
        adapter = _adapter(tmp_path, (str(tmp_path / "no-such-claude"),))
        stream = adapter.messages()
        await adapter.start()
        error = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.interrupt()
        await adapter.send("hello")
        again = await asyncio.wait_for(anext(stream), WAIT)
        await adapter.stop()
        return error, again

    error, again = asyncio.run(body())
    assert error["kind"] == "error" and error["fatal"]
    assert "could not start" in error["message"]
    assert again == error


def test_stop_terminates_a_process_that_ignores_end_of_input(tmp_path, state, monkeypatch):
    monkeypatch.setattr(claude, "STOP_GRACE", 0.5)

    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"linger": 60}))
        await _until(stream, _turn_end)
        await adapter.stop()
        return adapter._process.returncode, await anext(stream, "ended")

    returncode, ended = asyncio.run(body())
    assert returncode != 0
    assert ended == "ended"


def test_stop_mid_turn_withdraws_and_interrupts_without_an_error(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send(_steps({"tool": "Bash", "input": {"command": "ls"}}))
        (*_, request) = await _until(stream, lambda item: isinstance(item, ApprovalRequest))
        await adapter.stop()
        rest = [item async for item in stream]
        return request, rest

    request, rest = asyncio.run(body())
    assert rest[0] == Withdrawn(request.request, "closed")
    assert _kinds(rest) == ["Withdrawn", "turn_end"]
    assert rest[1]["stop"] == "interrupted"


def test_stop_before_start_ends_the_stream(tmp_path):
    async def body():
        adapter = _adapter(tmp_path)
        await adapter.stop()
        return [item async for item in adapter.messages()]

    assert asyncio.run(body()) == []


def test_the_settings_file_holds_only_the_ask_hook(tmp_path):
    path = claude.write_settings(tmp_path)
    assert path == tmp_path / claude.SETTINGS_NAME
    settings = json.loads(path.read_text(encoding="utf-8"))
    (entry,) = settings["hooks"]["PreToolUse"]
    assert list(settings) == ["hooks"] and list(settings["hooks"]) == ["PreToolUse"]
    assert entry["matcher"] == "*"
    (hook,) = entry["hooks"]
    assert hook["type"] == "command" and hook["timeout"] == 10
    assert hook["command"] == claude.hook_command()
    assert sorted(p.name for p in tmp_path.iterdir()) == [claude.SETTINGS_NAME]


@pytest.mark.parametrize("platform", ["posix", "nt"])
def test_the_hook_command_runs_the_hook_isolated(monkeypatch, platform):
    monkeypatch.setattr(claude.os, "name", platform)
    command = claude.hook_command("/opt/my python/bin/python3")
    hook = str(claude.HOOK)
    if platform == "nt":
        assert command == f'"/opt/my python/bin/python3" -I -S "{hook}"'
    else:
        assert command.startswith("'/opt/my python/bin/python3' -I -S ")
        assert command.endswith(hook) or command.endswith(f"'{hook}'")
    assert claude.HOOK.name == "_ask_hook.py"
    assert claude.HOOK.is_file()
    assert VARIABLE == "CHITRAGUPTA_WRITE_SCOPE_FILE"


def test_kill_before_start_does_nothing(tmp_path):
    _adapter(tmp_path).kill()


def test_claude_environment_is_the_servers(tmp_path):
    assert _adapter(tmp_path).environment is os.environ


A_HIGH = {"model": "model-a", "effort": "high"}


def _ends_with(run, *flags):
    return run["argv"][-len(flags) :] == list(flags)


@pytest.mark.parametrize("delay", ["0", "0.3"])
def test_the_models_come_from_the_initialize_reply(tmp_path, state, monkeypatch, delay):
    monkeypatch.setenv("FAKE_CLAUDE_MODELS", "1")
    monkeypatch.setenv("FAKE_CLAUDE_LIST_DELAY", delay)

    async def body():
        adapter = _adapter(tmp_path)
        await adapter.start()
        found = await asyncio.wait_for(adapter.models(), WAIT)
        await adapter.stop()
        return found

    assert asyncio.run(body()) == [
        {"id": "model-a", "name": "Model A", "resolved": "model-a-1", "efforts": ["low", "high"]},
        {"id": "model-b", "name": "Model B", "resolved": None, "efforts": []},
    ]


def test_a_process_that_ends_without_a_list_offers_nothing(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        await adapter.start()
        await adapter.stop()
        return await asyncio.wait_for(adapter.models(), WAIT)

    assert asyncio.run(body()) == []


def test_a_choice_restarts_the_empty_process_quietly_and_outlives_a_crash(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.choose(A_HIGH)
        await adapter.send("hello")
        first = await _until(stream, _turn_end)
        await adapter.send(_steps({"exit": 3}))
        await _until(stream, _turn_end)
        await adapter.send(_steps({"recall": True}))
        last = await _until(stream, _turn_end)
        await adapter.stop()
        return adapter, first, last

    adapter, first, last = asyncio.run(body())
    assert "error" not in _kinds(first)
    assert "hello" in _text(last)
    empty, chosen, again = _runs(state)
    assert "--model" not in empty["argv"] and "--effort" not in empty["argv"]
    assert _ends_with(chosen, "--model", "model-a", "--effort", "high")
    assert "--resume" not in chosen["argv"]
    flags = ("--resume", adapter.session_id, "--model", "model-a", "--effort", "high")
    assert _ends_with(again, *flags)


def test_a_choice_on_a_resumed_conversation_keeps_it(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.send("remember me")
        await _until(stream, _turn_end)
        await adapter.stop()
        resumed = _adapter(tmp_path)
        stream = resumed.messages()
        await resumed.start(adapter.session_id)
        await resumed.choose({"model": "model-b", "effort": None})
        await resumed.send(_steps({"recall": True}))
        found = await _until(stream, _turn_end)
        await resumed.stop()
        return adapter.session_id, found

    session_id, found = asyncio.run(body())
    assert "remember me" in _text(found)
    assert _ends_with(_runs(state)[-1], "--resume", session_id, "--model", "model-b")


def test_an_interrupt_right_after_a_choice_reaches_the_new_process(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        stream = adapter.messages()
        await adapter.start()
        await adapter.choose(A_HIGH)
        sending = asyncio.create_task(
            adapter.send(_steps({"text": "slow " * 40, "chunks": 40, "delay": 0.1}))
        )
        await asyncio.sleep(0)
        await adapter.interrupt()
        await sending
        found = await _until(stream, _turn_end)
        await adapter.stop()
        return found[-1]["stop"]

    assert asyncio.run(body()) == "interrupted"


def test_a_stop_while_the_process_starts_leaves_nothing_running(tmp_path, state, monkeypatch):
    real, spawned = asyncio.create_subprocess_exec, []

    async def body():
        adapter = _adapter(tmp_path)

        async def spawn(*args, **kwargs):
            process = await real(*args, **kwargs)
            spawned.append(process)
            if len(spawned) == 2:
                await adapter.stop()
            return process

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        await adapter.start()
        await adapter.choose(A_HIGH)
        await adapter.start()
        await adapter.send("hello")
        return [process.returncode for process in spawned]

    codes = asyncio.run(asyncio.wait_for(body(), WAIT))
    assert len(codes) == 2 and None not in codes


def test_a_claude_that_cannot_start_offers_nothing(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path, program=(str(tmp_path / "missing"),))
        await adapter.start()
        return await asyncio.wait_for(adapter.models(), WAIT)

    assert asyncio.run(body()) == []


def test_a_choice_before_the_first_start_is_on_its_command_line(tmp_path, state):
    async def body():
        adapter = _adapter(tmp_path)
        await adapter.choose(A_HIGH)
        await adapter.start()
        await adapter.stop()
        return adapter

    adapter = asyncio.run(body())
    assert adapter.command()[-4:] == ["--model", "model-a", "--effort", "high"]
