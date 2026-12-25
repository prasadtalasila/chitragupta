import os
import signal
import subprocess

import pytest

from chitragupta.webapp import _jobs_process
from chitragupta.webapp._jobs_process import PosixGroup, WindowsGroup, platform_group

TASKKILL = ["taskkill", "/PID", "42", "/T", "/F"]


def test_posix_signals_the_whole_group_and_starts_it_in_its_own_session():
    sent = []
    group = PosixGroup(lambda pid, sig: sent.append((pid, sig)))
    group.interrupt(42)
    group.terminate(42)
    group.kill(42)
    assert sent == [(42, signal.SIGINT), (42, signal.SIGTERM), (42, _jobs_process.SIGKILL)]
    assert group.spawn() == {"start_new_session": True}


@pytest.mark.parametrize("error", [ProcessLookupError, PermissionError])
def test_posix_a_group_already_gone_is_not_an_error(error):
    def gone(_pid, _sig):
        raise error

    PosixGroup(gone).kill(42)


def test_posix_reaps_the_group_of_a_leader_no_process_holds_the_id_of():
    sent = []
    group = PosixGroup(lambda pid, sig: sent.append((pid, sig)), alive=lambda _pid: False)
    group.reap(42)
    assert sent == [(42, _jobs_process.SIGKILL)]


def test_posix_never_reaps_a_group_whose_id_a_live_process_holds():
    sent = []
    group = PosixGroup(lambda pid, sig: sent.append((pid, sig)), alive=lambda _pid: True)
    group.reap(42)
    assert sent == []


def test_posix_reaping_an_empty_group_is_not_an_error():
    def gone(_pid, _sig):
        raise ProcessLookupError

    PosixGroup(gone, alive=lambda _pid: False).reap(42)


@pytest.mark.parametrize(
    ("error", "held"), [(None, True), (PermissionError, True), (ProcessLookupError, False)]
)
def test_posix_asks_the_kernel_whether_a_process_holds_the_id(monkeypatch, error, held):
    asked = []

    def probe(pid, sig):
        asked.append((pid, sig))
        if error is not None:
            raise error

    monkeypatch.setattr(os, "kill", probe)
    assert _jobs_process.held(42) is held
    assert asked == [(42, 0)]


def test_windows_reaps_nothing():
    group, sent, ran = _windows()
    group.reap(42)
    assert sent == [] and ran == []


def test_posix_reaches_the_real_killpg_by_default(monkeypatch):
    sent = []
    monkeypatch.setattr(os, "killpg", lambda pid, sig: sent.append((pid, sig)), raising=False)
    PosixGroup().terminate(42)
    assert sent == [(42, signal.SIGTERM)]


def _windows():
    sent, ran = [], []

    def run(argv, **kwargs):
        ran.append((argv, kwargs))

    return WindowsGroup(lambda pid, sig: sent.append((pid, sig)), run), sent, ran


def test_windows_interrupts_with_a_console_break_to_the_group():
    group, sent, ran = _windows()
    group.interrupt(42)
    assert sent == [(42, _jobs_process.CTRL_BREAK_EVENT)]
    assert ran == []
    assert group.spawn() == {"creationflags": _jobs_process.CREATE_NEW_PROCESS_GROUP}


def test_windows_terminates_and_kills_the_tree_with_taskkill():
    group, sent, ran = _windows()
    group.terminate(42)
    group.kill(42)
    assert sent == []
    assert [argv for argv, _ in ran] == [TASKKILL, TASKKILL]
    _, options = ran[0]
    assert options["check"] is False and options["timeout"] == _jobs_process.TASKKILL_BOUND
    assert options["stdout"] == subprocess.DEVNULL


def test_windows_with_no_console_goes_straight_to_taskkill():
    ran = []

    def no_console(_pid, _sig):
        raise OSError("no console")

    WindowsGroup(no_console, lambda argv, **_: ran.append(argv)).interrupt(42)
    assert ran == [TASKKILL]


@pytest.mark.parametrize("error", [OSError("gone"), subprocess.TimeoutExpired("taskkill", 1)])
def test_windows_a_taskkill_that_fails_is_not_an_error(error):
    def fails(_argv, **_):
        raise error

    WindowsGroup(lambda *_: None, fails).kill(42)


def test_each_platform_gets_its_own_group():
    assert type(platform_group("win32")) is WindowsGroup
    assert type(platform_group("linux")) is PosixGroup
    assert type(platform_group("darwin")) is PosixGroup
