import ctypes
import os
import signal
import subprocess
from ctypes import wintypes
from types import SimpleNamespace

import pytest

from chitragupta.webapp import _jobs_process, _jobs_winjob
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


class Api:
    def __init__(self, job=7, process=8, limited=1, assigned=1):
        self.job, self.process, self.limited, self.assigned = job, process, limited, assigned
        self.calls, self.closed, self.flags = [], [], []

    def CreateJobObjectW(self, attributes, name):
        self.calls.append(("create", attributes, name))
        return self.job

    def OpenProcess(self, access, inherit, pid):
        self.calls.append(("open", access, inherit, pid))
        return self.process

    def SetInformationJobObject(self, job, kind, info, size):
        self.calls.append(("limit", job, kind, size))
        self.flags.append(info._obj.BasicLimitInformation.LimitFlags)
        return self.limited

    def AssignProcessToJobObject(self, job, process):
        self.calls.append(("assign", job, process))
        return self.assigned

    def CloseHandle(self, handle):
        self.closed.append(handle)
        return 1


def _jobbed(api):
    made = []

    def bind():
        made.append(api)
        return api

    return WindowsGroup(lambda *_: None, lambda *_a, **_k: None, bind), made


def test_windows_puts_the_child_in_a_job_that_ends_every_member_when_reaped():
    api = Api()
    group, made = _jobbed(api)
    group.adopt(42)
    assert api.calls == [
        ("create", None, None),
        ("open", _jobs_winjob.SET_QUOTA_AND_TERMINATE, False, 42),
        ("limit", 7, _jobs_winjob.EXTENDED_LIMITS, ctypes.sizeof(_jobs_winjob.Extended)),
        ("assign", 7, 8),
    ]
    assert api.flags == [_jobs_winjob.KILL_ON_JOB_CLOSE]
    assert api.closed == [8]
    group.reap(42)
    group.reap(42)
    assert api.closed == [8, 7]
    group.adopt(43)
    assert made == [api]


@pytest.mark.parametrize(
    "api, closed",
    [
        (Api(job=None), []),
        (Api(process=None), [7]),
        (Api(limited=0), [8, 7]),
        (Api(assigned=0), [8, 7]),
    ],
)
def test_windows_a_job_windows_refuses_leaves_the_child_as_it_was(api, closed):
    group, _ = _jobbed(api)
    group.adopt(42)
    assert api.closed == closed
    group.reap(42)
    assert api.closed == closed


def test_windows_reaps_nothing_it_never_adopted():
    group, sent, ran = _windows()
    group.reap(42)
    assert sent == [] and ran == []


def test_posix_adopts_nothing():
    sent = []
    PosixGroup(lambda pid, sig: sent.append((pid, sig))).adopt(42)
    assert sent == []


def test_kernel32_is_bound_with_handle_sized_results(monkeypatch):
    loaded = []

    def load(name, use_last_error):
        loaded.append((name, use_last_error))
        return SimpleNamespace(**{name: SimpleNamespace() for name in _jobs_winjob.CALLS})

    monkeypatch.setattr(ctypes, "WinDLL", load, raising=False)
    found = _jobs_winjob.kernel32()
    assert loaded == [("kernel32", True)]
    assert found.CreateJobObjectW.restype is wintypes.HANDLE
    assert found.OpenProcess.restype is wintypes.HANDLE
    assert found.AssignProcessToJobObject.argtypes == (wintypes.HANDLE, wintypes.HANDLE)
    assert found.CloseHandle.argtypes == (wintypes.HANDLE,)
    assert all(hasattr(getattr(found, name), "argtypes") for name in _jobs_winjob.CALLS)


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
