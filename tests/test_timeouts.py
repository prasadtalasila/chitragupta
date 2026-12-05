import threading
import time
from types import SimpleNamespace

import pytest

from tests import conftest, timeouts


def _item(nodeid="tests/x.py::test_y"):
    return SimpleNamespace(nodeid=nodeid, stash=pytest.Stash())


def _settings(timeout):
    return SimpleNamespace(timeout=timeout)


def test_off_windows_the_plugins_own_timer_is_used(monkeypatch):
    monkeypatch.setattr(timeouts, "ASYNC", False)
    item = _item()
    assert timeouts.set_timer(item, _settings(5)) is None
    assert timeouts.cancel_timer(item) is None


def test_a_loop_past_its_time_raises_in_its_thread_and_is_skipped_with_the_reason(monkeypatch):
    monkeypatch.setattr(timeouts, "ASYNC", True)
    item = _item()
    assert timeouts.set_timer(item, _settings(0.2)) is True
    with pytest.raises(timeouts.TestTimedOut):
        while True:
            time.sleep(0.01)
    assert timeouts.cancel_timer(item) is True
    assert timeouts.reason(item) == "timed out after 0.2 s on Windows: tests/x.py::test_y"


def test_a_test_done_in_time_is_never_interrupted(monkeypatch):
    monkeypatch.setattr(timeouts, "ASYNC", True)
    item = _item()
    timeouts.set_timer(item, _settings(30))
    assert timeouts.cancel_timer(item) is True
    assert not item.stash[timeouts.KEY].fired


def test_a_test_that_does_not_stop_falls_back_after_the_grace():
    raised, fell = [], threading.Event()
    timer = timeouts.Timer(
        _item(),
        _settings(0.05),
        1,
        grace=0.05,
        raise_in=lambda *args: raised.append(args),
        fallback=lambda item, settings: fell.set(),
    )
    timer.start()
    assert fell.wait(5)
    timer.cancel()
    assert raised == [(1,), (1, None)]


def test_a_test_that_stops_within_the_grace_does_not_fall_back():
    raised = []
    timer = timeouts.Timer(
        _item(),
        _settings(0.05),
        1,
        grace=5,
        raise_in=lambda *args: raised.append(args),
        fallback=lambda item, settings: pytest.fail("fell back"),
    )
    timer.start()
    while not raised:
        time.sleep(0.01)
    timer.cancel()
    assert raised == [(1,), (1, None)]


def test_only_a_timeout_becomes_a_skip():
    item = _item()
    item.stash[timeouts.KEY] = timeouts.Timer(item, _settings(60), 1)
    wrapper = conftest.pytest_runtest_call(item)
    next(wrapper)
    with pytest.raises(pytest.skip.Exception, match="timed out after 60 s on Windows: tests/x"):
        wrapper.throw(timeouts.TestTimedOut())
    other = conftest.pytest_runtest_call(item)
    next(other)
    with pytest.raises(ValueError):
        other.throw(ValueError("x"))
    passing = conftest.pytest_runtest_call(item)
    next(passing)
    with pytest.raises(StopIteration):
        passing.send(None)


def test_an_error_after_the_timer_fired_is_the_timeout_it_hid():
    item = _item()
    timer = timeouts.Timer(item, _settings(60), 1)
    timer.fired = True
    item.stash[timeouts.KEY] = timer
    wrapper = conftest.pytest_runtest_call(item)
    next(wrapper)
    with pytest.raises(pytest.skip.Exception, match="timed out after 60 s on Windows: tests/x"):
        wrapper.throw(RuntimeError("no compiled object yet"))


def test_an_error_with_no_timer_is_left_alone():
    wrapper = conftest.pytest_runtest_call(_item())
    next(wrapper)
    with pytest.raises(RuntimeError):
        wrapper.throw(RuntimeError("x"))
