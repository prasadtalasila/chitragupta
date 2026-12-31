import asyncio
import logging

import pytest

from chitragupta.core import config, tokens
from chitragupta.core.draft.dossier import _runs
from chitragupta.webapp.agent._session_kit import Busy, Working
from tests.webapp.agent.agent_app import loop_idle
from tests.webapp.agent.test_session import _drained
from tests.webapp.agent.test_session_tokens import (
    DRAFT,
    END,
    ENVIRON,
    Codex,
    Recorder,
    _made,
    _turn,
)

OTHER = "content/drafts/b.md"


@pytest.fixture(autouse=True)
def log_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)


def _turns(found, adapter, drafts):
    async def body():
        await found.start()
        for draft in drafts:
            found.binder.draft = draft
            await found.prompt("go")
            adapter.queue.put_nowait(END)
            await _drained(adapter)
        await found.close()

    asyncio.run(body())


def _sends(adapter):
    sent = []

    async def send(text):
        sent.append(text)

    adapter.send = send
    return sent


def test_a_turn_on_a_bound_draft_starts_before_the_prompt_is_sent(tmp_path):
    found, adapter, run = _made(tmp_path)

    async def send(text):
        run.calls.append(("send", text))

    adapter.send = send
    _turn(found, adapter)
    assert run.calls[:2] == [
        (tokens.start_run, ("codex", "s1", DRAFT, ENVIRON, tmp_path)),
        ("send", "go"),
    ]


def _named_calls(gate=None):
    seen = []

    async def run(fn, *_args):
        seen.append(fn)
        if fn is tokens.start_run and gate is not None:
            await gate.wait()

    return seen, run


def test_the_authorship_run_opens_after_the_token_start(tmp_path):
    seen, run = _named_calls()
    found, adapter, _run = _made(tmp_path, run=run)
    _turn(found, adapter)
    assert seen[:2] == [tokens.start_run, _runs.mark_run]


def test_a_conversation_closed_during_the_token_start_opens_no_authorship_run(tmp_path):
    async def body():
        gate = asyncio.Event()
        seen, run = _named_calls(gate)
        found, _adapter, _run = _made(tmp_path, run=run)
        await found.start()
        prompting = asyncio.create_task(found.prompt("go"))
        await loop_idle()
        await found.close()
        gate.set()
        with pytest.raises(Busy):
            await prompting
        return seen

    assert asyncio.run(body()) == [tokens.start_run]


def test_a_turn_with_no_draft_starts_with_none(tmp_path):
    found, adapter, run = _made(tmp_path, draft=None)
    _turn(found, adapter)
    assert run.starts == [("codex", "s1", None, ENVIRON, tmp_path)]


@pytest.mark.parametrize(
    "drafts, started",
    [
        pytest.param([DRAFT, DRAFT], [DRAFT], id="the same draft"),
        pytest.param([DRAFT, OTHER], [DRAFT, OTHER], id="another draft"),
        pytest.param([DRAFT, None, DRAFT], [DRAFT, None, DRAFT], id="after no draft"),
        pytest.param([None, None], [None, None], id="no draft twice"),
    ],
)
def test_a_turn_starts_unless_the_last_one_marked_its_draft(tmp_path, drafts, started):
    found, adapter, run = _made(tmp_path)
    _turns(found, adapter, drafts)
    assert [args[2] for args in run.starts] == started


def test_a_turn_with_no_session_id_writes_no_start(tmp_path):
    found, adapter, run = _made(tmp_path, session_id=None)
    _turn(found, adapter)
    assert run.starts == []


def test_a_turn_after_one_that_ended_unnamed_starts(tmp_path):
    found, adapter, run = _made(tmp_path, session_id=None)

    async def body():
        await found.start()
        for session_id in (None, "s1"):
            adapter.session_id = session_id
            await found.prompt("go")
            adapter.queue.put_nowait(END)
            await _drained(adapter)
        await found.close()

    asyncio.run(body())
    assert [args[1:3] for args in run.starts] == [("s1", DRAFT)]


