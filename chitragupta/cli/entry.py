"""The one place a failure the user can act on becomes a line and an exit code, not a traceback. An
exception nothing here names is a bug, and keeps its traceback.
"""

import importlib
import os
import select
import sys
from collections.abc import Callable, Sequence

from chitragupta.core.config_load import ConfigValueError, NoProjectError
from chitragupta.core.refusals import EnvironmentRefused, Refusal

EXIT_NO_PROJECT = 2
# What a shell reports for a program ended by SIGINT and by SIGPIPE.
EXIT_INTERRUPTED = 130
EXIT_PIPE_CLOSED = 141
INTERRUPTED = (
    "Interrupted: the command stopped before it finished. Run it again when you are ready."
)
PIPE_CLOSED = 141
INTERRUPTED = (
    "Interrupted: the command stopped before it finished. Run it again when you are ready."
)
BAD_SETTINGS = (
    "The settings cannot be used: {exc}\n"
    "Correct config.toml or the environment variable, then run this again."
)
PIPE_CLOSED = "Output cut short: the program reading it closed the pipe."
# `draft gate` could not check anything: the code `citation_gate_hook.py`
# blocks on as "not a bad citekey". Pinned to `ledger_refusals.EXIT_UNREADABLE`
# in tests/cli/test_entry.py.
EXIT_GATE_COULD_NOT_RUN = 3


def exit_code(layer: str, args: Sequence[str]) -> int:
    gate = layer == "draft" and list(args[:1]) == ["gate"]
    return EXIT_GATE_COULD_NOT_RUN if gate else EXIT_NO_PROJECT


def interrupted() -> int:
    from chitragupta.cli import _run

    _run.complain(f"\n{INTERRUPTED}")
    return EXIT_INTERRUPTED


def _flushed(run: Callable[[], int]) -> int:
    # In here, not at interpreter exit, where a closed pipe can no longer be caught.
    try:
        return run()
    finally:
        sys.stdout.flush()


def _pipe_closed() -> bool:
    """Whether it is stdout's reader that went away, and not some other pipe's."""
    try:
        sys.stdout.flush()
        # A failed write may already have dropped its text, and then the flush succeeds.
        if not _reader_gone(sys.stdout.fileno()):
            return False
    except BrokenPipeError:
        pass
    # Text still buffered would fail again on the flush at exit.
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, sys.stdout.fileno())
    os.close(null)
    return True


def _reader_gone(fd: int) -> bool:
    poll = getattr(select, "poll", None)  # absent on Windows
    if poll is None:
        return False
    asked = poll()
    asked.register(fd, 0)
    return any(event & select.POLLERR for _fd, event in asked.poll(0))


def _refused(exc: Refusal, layer: str, args: Sequence[str]) -> int:
    from chitragupta.cli import _run

    if exit_code(layer, args) == EXIT_GATE_COULD_NOT_RUN:
        exc.exit_code = EXIT_GATE_COULD_NOT_RUN
    return _run.print_refusal(exc, {}, as_json="--json" in args and exc.envelope is not None)


def _explained(exc: Exception) -> Refusal | None:
    from chitragupta.core.failures import explained

    return explained(exc)


def guarded(layer: str, args: Sequence[str], run: Callable[[], int]) -> int:
    from chitragupta.cli import _run

    try:
        return _flushed(run)
    except NoProjectError as exc:
        _run.complain(exc)
        return exit_code(layer, args)
    except ConfigValueError as exc:
        _run.complain(exc)
        return 1
    except KeyboardInterrupt:
        return interrupted()
    except EnvironmentRefused as exc:
        return _refused(exc, layer, args)
    except (OSError, UnicodeDecodeError) as exc:
        if isinstance(exc, BrokenPipeError) and _pipe_closed():
            _run.complain(PIPE_CLOSED)
            return EXIT_PIPE_CLOSED
        known = _explained(exc)
        if known is None:
            raise
        return _refused(known, layer, args)


def launcher(module: str, layer: str, attr: str = "main") -> Callable[..., int]:
    """The `main` of a `python -m chitragupta.<layer>` shim, which must stay
    importable without a project: a layer reads `config.toml` when it is
    imported, so the import happens inside the guard, on the first call."""

    def main(*args: object, **options: object) -> int:
        argv = args[0] if args and args[0] is not None else sys.argv[1:]
        return guarded(
            layer,
            argv,  # type: ignore[arg-type]
            lambda: getattr(importlib.import_module(module), attr)(*args, **options),
        )

    return main
