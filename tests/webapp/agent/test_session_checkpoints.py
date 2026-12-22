import asyncio

import pytest

from chitragupta.core.draft.authorship import joined
from chitragupta.core.draft.dossier._checkpoints import checkpoint
from chitragupta.webapp.agent._session_kit import Busy, Working
from chitragupta.webapp.agent._turn_checkpoints import TurnCheckpoints
from tests.webapp.agent.test_session import _drained
from tests.webapp.agent.test_session_tokens import DRAFT, END, FATAL, _made


class Taken:
    def __init__(self, fails=False):
        self.calls = []
        self.turns = []
        self.fails = fails

    async def __call__(self, fn, *args):
        if fn is joined:
            self.calls.append((args[0].name, "joined", args[1:]))
        if fn is not checkpoint:
            return None
        self.turns.append(args[4])
        self.calls.append((args[0].name, args[1], args[3]))
        if self.fails:
            raise OSError("disk full")
        return None


def _turns(found, adapter, items, run):
    async def body():
        await found.start()
        for item in items:
            await found.prompt("go")
            adapter.queue.put_nowait(item)
            await _drained(adapter)
        await found.close()

    asyncio.run(body())


def test_a_turn_with_a_bound_draft_checkpoints_start_then_end(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, run=run)

    _turns(found, adapter, [END], run)

    assert run.calls == [("a.md", "start", ("codex", "s1")), ("a.md", "end", ("codex", "s1"))]


def test_two_turns_keep_start_end_order(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, run=run)

    _turns(found, adapter, [END, END], run)

    assert [phase for _name, phase, _where in run.calls] == ["start", "end", "start", "end"]


def test_each_turn_has_one_id_of_its_own(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, run=run)

    _turns(found, adapter, [END, END], run)

    first, ended, second, ended_again = run.turns
    assert first == ended != second == ended_again


def test_a_session_named_mid_turn_joins_it_once(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, run=run, session_id=None)

    async def body():
        await found.start()
        await found.prompt("go")
        for text in ("a", "b"):
            adapter.queue.put_nowait({"kind": "text", "seq": 0, "agent": None, "delta": text})
            await _drained(adapter)
            adapter.session_id = "s9"
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        await found.close()

    asyncio.run(body())

    assert run.calls == [
        ("a.md", "start", ("codex", "")),
        ("a.md", "joined", (run.turns[0], "s9")),
        ("a.md", "end", ("codex", "s9")),
    ]


def test_a_fatal_error_checkpoints_the_end(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, run=run)

    _turns(found, adapter, [FATAL], run)

    assert [phase for _name, phase, _where in run.calls] == ["start", "end"]


def test_no_binding_checkpoints_nothing(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, draft=None, run=run)

    _turns(found, adapter, [END], run)

    assert run.calls == []


def test_an_unknown_session_id_is_recorded_empty(tmp_path):
    run = Taken()
    found, adapter, _ = _made(tmp_path, run=run, session_id=None)

    _turns(found, adapter, [END], run)

    assert {where for _name, _phase, where in run.calls} == {("codex", "")}


def test_a_failing_checkpoint_does_not_break_the_turn(tmp_path):
    run = Taken(fails=True)
    found, adapter, _ = _made(tmp_path, run=run)

    _turns(found, adapter, [END, END], run)

    assert found.turn == 2


def test_the_start_waits_for_the_previous_end():
    order = []
    gate = asyncio.Event()

    async def run(fn, draft, phase, skill, where, turn):
        if phase == "end":
            await gate.wait()
        order.append(phase)

    async def body():
        turns = TurnCheckpoints(run)
        turns.end(DRAFT, "codex", "s1")
        starting = asyncio.create_task(turns.start(DRAFT, "codex", "s1"))
        await asyncio.sleep(0)
        gate.set()
        await starting
        await turns.settled()

    asyncio.run(body())
    assert order == ["end", "start"]


def test_a_second_prompt_or_a_rollback_is_refused_while_the_start_is_taken(tmp_path):
    gate = asyncio.Event()

    async def run(fn, *args):
        if fn is checkpoint and args[1] == "start":
            await gate.wait()

    found, adapter, _ = _made(tmp_path, run=run)

    async def body():
        await found.start()
        first = asyncio.create_task(found.prompt("go"))
        await asyncio.sleep(0)
        with pytest.raises(Busy):
            await found.prompt("again")
        with pytest.raises(Working):
            await found.rollback()
        gate.set()
        await first
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        await found.close()

    asyncio.run(body())
    assert found.turn == 1
