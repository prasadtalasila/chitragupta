"""The scope guard: inside every chitragupta command, refuse a write the
current scope does not cover. It runs after argparse, so an abbreviated
flag or its `=` form is already the builder's argument."""

import os
import sys
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

from chitragupta.core.policy import rows, scope
from chitragupta.core.refusals import WriteScopeRefused

# Inside an admitted run: True when it may write, so nested builders pass;
# False when it files nothing, so they are checked again.
_RUN: ContextVar[bool | None] = ContextVar("chitragupta_guard_run", default=None)


def _holds(row: rows.Row, arguments: Mapping[str, object]) -> bool:
    for name, wanted in row.when.items():
        value = arguments.get(name)
        if (bool(value) != wanted) if isinstance(wanted, bool) else (value != wanted):
            return False
    return not row.when_any or any(arguments.get(name) for name in row.when_any)


def _mode(row: rows.Row) -> str:
    return f"{row.verb} {'/'.join(row.flags)}" if row.flags else row.verb


def _never(verb: str) -> WriteScopeRefused:
    return WriteScopeRefused(
        f"`{verb}` is a person's to run, never an agent's: ask the person to run it "
        "in a terminal or from the webapp."
    )


def _outside(row: rows.Row, current: scope.Scope) -> WriteScopeRefused:
    held = (
        "this conversation may only read"
        if current.draft is None
        else f"this conversation's scope, `draft:{current.draft}`, does not cover it"
    )
    return WriteScopeRefused(
        f"`{_mode(row)}` writes, and {held}. Ask the person to run it, or to approve "
        "exactly this command."
    )


# The marker makes the entry single-use: O_EXCL fails if it was used.
def _use_once(current: scope.Scope) -> bool:
    words = tuple(sys.orig_argv[1:])
    for entry in current.once:
        if current.file is None or entry.words != words:
            continue
        try:
            marker = os.open(
                f"{current.file}.used-{entry.nonce}", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
        except OSError:
            continue
        os.close(marker)
        return True
    return False


def _filing(verb: str, arguments: Mapping[str, object]) -> bool:
    current = scope.load()
    if current.unrestricted:
        return True
    writes = [row for row in rows.rows_of(verb) if row.tier != 1 and _holds(row, arguments)]
    if any(row.always_denied for row in writes):
        raise _never(verb)
    needed = sorted((row for row in writes if not row.unfiled_under_read), key=lambda row: row.base)
    if not needed:
        return False
    if _use_once(current):
        return True
    raise _outside(needed[0], current)


@contextmanager
def admit(verb: str, arguments: Mapping[str, object]) -> Iterator[None]:
    """Raises `WriteScopeRefused` before the run when a write row whose
    predicate holds is outside the scope."""
    if _RUN.get():
        yield
        return
    token = _RUN.set(_filing(verb, arguments))
    try:
        yield
    finally:
        _RUN.reset(token)


def files() -> bool:
    """Whether an always-filing aid files its report in this run."""
    filing = _RUN.get()
    return scope.load().unrestricted if filing is None else filing


def refuse_always(verb: str) -> None:
    """For the commands outside `results.command`: refused whenever the
    variable is set, whatever the file holds."""
    if not scope.load().unrestricted:
        raise _never(verb)
