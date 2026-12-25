"""A Windows job object that ends every process in it when its last handle closes. It imports on every
platform and binds kernel32 only when first used, so it is tested everywhere with a fake.
"""

import ctypes
from ctypes import wintypes
from typing import Any

KILL_ON_JOB_CLOSE = 0x2000
EXTENDED_LIMITS = 9
SET_QUOTA_AND_TERMINATE = 0x0100 | 0x0001
CALLS = (
    "CreateJobObjectW",
    "OpenProcess",
    "SetInformationJobObject",
    "AssignProcessToJobObject",
    "CloseHandle",
)


class _Basic(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _Io(ctypes.Structure):
    _fields_ = [
        (name, ctypes.c_uint64)
        for name in ("Reads", "Writes", "Others", "ReadBytes", "WriteBytes", "OtherBytes")
    ]


class Extended(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _Basic),
        ("IoInfo", _Io),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def kernel32() -> Any:
    # A handle is pointer-sized: ctypes' default int result would cut it on 64-bit Windows.
    found = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    handle = wintypes.HANDLE
    found.CreateJobObjectW.restype = handle
    found.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    found.OpenProcess.restype = handle
    found.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    found.SetInformationJobObject.argtypes = (handle, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    found.AssignProcessToJobObject.argtypes = (handle, handle)
    found.CloseHandle.argtypes = (handle,)
    return found


def kill_on_close(api: Any, pid: int) -> Any:
    """The job's handle, or None when Windows refuses one: the child then runs as it would without."""
    job = api.CreateJobObjectW(None, None)
    if not job:
        return None
    process = api.OpenProcess(SET_QUOTA_AND_TERMINATE, False, pid)
    limits = Extended()
    limits.BasicLimitInformation.LimitFlags = KILL_ON_JOB_CLOSE
    joined = bool(process)
    if joined:
        size = ctypes.sizeof(limits)
        joined = bool(api.SetInformationJobObject(job, EXTENDED_LIMITS, ctypes.byref(limits), size))
        joined = joined and bool(api.AssignProcessToJobObject(job, process))
        api.CloseHandle(process)
    if not joined:
        api.CloseHandle(job)
        return None
    return job
