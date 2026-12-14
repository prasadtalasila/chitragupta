import asyncio

from chitragupta.core.draft.dossier._checkpoints import checkpoint
from chitragupta.webapp.agent._turn_checkpoints import TurnCheckpoints
from tests.webapp.agent.test_session import _drained
from tests.webapp.agent.test_session_tokens import DRAFT, END, FATAL, _made


class Taken:
    def __init__(self, fails=False):
        self.calls = []
        self.fails = fails

    async def __call__(self, fn, *args):
        if fn is not checkpoint:
            return None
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

    async def run(fn, draft, phase, skill, where):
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