def _with_a_mark_in_flight(tmp_path, then):
    found, adapter, run = _made(tmp_path)
    sent = _sends(adapter)

    async def body():
        run.gate = asyncio.Event()
        await found.start()
        await found.prompt("one")
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        found.binder.draft = OTHER
        second = asyncio.create_task(found.prompt("two"))
        await loop_idle()
        assert [args[2] for args in run.starts] == [DRAFT]
        assert sent == ["one"]
        await then(found, run, second)
        await found.close()

    asyncio.run(body())
    return run, sent


def test_a_start_waits_for_the_previous_turns_mark(tmp_path):
    async def released(_found, run, second):
        run.gate.set()
        await second

    run, sent = _with_a_mark_in_flight(tmp_path, released)
    assert [args[2] for args in run.starts] == [DRAFT, OTHER]
    assert sent == ["one", "two"]


def test_a_prompt_abandoned_while_it_waits_keeps_the_previous_mark(tmp_path):
    async def abandoned(found, run, second):
        second.cancel()
        with pytest.raises(asyncio.CancelledError):
            await second
        assert found.running is False
        (mark,) = found._marks
        assert not mark.done()
        run.gate.set()
        await mark

    _with_a_mark_in_flight(tmp_path, abandoned)


def test_a_failing_start_is_logged_and_the_prompt_is_sent(tmp_path, caplog):
    found, adapter, run = _made(tmp_path, run=Recorder(fails=tokens.start_run))
    sent = _sends(adapter)
    with caplog.at_level(logging.WARNING):
        _turn(found, adapter)
    assert sent == ["go"]
    assert found.running is False
    assert len(run.marks) == 1
    assert "starting the token log failed (OSError)" in caplog.text


@pytest.mark.parametrize("leave", ["close", "renew"])
def test_a_prompt_whose_conversation_ended_during_the_start_is_refused(tmp_path, leave):
    run = Recorder(waits=tokens.start_run)
    found, adapter, _run = _made(tmp_path, run=run)
    sent = _sends(adapter)

    async def body():
        run.gate = asyncio.Event()
        await found.start()
        prompting = asyncio.create_task(found.prompt("go"))
        await loop_idle()
        assert run.starts and not prompting.done()
        with pytest.raises(Busy):
            await found.prompt("again")
        found._spawn = lambda _file: Codex()
        await getattr(found, leave)()
        run.gate.set()
        with pytest.raises(Busy):
            await prompting
        await found.close()

    asyncio.run(body())
    assert sent == []
    assert found.running is False


def test_a_renewed_conversation_forgets_the_last_marked_draft(tmp_path):
    found, adapter, run = _made(tmp_path)

    async def body():
        await found.start()
        for _ in range(2):
            await found.prompt("go")
            adapter.queue.put_nowait(END)
            await _drained(adapter)
            await found.renew()
        await found.close()

    asyncio.run(body())
    assert [args[2] for args in run.starts] == [DRAFT, DRAFT]


def _held_at_the_start(tmp_path, item, then):
    run = Recorder(waits=tokens.start_run)
    found, adapter, _run = _made(tmp_path, draft=None, run=run)
    sent = _sends(adapter)

    async def body():
        run.gate = asyncio.Event()
        await found.start()
        prompting = asyncio.create_task(found.prompt("go"))
        await loop_idle()
        assert run.starts and not prompting.done()
        adapter.queue.put_nowait(item)
        await loop_idle()
        await then(found, adapter, run, prompting)
        await found.close()

    asyncio.run(body())
    return sent


def test_a_prompt_is_refused_when_the_reader_fails_during_the_start(tmp_path):
    async def refused(found, _adapter, run, prompting):
        run.gate.set()
        with pytest.raises(Busy):
            await prompting
        assert found.running is False

    assert _held_at_the_start(tmp_path, RuntimeError("protocol"), refused) == []


async def _refuses_another(found):
    assert found.running is True
    with pytest.raises(Busy):
        await found.prompt("again")
    with pytest.raises(Working):
        await found.rollback()


def test_an_unprompted_turn_ending_during_the_start_leaves_the_session_running(tmp_path):
    async def still_running(found, adapter, run, prompting):
        await _refuses_another(found)
        run.gate.set()
        await prompting
        await _refuses_another(found)
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        assert found.running is False

    assert _held_at_the_start(tmp_path, END, still_running) == ["go"]
