"""How a job's process group starts and stops on each platform. Both classes must import everywhere,
so each is tested on every platform with fakes.
"""

import contextlib
import os
import signal
import subprocess
import sys
from collections.abc import Callable
from typing import Any

from chitragupta.webapp import _jobs_winjob

# Named by value: the constants exist only on their own platform.
SIGKILL = getattr(signal, "SIGKILL", 9)
CTRL_BREAK_EVENT = getattr(signal, "CTRL_BREAK_EVENT", 1)
CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
TASKKILL_BOUND = 30.0


def held(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class PosixGroup:
    """The child leads its own group, so a terminal's Ctrl-C reaches only
    the server, and a signal to the group reaches every pool worker."""

    def __init__(
        self,
        killpg: Callable[[int, int], None] | None = None,
        alive: Callable[[int], bool] = held,
    ) -> None:
        self._killpg, self._alive = killpg, alive

    # The steps that end the processes outright rather than ask the child to stop.
    KILLS = frozenset({"kill"})

    @staticmethod
    def spawn() -> dict[str, Any]:
        return {"start_new_session": True}

    def adopt(self, pid: int) -> None:
        pass

    def interrupt(self, pid: int) -> None:
        self._signal(pid, signal.SIGINT)

    def terminate(self, pid: int) -> None:
        self._signal(pid, signal.SIGTERM)

    def kill(self, pid: int) -> None:
        self._signal(pid, SIGKILL)

    # Once its leader is reaped, a group's id stays ours while any member lives: the kernel hands a
    # new process no pid still in use as a group id. So a live process holding the id is someone
    # else's, and that group is never signalled.
    def reap(self, pid: int) -> None:
        if not self._alive(pid):
            self._signal(pid, SIGKILL)

    def _signal(self, pid: int, sig: int) -> None:
        killpg = self._killpg or os.killpg  # pylint: disable=no-member
        with contextlib.suppress(ProcessLookupError, PermissionError):
            killpg(pid, sig)


class WindowsGroup:
    """Ctrl-Break reaches every process of the child's group on the server's
    console, and the CLI reads it as SIGINT; `taskkill /T` ends the tree."""

    def __init__(
        self,
        kill: Callable[[int, int], None] = os.kill,
        run: Callable[..., Any] = subprocess.run,
        bind: Callable[[], Any] = _jobs_winjob.kernel32,
    ) -> None:
        self._kill, self._run, self._bind = kill, run, bind
        self._api: Any = None
        self._jobs: dict[int, Any] = {}

    KILLS = frozenset({"terminate", "kill"})

    @staticmethod
    def spawn() -> dict[str, Any]:
        return {"creationflags": CREATE_NEW_PROCESS_GROUP}

    def adopt(self, pid: int) -> None:
        if self._api is None:
            self._api = self._bind()
        job = _jobs_winjob.kill_on_close(self._api, pid)
        if job is not None:
            self._jobs[pid] = job

    def interrupt(self, pid: int) -> None:
        try:
            self._kill(pid, CTRL_BREAK_EVENT)
        except OSError:
            # No console to send it on: the job ends without its `interrupted` line.
            self.kill(pid)

    def terminate(self, pid: int) -> None:
        self.kill(pid)

    # Never `taskkill /T` here: it finds a tree only through a living leader, and a dead leader's
    # pid may already name another process. Closing the job's last handle ends every member left.
    def reap(self, pid: int) -> None:
        job = self._jobs.pop(pid, None)
        if job is not None:
            self._api.CloseHandle(job)

    def kill(self, pid: int) -> None:
        argv = ["taskkill", "/PID", str(pid), "/T", "/F"]
        quiet = subprocess.DEVNULL
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            self._run(
                argv, stdin=quiet, stdout=quiet, stderr=quiet, check=False, timeout=TASKKILL_BOUND
            )


Group = PosixGroup | WindowsGroup


def platform_group(platform: str = sys.platform) -> Group:
    return WindowsGroup() if platform == "win32" else PosixGroup()
