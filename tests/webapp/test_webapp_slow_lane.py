import threading

import pytest

from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _spare
from tests.webapp import _spare_builders as builders

WAIT = 30
WARM = ("tests.webapp._spare_builders",)


class Gated:
    def __init__(self):
        self.ran = []
        self.started = threading.Semaphore(0)
        self.release = threading.Event()

    def __call__(self, fn, kwargs):
        self.ran.append(kwargs)
        self.started.release()
        assert self.release.wait(WAIT)
        return kwargs


@pytest.fixture
def gated():
    spares = _spare.Spares(WARM, spawn=lambda warm, env: pytest.fail("spawned"))
    run = Gated()
    spares.run = run
    yield spares, run
    run.release.set()
    spares.close()


def _running(run, count):
    for _ in range(count):
        assert run.started.acquire(timeout=WAIT)


def test_an_identical_call_running_is_dropped_and_never_runs(gated):
    spares, run = gated
    first = spares.submit(("read", "k"), builders.where, {"a": 1})
    _running(run, 1)
    with pytest.raises(_spare.Dropped, match="dropped") as dropped:
        spares.submit(("read", "k"), builders.where, {"a": 1})
    assert str(dropped.value) == _spare.DROPPED
    assert (dropped.value.http_status, dropped.value.REASON) == (503, "conflict")
    run.release.set()
    assert first.result(WAIT) == {"a": 1}
    assert spares.submit(("read", "k"), builders.where, {"a": 2}).result(WAIT) == {"a": 2}
    assert run.ran == [{"a": 1}, {"a": 2}]


def test_an_identical_call_still_queued_is_dropped_and_another_is_not(gated):
    spares, run = gated
    for slot in range(_spare.SLOTS):
        spares.submit(("read", slot), builders.where, {"slot": slot})
    _running(run, _spare.SLOTS)
    queued = spares.submit(("read", "q"), builders.where, {"q": 1})
    with pytest.raises(Conflict, match="dropped"):
        spares.submit(("read", "q"), builders.where, {"q": 1})
    other = spares.submit(("write", "q"), builders.where, {"q": 2})
    run.release.set()
    assert queued.result(WAIT) == {"q": 1} and other.result(WAIT) == {"q": 2}
    assert len(run.ran) == _spare.SLOTS + 2


def test_a_call_past_the_bound_is_refused_saying_the_queue_is_full(gated, monkeypatch):
    spares, run = gated
    monkeypatch.setattr(_spare, "QUEUED", 1)
    taken = [spares.submit(key, builders.where, {}) for key in range(_spare.SLOTS + 1)]
    with pytest.raises(Conflict, match="queue") as full:
        spares.submit("past", builders.where, {})
    assert str(full.value) == _spare.FULL.format(count=_spare.SLOTS + 1)
    run.release.set()
    assert [future.result(WAIT) for future in taken] == [{}] * (_spare.SLOTS + 1)
    assert spares.submit("past", builders.where, {}).result(WAIT) == {}


def test_a_queued_call_cancelled_never_runs_and_frees_its_key(gated):
    spares, run = gated
    for slot in range(_spare.SLOTS):
        spares.submit(slot, builders.where, {"slot": slot})
    _running(run, _spare.SLOTS)
    queued = spares.submit("q", builders.where, {"q": 1})
    assert queued.cancel()
    again = spares.submit("q", builders.where, {"q": 2})
    run.release.set()
    assert again.result(WAIT) == {"q": 2}
    assert {"q": 1} not in run.ran


def test_a_closed_lane_refuses_a_submitted_call(gated):
    spares, _ = gated
    spares.close()
    with pytest.raises(Conflict, match="stopping"):
        spares.submit("k", builders.where, {})


def test_the_key_names_the_mode_the_builder_and_the_arguments():
    first = _spare.key("read", builders.where, {"draft": "a", "n": 1})
    assert first == _spare.key("read", builders.where, {"n": 1, "draft": "a"})
    assert first != _spare.key("write", builders.where, {"draft": "a", "n": 1})
    assert first != _spare.key("read", builders.missing, {"draft": "a", "n": 1})
    assert first != _spare.key("read", builders.where, {"draft": "b", "n": 1})
