"""How a job's process group starts and stops on each platform (#1271,
plan E). Both classes are importable everywhere, so each is tested on
every leg with fakes; `platform_group` picks the one that runs."""

import contextlib
import os
import signal
import subprocess
import sys
from collections.abc import Callable
from typing import Any

# Named by value as well: the constants exist only on their own platform.
SIGKILL = getattr(signal, "SIGKILL", 9)
CTRL_BREAK_EVENT = getattr(signal, "CTRL_BREAK_EVENT", 1)
CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
TASKKILL_BOUND = 30.0


class PosixGroup:
    """The child leads its own group, so a terminal's Ctrl-C reaches only
    the server, and a signal to the group reaches every pool worker."""

    def __init__(self, killpg: Callable[[int, int], None] | None = None) -> None:
        self._killpg = killpg

    @staticmethod
    def spawn() -> dict[str, Any]:
        return {"start_new_session": True}

    def interrupt(self, pid: int) -> None:
        self._signal(pid, signal.SIGINT)

    def terminate(self, pid: int) -> None:
        self._signal(pid, signal.SIGTERM)

    def kill(self, pid: int) -> None:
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
    ) -> None:
        self._kill, self._run = kill, run

    @staticmethod
    def spawn() -> dict[str, Any]:
        return {"creationflags": CREATE_NEW_PROCESS_GROUP}

    def interrupt(self, pid: int) -> None:
        try:
            self._kill(pid, CTRL_BREAK_EVENT)
        except OSError:
            # No console to send it on: the job ends without its `interrupted` line.
            self.kill(pid)

    def terminate(self, pid: int) -> None:
        self.kill(pid)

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
