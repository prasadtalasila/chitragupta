import pytest

from chitragupta.webapp._queue import Asked, Cost, RunQueue
from tests.webapp.test_webapp_slow_lane import Gated

WAIT = 30


class Calls(Gated):
    def held(self, name):
        self.ran.append(name)
        self.started.release()
        assert self.release.wait(WAIT)
        return name

    def running(self, count):
        for _ in range(count):
            assert self.started.acquire(timeout=WAIT)


@pytest.fixture
def calls():
    made = Calls()
    yield made
    made.release.set()


@pytest.fixture
def queue_of():
    made = []

    def make(workers, slow_workers):
        queue = RunQueue(workers, slow_workers, "test-queue")
        made.append(queue)
        return queue

    yield make
    for queue in made:
        queue.shutdown()


def test_a_quick_call_starts_while_slow_calls_hold_their_cap(calls, queue_of):
    queue = queue_of(3, 2)
    slow = [queue.submit(calls.held, f"slow{n}") for n in range(3)]
    calls.running(2)
    quick = queue.submit(calls.held, "quick", cost=Cost.QUICK)
    calls.running(1)
    assert sorted(calls.ran) == ["quick", "slow0", "slow1"]
    assert not slow[2].running()
    calls.release.set()
    assert [future.result(WAIT) for future in [*slow, quick]] == [
        "slow0",
        "slow1",
        "slow2",
        "quick",
    ]


def test_a_person_is_served_before_an_earlier_automatic_call(calls, queue_of):
    queue = queue_of(1, 1)
    queue.submit(calls.held, "busy")
    calls.running(1)
    automatic = queue.submit(calls.held, "automatic", asked=Asked.AUTOMATIC)
    person = queue.submit(calls.held, "person", asked=Asked.PERSON)
    calls.release.set()
    automatic.result(WAIT)
    person.result(WAIT)
    assert calls.ran == ["busy", "person", "automatic"]


def test_calls_asked_alike_run_in_arrival_order(calls, queue_of):
    queue = queue_of(1, 1)
    waiting = [queue.submit(calls.held, name, cost=Cost.QUICK) for name in "abcd"]
    calls.release.set()
    for future in waiting:
        future.result(WAIT)
    assert calls.ran == list("abcd")


def test_a_cancelled_waiting_call_never_runs_and_frees_its_slow_place(calls, queue_of):
    queue = queue_of(2, 1)
    queue.submit(calls.held, "first")
    calls.running(1)
    dropped = queue.submit(calls.held, "dropped")
    after = queue.submit(calls.held, "after")
    assert dropped.cancel()
    calls.release.set()
    assert after.result(WAIT) == "after"
    assert calls.ran == ["first", "after"]


def test_a_call_that_raises_sets_the_error_and_the_worker_goes_on(queue_of):
    queue = queue_of(1, 1)
    failed = queue.submit(int, "not a number")
    with pytest.raises(ValueError, match="not a number"):
        failed.result(WAIT)
    assert queue.submit(int, "7").result(WAIT) == 7


def test_shutdown_cancels_the_waiting_calls_and_refuses_more(calls, queue_of):
    queue = queue_of(1, 1)
    running = queue.submit(calls.held, "running")
    calls.running(1)
    waiting = queue.submit(calls.held, "waiting")
    queue.shutdown()
    assert waiting.cancelled()
    with pytest.raises(RuntimeError, match="shutdown"):
        queue.submit(calls.held, "late")
    calls.release.set()
    assert running.result(WAIT) == "running"
    assert calls.ran == ["running"]


def test_a_withdrawn_waiting_call_fails_with_the_error_given_and_never_runs(calls, queue_of):
    queue = queue_of(1, 1)
    queue.submit(calls.held, "a")
    calls.running(1)
    waiting = queue.submit(calls.held, "b")
    assert queue.withdraw(waiting, KeyError("stopped")) is True
    with pytest.raises(KeyError):
        waiting.result(timeout=5)
    assert queue.withdraw(waiting, KeyError("stopped")) is False


def test_a_withdrawn_call_already_cancelled_is_left_cancelled(calls, queue_of):
    queue = queue_of(1, 1)
    queue.submit(calls.held, "a")
    calls.running(1)
    waiting = queue.submit(calls.held, "b")
    waiting.cancel()
    assert queue.withdraw(waiting, KeyError("stopped")) is True
    assert waiting.cancelled()
