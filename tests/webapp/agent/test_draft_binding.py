import asyncio

import pytest

from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.webapp.agent import draft_binding, scope_files
from chitragupta.webapp.agent.adapter import Withdrawn
from chitragupta.webapp.agent.draft_binding import Binder, DraftHeld, Locks
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent._session_kit import Busy, NoRequest
from chitragupta.webapp.agent.session import Session
from tests.webapp.agent.test_session import Scripted, _drained, _layout, _request

DRAFT = "content/drafts/a.md"
WRITE = WriteFile(DRAFT)


class Watch:
    def __init__(self, path, gate, report):
        self.path, self.gate, self.report = path, gate, report
        self.started, self.stopped = [], 0

    def start(self, trigger):
        self.started.append(trigger)

    def check(self, trigger, call=None):
        pass

    async def stop(self):
        self.stopped += 1


@pytest.fixture
def made(tmp_path):
    scopes = ScopeDirectory(tmp_path)
    layout = _layout(tmp_path, scopes)
    (layout.drafts).mkdir(parents=True)
    (layout.drafts / "a.md").write_text("# A\n", encoding="utf-8")
    return scopes, layout


def test_the_lock_keeps_a_draft_to_one_owner_until_released():
    locks, first, second = Locks(), object(), object()
    locks.take(DRAFT, first)
    locks.take(DRAFT, first)
    locks.take("content/drafts/b.md", first)
    with pytest.raises(DraftHeld):
        locks.take(DRAFT, second)
    locks.release(first, keep=DRAFT)
    locks.take("content/drafts/b.md", second)
    locks.release(first)
    locks.take(DRAFT, second)


class Snap:
    def __init__(self, root):
        self.label, self.path = "webapp-bind-x", root / "001-x"


def test_binding_a_draft_again_reuses_its_first_snapshot_and_inline_runs_in_place(
    made, monkeypatch
):
    scopes, layout = made
    taken = []

    def snapshot(path):
        taken.append(path)
        return Snap(layout.root)

    monkeypatch.setattr(draft_binding._rollback, "take_bind_snapshot", snapshot)

    async def body():
        binder = Binder(scopes.new_file(), layout, Locks(), watch=Watch)
        await binder.bind(DRAFT)
        await binder.bind(None)
        await binder.bind(DRAFT)
        return binder.state()

    state = asyncio.run(body())
    assert taken == [layout.root / DRAFT]
    assert state == {"draft": DRAFT, "new": False, "snapshot": "001-x", "gate": "unchecked"}


def test_a_gate_reported_after_the_draft_was_released_is_dropped(made):
    scopes, layout = made
    published = []

    async def body():
        binder = Binder(scopes.new_file(), layout, Locks(), watch=Watch)
        binder.publish = published.append
        binder._snapshots[DRAFT] = (None, None)
        await binder.bind(DRAFT)
        report = binder._watch.report
        await binder.release()
        report("poll", None, {"ok": True})

    asyncio.run(body())
    assert published == []


def test_choosing_a_draft_while_the_session_closes_is_refused(made):
    scopes, layout = made
    adapter = Scripted()

    async def body():
        found = Session(lambda _f: adapter, scopes.new_file(), layout)
        found._closing = True
        with pytest.raises(Busy):
            await found.choose(DRAFT)

    asyncio.run(body())


def test_a_card_withdrawn_while_its_draft_binds_is_not_answered_again(made):
    scopes, layout = made
    adapter = Scripted()
    request = _request("r1", WRITE, tool="Write")

    async def body():
        found = Session(lambda _f: adapter, scopes.new_file(), layout)
        await found.start()
        adapter.queue.put_nowait(request)
        await _drained(adapter)

        async def withdrawing(_fn, *_args):
            adapter.queue.put_nowait(Withdrawn("r1"))
            await _drained(adapter)
            return Snap(layout.root)

        found.binder._run = withdrawing
        found.binder._watch_of = Watch
        with pytest.raises(NoRequest):
            await found.answer("r1", "draft")
        await found.close()
        return found

    found = asyncio.run(body())
    assert found.pending == {}
    assert [answer for answer in adapter.answers if answer[0] == "r1"] == []


def test_a_for_this_draft_answer_binds_and_writes_no_one_shot_entry(made):
    scopes, layout = made
    adapter = Scripted()
    line = f"python -m chitragupta.draft dossier snapshot {DRAFT}"
    request = _request("r1", Command(line))

    async def body():
        found = Session(lambda _f: adapter, scopes.new_file(), layout)
        await found.start()
        found.binder._watch_of = Watch
        found.binder._snapshots[DRAFT] = (None, None)
        adapter.queue.put_nowait(request)
        await _drained(adapter)
        assert "draft" in found.pending["r1"].decision.answers
        assert await found.answer("r1", "draft") == "allow"
        text = found.scope_file.path.read_text(encoding="utf-8")
        await found.close()
        return found, text

    found, text = asyncio.run(body())
    assert text == f"draft:{DRAFT}\n"
    assert found._once == {}
    assert ("r1", True) in [answer[:2] for answer in adapter.answers]


def test_a_failed_rebind_of_the_bound_draft_keeps_its_lock(made, monkeypatch):
    scopes, layout = made
    locks = Locks()

    def refuse(_path, _text):
        raise PermissionError("no")

    async def body():
        binder = Binder(scopes.new_file(), layout, locks, watch=Watch)
        binder._snapshots[DRAFT] = (None, None)
        await binder.bind(DRAFT)
        monkeypatch.setattr(scope_files, "write_private", refuse)
        with pytest.raises(PermissionError):
            await binder.bind(DRAFT)
        return binder.state()

    state = asyncio.run(body())
    assert state["draft"] == DRAFT
    with pytest.raises(DraftHeld):
        locks.take(DRAFT, object())


def test_choosing_no_draft_waits_for_a_running_rollback_and_leaves_no_watch(made):
    scopes, layout = made
    locks = Locks()
    order = []

    async def body():
        gate = asyncio.Event()

        async def run(_fn, *_args):
            order.append("rolling")
            await gate.wait()
            order.append("rolled")
            return {"snapshot": "002-before", "restored": [], "left": []}

        binder = Binder(scopes.new_file(), layout, locks, run=run, watch=Watch)
        binder._snapshots[DRAFT] = ("webapp-bind-x", "001-x")
        await binder.bind(DRAFT)
        rolling = asyncio.create_task(binder.rollback())
        await asyncio.sleep(0)
        choosing = asyncio.create_task(binder.bind(None))
        await asyncio.sleep(0)
        order.append("chosen" if choosing.done() else "waiting")
        gate.set()
        await rolling
        await choosing
        return binder

    binder = asyncio.run(body())
    assert order == ["rolling", "waiting", "rolled"]
    assert binder.state() is None and binder._watch is None
    locks.take(DRAFT, object())
