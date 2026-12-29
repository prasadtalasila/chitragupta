import asyncio
import logging

import pytest

from chitragupta.core import config, tokens
from chitragupta.webapp.agent import session as session_module
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.session import Session
from tests.webapp.agent.test_session import Scripted, _drained, _layout
from tests.webapp.agent.agent_app import loop_idle

DRAFT = "content/drafts/a.md"
ENVIRON = {"CODEX_HOME": "/webapp/codex"}


class Bound:
    def __init__(self, draft):
        self.draft = draft
        self.publish = None

    def state(self):
        if self.draft is None:
            return None
        return {"draft": self.draft, "new": False, "snapshot": None, "gate": None}

    def boundary(self, *_args):
        pass

    async def release(self):
        pass

    def forget(self):
        pass


class Recorder:
    def __init__(self, fails=None, ends=(), waits=tokens.mark_run):
        self.calls = []
        self.fails = fails
        self.waits = waits
        self.gate = None
        self.ends = list(ends)

    async def __call__(self, fn, *args):
        if fn not in (tokens.mark_run, tokens.start_run):
            return None
        self.calls.append((fn, args))
        if fn is self.waits and self.gate is not None:
            await self.gate.wait()
        if fn is self.fails:
            raise OSError("disk full")
        return self.ends.pop(0) if self.ends and fn is tokens.mark_run else None

    def of(self, wanted):
        return [args for fn, args in self.calls if fn is wanted]

    @property
    def marks(self):
        return self.of(tokens.mark_run)

    @property
    def starts(self):
        return self.of(tokens.start_run)


class Codex(Scripted):
    harness = "codex"
    environment = ENVIRON

    async def start(self, resume=None):
        pass


def _made(tmp_path, draft=DRAFT, run=None, session_id="s1"):
    scopes = ScopeDirectory(tmp_path)
    adapter = Codex()
    run = run or Recorder()
    found = Session(
        lambda _file: adapter, scopes.new_file(), _layout(tmp_path, scopes), Bound(draft), run
    )
    adapter.session_id = session_id
    return found, adapter, run


END = {"kind": "turn_end", "seq": 0, "agent": None, "stop": "done", "session_id": "s1"}
FATAL = {"kind": "error", "seq": 0, "agent": None, "message": "gone", "fatal": True}


@pytest.fixture(autouse=True)
def log_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONTENT_DIR", tmp_path / "content")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    return tmp_path / "content" / "tokens.jsonl"


def _turn(found, adapter, item=END):
    async def body():
        await found.start()
        await found.prompt("go")
        adapter.queue.put_nowait(item)
        if isinstance(item, Exception):
            await found._reading
        else:
            await _drained(adapter)
        await found.close()

    asyncio.run(body())


def test_a_turn_end_with_a_draft_bound_marks_it(tmp_path):
    found, adapter, run = _made(tmp_path)
    _turn(found, adapter)
    assert run.marks == [("codex", "s1", DRAFT, ENVIRON, tmp_path, 0)]


def test_a_turn_end_with_no_draft_bound_marks_nothing(tmp_path):
    found, adapter, run = _made(tmp_path, draft=None)
    _turn(found, adapter)
    assert run.marks == []


def test_a_turn_end_before_the_session_id_is_known_marks_nothing(tmp_path):
    found, adapter, run = _made(tmp_path, session_id=None)
    _turn(found, adapter)
    assert run.marks == []


def test_a_fatal_error_marks_the_bound_draft(tmp_path):
    found, adapter, run = _made(tmp_path)
    _turn(found, adapter, FATAL)
    assert [args[2] for args in run.marks] == [DRAFT]


def test_a_reader_that_fails_marks_the_bound_draft(tmp_path):
    found, adapter, run = _made(tmp_path)
    _turn(found, adapter, RuntimeError("protocol"))
    assert [args[2] for args in run.marks] == [DRAFT]


def test_the_offset_is_the_log_size_when_the_turn_started(tmp_path, log_dir):
    found, adapter, run = _made(tmp_path)

    async def body():
        await found.start()
        await found.prompt("one")
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        log_dir.parent.mkdir(parents=True)
        log_dir.write_bytes(b"x" * 120)
        await found.prompt("two")
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        await found.close()

    asyncio.run(body())
    assert [args[5] for args in run.marks] == [0, 120]


def test_a_failing_mark_is_logged_and_the_turn_still_ends(tmp_path, caplog):
    found, adapter, _run = _made(tmp_path, run=Recorder(fails=tokens.mark_run))
    with caplog.at_level(logging.WARNING, logger=session_module.__name__):
        _turn(found, adapter)
    assert found.running is False
    assert any(event["kind"] == "turn_end" for event in found.buffer.after(0))
    assert "marking the token log failed (OSError)" in caplog.text


def test_close_waits_for_a_mark_in_flight(tmp_path):
    run = Recorder()
    found, adapter, _run = _made(tmp_path, run=run)

    async def body():
        run.gate = asyncio.Event()
        await found.start()
        await found.prompt("go")
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        closing = asyncio.create_task(found.close())
        await loop_idle()
        waited = not closing.done()
        run.gate.set()
        await closing
        return waited

    assert asyncio.run(body()) is True


def test_a_turn_started_before_the_last_mark_landed_looks_past_that_mark(tmp_path):
    run = Recorder(ends=[500, 900])
    found, adapter, _run = _made(tmp_path, run=run)

    async def body():
        run.gate = asyncio.Event()
        await found.start()
        await found.prompt("one")
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        await found.prompt("two")
        adapter.queue.put_nowait(END)
        await _drained(adapter)
        run.gate.set()
        await found.close()

    asyncio.run(body())
    assert [args[5] for args in run.marks] == [0, 500]
