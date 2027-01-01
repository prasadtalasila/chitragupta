import threading
from concurrent.futures import Future

import pytest

from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _spare
from chitragupta.webapp._queue import Asked, Cost
from tests.webapp import _spare_builders as builders

WAIT = 30
WARM = ("tests.webapp._spare_builders",)
SLOW = 2
WORKERS = 3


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
    assert (dropped.value.http_status, dropped.value.REASON) == (503, "busy")
    run.release.set()
    assert first.result(WAIT) == {"a": 1}
    assert spares.submit(("read", "k"), builders.where, {"a": 2}).result(WAIT) == {"a": 2}
    assert run.ran == [{"a": 1}, {"a": 2}]


def test_an_identical_call_still_queued_is_dropped_and_another_is_not(gated):
    spares, run = gated
    for slot in range(SLOW):
        spares.submit(("read", slot), builders.where, {"slot": slot})
    _running(run, SLOW)
    queued = spares.submit(("read", "q"), builders.where, {"q": 1})
    with pytest.raises(Conflict, match="dropped"):
        spares.submit(("read", "q"), builders.where, {"q": 1})
    other = spares.submit(("write", "q"), builders.where, {"q": 2})
    run.release.set()
    assert queued.result(WAIT) == {"q": 1} and other.result(WAIT) == {"q": 2}
    assert len(run.ran) == SLOW + 2


def test_a_call_past_the_bound_is_refused_saying_the_queue_is_full(gated, monkeypatch):
    spares, run = gated
    monkeypatch.setattr(_spare, "QUEUED", 0)
    taken = [spares.submit(key, builders.where, {}) for key in range(WORKERS)]
    with pytest.raises(_spare.Full, match="queue") as full:
        spares.submit("past", builders.where, {})
    assert str(full.value) == _spare.FULL.format(count=WORKERS)
    assert (full.value.http_status, full.value.REASON) == (409, "queue_full")
    run.release.set()
    assert [future.result(WAIT) for future in taken] == [{}] * WORKERS
    assert spares.submit("past", builders.where, {}).result(WAIT) == {}


def test_a_queued_call_cancelled_never_runs_and_frees_its_key(gated):
    spares, run = gated
    for slot in range(SLOW):
        spares.submit(slot, builders.where, {"slot": slot})
    _running(run, SLOW)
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


def test_a_quick_call_runs_beside_two_slow_ones(gated):
    spares, run = gated
    for slot in range(SLOW + 1):
        spares.submit(slot, builders.where, {"slot": slot})
    _running(run, SLOW)
    quick = spares.submit("quick", builders.where, {"q": 1}, cost=Cost.QUICK)
    _running(run, 1)
    assert run.ran == [{"slot": 0}, {"slot": 1}, {"q": 1}]
    run.release.set()
    assert quick.result(WAIT) == {"q": 1}


def test_automatic_calls_never_fill_the_room_a_person_needs(gated):
    spares, run = gated
    for slot in range(_spare.AUTOMATIC_QUEUED):
        spares.submit(slot, builders.where, {}, asked=Asked.AUTOMATIC)
    with pytest.raises(_spare.Full):
        spares.submit("past", builders.where, {}, asked=Asked.AUTOMATIC)
    person = spares.submit("person", builders.where, {"p": 1})
    run.release.set()
    assert person.result(WAIT) == {"p": 1}


def test_closing_cancels_the_waiting_calls(gated):
    spares, run = gated
    for slot in range(SLOW):
        spares.submit(slot, builders.where, {})
    _running(run, SLOW)
    waiting = spares.submit("w", builders.where, {})
    spares.close()
    assert waiting.cancelled()


def test_the_key_names_the_mode_the_builder_and_the_arguments():
    first = _spare.key("read", builders.where, {"draft": "a", "n": 1})
    assert first == _spare.key("read", builders.where, {"n": 1, "draft": "a"})
    assert first != _spare.key("write", builders.where, {"draft": "a", "n": 1})
    assert first != _spare.key("read", builders.missing, {"draft": "a", "n": 1})
    assert first != _spare.key("read", builders.where, {"draft": "b", "n": 1})


def test_a_shared_call_is_joined_while_it_runs_and_both_get_its_answer(gated):
    spares, run = gated
    first = spares.share("k", builders.where, {"a": 1})
    _running(run, 1)
    second = spares.share("k", builders.where, {"a": 1})
    run.release.set()
    assert first.result(WAIT) == second.result(WAIT) == {"a": 1}
    assert run.ran == [{"a": 1}]
    assert spares.share("k", builders.where, {"a": 2}).result(WAIT) == {"a": 2}


def test_a_started_shared_call_that_everyone_left_is_still_joined(gated):
    spares, run = gated
    first = spares.share("k", builders.where, {"a": 1})
    _running(run, 1)
    assert first.cancel()
    again = spares.share("k", builders.where, {"a": 1})
    run.release.set()
    assert again.result(WAIT) == {"a": 1}
    assert run.ran == [{"a": 1}]


def test_a_waiting_shared_call_is_dropped_only_when_everyone_has_left(gated):
    spares, run = gated
    busy = [spares.share(slot, builders.where, {"s": slot}) for slot in range(_spare.CONFIRMING)]
    _running(run, _spare.CONFIRMING)
    kept = [spares.share("kept", builders.where, {"k": 1}) for _ in range(2)]
    left = spares.share("left", builders.where, {"l": 1})
    assert kept[0].cancel() and left.cancel()
    assert set(spares._shared) == {*range(_spare.CONFIRMING), "kept"}
    run.release.set()
    assert kept[1].result(WAIT) == {"k": 1}
    assert [each.result(WAIT) for each in busy] == [{"s": 0}, {"s": 1}]
    assert {"l": 1} not in run.ran


def test_a_shared_call_that_fails_tells_everyone_who_asked():
    spares = _spare.Spares(WARM, spawn=lambda warm, env: pytest.fail("spawned"))
    started, release = threading.Event(), threading.Event()

    def refuse(_fn, _kwargs):
        started.set()
        assert release.wait(WAIT)
        raise Conflict("no")

    spares.run = refuse
    asked = [spares.share("k", builders.where, {}) for _ in range(2)]
    assert started.wait(WAIT)
    release.set()
    assert [str(each.exception(WAIT)) for each in asked] == ["no", "no"]
    spares.close()


def test_shared_calls_are_bounded_and_refused_once_closed(gated, monkeypatch):
    spares, run = gated
    monkeypatch.setattr(_spare, "QUEUED", 0)
    for slot in range(_spare.CONFIRMING):
        spares.share(slot, builders.where, {})
    with pytest.raises(_spare.Full) as full:
        spares.share("past", builders.where, {})
    assert str(full.value) == _spare.FULL.format(count=_spare.CONFIRMING)
    run.release.set()
    spares.close()
    with pytest.raises(Conflict, match="stopping"):
        spares.share("late", builders.where, {})


def test_closing_ends_what_a_waiting_shared_call_was_asked_for(gated):
    spares, run = gated
    for slot in range(_spare.CONFIRMING):
        spares.share(slot, builders.where, {})
    _running(run, _spare.CONFIRMING)
    waiting = spares.share("w", builders.where, {})
    spares.close()
    assert waiting.cancelled()


def test_an_answer_for_someone_who_left_is_dropped():
    mine, work = Future(), Future()
    work.set_result(1)
    assert mine.cancel()
    _spare._pass_on(mine, work)
    assert mine.cancelled()
