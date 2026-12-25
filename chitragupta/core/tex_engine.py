"""How this codebase starts a TeX engine on draft text: the draft may not make TeX read a file
outside it.

kpathsea's `openin_any=p` alone does not work (it refuses luaotfload's own absolute reads), so the
fence is the LuaTeX callback `assets/latex/chitragupta-read-fence.lua`, with `openin_any=r`
underneath it.
"""

import contextlib
import os
import signal
import subprocess
import sys
import threading
from collections.abc import Iterator

from chitragupta.core import config, programs

READ_FENCE = config.shipped("assets", "latex", "chitragupta-read-fence.lua")

# TeX wraps its log at `max_print_line`, breaking a one-line `\typeout` parse.
_MAX_PRINT_LINE = "1000"

# Seconds. A draft's TeX can loop for ever; `draft book assemble` gives a whole book the first.
TIMEOUT = 1800
FIGURE_TIMEOUT = 300
# The kill has a limit of its own, so a tree that will not end cannot hold the caller.
_KILL_TIMEOUT = 30

# Every child `run` waits on, for `stop_running`.
_RUNNING: "set[subprocess.Popen[str]]" = set()
_RUNNING_LOCK = threading.Lock()


def engine_opts() -> list[str]:
    """No shell escape at all, and the read fence."""
    return ["-no-shell-escape", f"--lua={READ_FENCE}"]


def engine_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """The read rules come last, so neither the host nor a caller can loosen them."""
    return {
        **os.environ,
        **(extra or {}),
        "max_print_line": _MAX_PRINT_LINE,
        "openin_any": "r",
    }


def run(
    program: str,
    args: list[str],
    *,
    timeout: float,
    cwd: "str | os.PathLike[str] | None" = None,
    env: dict[str, str] | None = None,
    encoding: str | None = None,
    errors: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """For a program that can start the engine itself (pandoc): killing that program alone leaves
    its LuaLaTeX running. The whole tree is ended at the limit (`subprocess.TimeoutExpired`), on an
    interrupt and on SIGTERM, since a terminal's Ctrl-C no longer reaches a child in its own
    session.
    """
    # Windows needs no group: `taskkill /T` follows parent to child, and Ctrl-C stays as it was.
    own_session = {} if sys.platform == "win32" else {"start_new_session": True}
    argv = [programs.require_program(program), *args]
    pipe = subprocess.PIPE
    with (
        _terminating(),
        subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdout=pipe,
            stderr=pipe,
            text=True,
            encoding=encoding,
            errors=errors,
            **own_session,
        ) as process,
        _registered(process),
    ):
        try:
            out, err = process.communicate(timeout=timeout)
        except BaseException:
            # The caller waits for this exception, not for one the kill raised.
            with contextlib.suppress(Exception):
                _end_tree(process)
            raise
    return subprocess.CompletedProcess(argv, process.returncode, out, err)


@contextlib.contextmanager
def _registered(process: "subprocess.Popen[str]") -> Iterator[None]:
    with _RUNNING_LOCK:
        _RUNNING.add(process)
    try:
        yield
    finally:
        with _RUNNING_LOCK:
            _RUNNING.discard(process)


def stop_running() -> None:
    """For a host that stops while a `run` waits on another thread, which no signal reaches: that
    `run` then returns its killed child's exit status. Signals only; the waiting thread reaps.
    """
    with _RUNNING_LOCK:
        running = list(_RUNNING)
    for process in running:
        with contextlib.suppress(Exception):
            _signal_tree(process)


def _end_tree(process: "subprocess.Popen[str]", platform: str = sys.platform) -> None:
    try:
        _signal_tree(process, platform)
    finally:
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.communicate(timeout=_KILL_TIMEOUT)


def _signal_tree(process: "subprocess.Popen[str]", platform: str = sys.platform) -> None:
    """The child itself is killed whatever becomes of the tree's kill."""
    try:
        if platform == "win32":
            quiet = subprocess.DEVNULL
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                subprocess.run(
                    [programs.require_program("taskkill"), "/PID", str(process.pid), "/T", "/F"],
                    stdin=quiet,
                    stdout=quiet,
                    stderr=quiet,
                    check=False,
                    timeout=_KILL_TIMEOUT,
                )
        else:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)  # pylint: disable=no-member
    finally:
        process.kill()


def _stop_on_sigterm(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


@contextlib.contextmanager
def _terminating() -> Iterator[None]:
    """SIGTERM's default ends this process at once, with the child's session still running."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    before = signal.signal(signal.SIGTERM, _stop_on_sigterm)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, before)
