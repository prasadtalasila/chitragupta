"""One slow call in a fresh process. Nothing here may import `chitragupta.core` at module level: the
root is fixed by the first import. Pickle crosses only the pipes between the server and a child it
started.
"""

import contextlib
import importlib
import os
import pickle
import struct
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from typing import IO, Any

UNPICKLABLE = "The call's answer could not be sent back to the webapp: {error}"
# The exit of a child whose server went away before taking its answer.
ORPHANED = 75
INTERRUPTED = 130
WATCHER = "chitragupta-spare-watch"

_LENGTH = struct.Struct(">I")


def packed(data: bytes) -> bytes:
    return _LENGTH.pack(len(data)) + data


def framed(value: Any) -> bytes:
    return packed(pickle.dumps(value))


def read_frame(reader: IO[bytes]) -> Any | None:
    """None when the other end closed, part way through a frame too."""
    head = reader.read(_LENGTH.size)
    if len(head) < _LENGTH.size:
        return None
    (size,) = _LENGTH.unpack(head)
    data = reader.read(size)
    return pickle.loads(data) if len(data) == size else None


def raised(exc: BaseException) -> tuple[str, Any]:
    # By parts, never the instance: a refusal whose __init__ takes other
    # arguments (spec's, registry's) would not unpickle in the parent.
    kind = type(exc)
    return "raised", (kind.__module__, kind.__qualname__, exc.args, vars(exc))


def answer_of(module: str, name: str, kwargs: dict[str, Any]) -> tuple[str, Any]:
    try:
        return "ok", getattr(importlib.import_module(module), name)(**kwargs)
    except Exception as exc:  # noqa: BLE001 - the parent raises it as the route's own
        # Here, not in the parent: the traceback that names the file does not cross the pipe.
        failures = importlib.import_module("chitragupta.core.failures")
        return raised(failures.explained(exc) or exc)


def encoded(answer: tuple[str, Any]) -> bytes:
    try:
        return pickle.dumps(answer)
    except Exception as exc:  # noqa: BLE001 - any value a builder returned
        return pickle.dumps(raised(RuntimeError(UNPICKLABLE.format(error=exc))))


class _Fate:
    """The first of the answer and the server's going decides, under one lock: stopping a call's
    programs can end the call, and its answer must not then win (Windows' tree kill is slow).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._decided: str | None = None

    def decide(self, outcome: str) -> bool:
        with self._lock:
            self._decided = self._decided or outcome
            return self._decided == outcome


def _orphaned(fd: int, fate: _Fate, leave: Callable[[int], object]) -> None:
    # The server writes nothing after the request and keeps stdin open until it has read the answer,
    # so a read that returns before the answer is written means it died; after, the child is left to
    # exit by the normal path, its atexit handlers included. The raw fd, never the buffered reader:
    # a lock this thread held would abort the interpreter's own shutdown.
    with contextlib.suppress(OSError):
        os.read(fd, 1)
    if not _filed_already() and fate.decide("orphaned"):
        _stop_started()
        _staging("discard")
        leave(ORPHANED)


def _staging(call: str) -> Any:
    # By name, and only if a builder loaded it: nothing here imports `core` at module level.
    staging = sys.modules.get("chitragupta.core.report_staging")
    return None if staging is None else getattr(staging, call)()


def _filed_already() -> bool:
    # Closes the filing gate, so nothing more is moved into place. Once a report is filed the call
    # must answer: its caller would otherwise be told that nothing changed.
    return _staging("close") is False


def _stop_started() -> None:
    # A render's pandoc and TeX engine run in a session of their own, which outlives this process.
    started = sys.modules.get("chitragupta.core.tex_engine")
    if started is not None:
        started.stop_running()


def serve(
    warm: Sequence[str],
    reader: IO[bytes],
    writer: IO[bytes],
    leave: Callable[[int], object] = os._exit,
) -> None:
    for module in warm:
        importlib.import_module(module)
    asked = read_frame(reader)
    if asked is None:
        return
    fate = _Fate()
    watch = (reader.fileno(), fate, leave)
    threading.Thread(target=_orphaned, args=watch, name=WATCHER, daemon=True).start()
    answer = packed(encoded(answer_of(*asked)))
    # Before the write: the server may read the answer and close stdin before the flush returns.
    # A closed gate means this call was told to stop: what it returned was not filed, and an error
    # may only be its staged folder going.
    if not _staging("closed") and fate.decide("answered"):
        writer.write(answer)
        writer.flush()
    else:
        _staging("discard")
        leave(ORPHANED)


@contextlib.contextmanager
def quiet_interrupt() -> Iterator[None]:
    # A terminal's Ctrl-C reaches this child too; the server says goodbye, not each child.
    try:
        yield
    except KeyboardInterrupt:
        sys.exit(INTERRUPTED)


def main(argv: Sequence[str]) -> None:
    # The answer owns fd 1; a builder's own print goes to stderr instead.
    channel = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    # The request and the orphan watch own fd 0, on a copy no program the call starts inherits: its
    # input is the null device. A program given the pipe would wait on input that never comes, and
    # on Windows the call hung while the watch's read was pending. The copy is never closed: on
    # Windows a close waits for that pending read, so the process exit ends it instead.
    control = os.fdopen(os.dup(0), "rb", closefd=False)
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.close(null)
    with channel:
        with quiet_interrupt():
            serve(argv, control, channel)
