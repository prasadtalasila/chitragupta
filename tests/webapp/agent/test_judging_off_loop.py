import asyncio
import threading

from chitragupta.core.policy import cards
from chitragupta.core.policy.scope import Scope
from chitragupta.webapp.agent import _approvals as approvals_module
from tests.webapp.agent.agent_app import eventually, loop_idle
from tests.webapp.agent.rewrite_kit import new
from tests.webapp.agent.test_session import _patch, _request, made  # noqa: F401
from tests.webapp.conftest import project  # noqa: F401

DRAFT = "content/drafts/a.md"


class _Held:
    def __init__(self, monkeypatch):
        self.entered, self.release = threading.Event(), threading.Event()
        self.scopes, self.threads = [], []
        real = approvals_module.decide_all

        def judged(actions, scope, layout):
            self.scopes.append(scope)
            self.threads.append(threading.current_thread())
            self.entered.set()
            assert self.release.wait(10)
            return real(actions, scope, layout)

        monkeypatch.setattr(approvals_module, "decide_all", judged)

    async def waiting(self):
        await eventually(self.entered.is_set)


def test_the_event_loop_keeps_running_while_a_call_is_judged(made, monkeypatch):  # noqa: F811
    found, adapter = made
    held = _Held(monkeypatch)

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1"))
        await held.waiting()
        ticks = 0
        for _ in range(5):
            await asyncio.sleep(0.01)
            ticks += 1
        assert adapter.answers == [] and not found.pending
        held.release.set()
        await eventually(lambda: found.pending)
        return ticks

    assert asyncio.run(body()) == 5
    assert held.threads[0] is not threading.main_thread()
    assert list(found.pending) == ["r1"]


def test_a_conversation_closed_during_judging_refuses_the_call(made, monkeypatch):  # noqa: F811
    found, adapter = made
    held = _Held(monkeypatch)

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", DRAFT))
        await held.waiting()
        closing = asyncio.create_task(found.close())
        await loop_idle()
        held.release.set()
        await closing

    asyncio.run(body())
    assert adapter.answers == [("r1", False, approvals_module.BY_CLOSED)]
    assert not found.pending


def test_a_scope_changed_during_judging_is_judged_again_under_the_new_one(
    made,  # noqa: F811
    monkeypatch,
):
    found, adapter = made
    held = _Held(monkeypatch)

    async def body():
        await found.start()
        found.scope_file.bind(DRAFT)
        adapter.queue.put_nowait(_patch("r1", DRAFT))
        await held.waiting()
        found.scope_file.bind(None)
        held.entered.clear()
        held.release.set()
        await eventually(lambda: found.pending)

    asyncio.run(body())
    assert held.scopes == [Scope(DRAFT), Scope()]
    assert adapter.answers == [] and list(found.pending) == ["r1"]


def test_a_scope_that_keeps_changing_is_refused_after_a_bounded_number_of_tries(
    made,  # noqa: F811
    monkeypatch,
):
    found, adapter = made
    calls = []

    def judged(actions, scope, layout):
        calls.append(scope)
        found.scope_file.bind(None if scope.draft else DRAFT)
        return real(actions, scope, layout)

    real = approvals_module.decide_all
    monkeypatch.setattr(approvals_module, "decide_all", judged)

    async def body():
        await found.start()
        adapter.queue.put_nowait(_patch("r1", DRAFT))
        await eventually(lambda: adapter.answers)

    asyncio.run(body())
    assert len(calls) == approvals_module.JUDGE_TRIES
    assert adapter.answers == [("r1", False, approvals_module.UNJUDGED)]
    assert not found.pending


def test_a_rewrite_begun_during_judging_still_refuses_the_call(
    made,  # noqa: F811
    project,  # noqa: F811
    monkeypatch,
):
    found, adapter = made
    held = _Held(monkeypatch)
    monkeypatch.setitem(cards.MESSAGES, "rewriting", "no tools")

    async def body():
        await found.start()
        adapter.queue.put_nowait(_request("r1"))
        await held.waiting()
        await found.rewrite(new(), None)
        held.release.set()
        await eventually(lambda: adapter.answers)

    asyncio.run(body())
    assert adapter.answers == [("r1", False, "no tools")]
