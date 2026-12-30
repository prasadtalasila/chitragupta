"""The scope guard: inside every chitragupta command, refuse a write the current scope does not
cover. It runs after argparse, so an abbreviated flag or its `=` form is already the builder's
argument.
"""

import os
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from types import MappingProxyType

from chitragupta.core.policy import binding, draft_paths, rows, scope
from chitragupta.core.refusals import WriteScopeRefused

Roots = Callable[[], draft_paths.Roots]

# Inside an admitted run: True when it may write, so nested builders pass;
# False when it files nothing, so they are checked again.
_RUN: ContextVar[bool | None] = ContextVar("chitragupta_guard_run", default=None)


# The read verbs that open whatever file they are given, by the argument naming it: under a scope
# each must resolve inside the content directory, as `draft gate`'s own check holds its draft.
READS = MappingProxyType(
    {"draft dossier sections": "draft", "draft style": "drafts", "figure check": "figure"}
)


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


def _unread(verb: str, name: str, value: object) -> WriteScopeRefused:
    return WriteScopeRefused(
        f"`{verb}` would read `{value}` (its `{name}`), and in this conversation it reads only "
        "files under the project's content directory. Ask the person to approve exactly this "
        "command."
    )


def _read_stray(
    verb: str, arguments: Mapping[str, object], roots: Roots | None
) -> tuple[str, object] | None:
    name = READS.get(verb)
    if name is None:
        return None
    value = arguments.get(name)
    found = roots() if roots else None
    trees = [found.drafts, found.dossiers, found.rendered, found.review] if found else []
    kept = [draft_paths.real(tree) for tree in trees]
    for item in value if isinstance(value, list | tuple) else [value]:
        if item and not any(draft_paths.real(str(item)).is_relative_to(d) for d in kept):
            return name, item
    return None


def _elsewhere(row: rows.Row, name: str, value: object, draft: str) -> WriteScopeRefused:
    if binding.ROLES[row.number].get(name) == "own_file":
        return WriteScopeRefused(
            f"`{_mode(row)}` would copy `{value}` (its `{name}`) into the draft's review folder, "
            f"and this conversation may compare `{draft}` only with one of its snapshots or its "
            "own files. Ask the person to approve exactly this command."
        )
    if value is None:
        return WriteScopeRefused(
            f"`{_mode(row)}` with no `{name}` would write beyond `{draft}`, the one draft "
            "this conversation may write. Name that draft's own path."
        )
    return WriteScopeRefused(
        f"`{_mode(row)}` would write to `{value}` (its `{name}`), and this conversation may "
        f"write only `{draft}` and its paths. Ask the person to choose that draft in the top "
        "bar, or to approve exactly this command."
    )


# Not a draft-scope row, or no draft paths to hold it to: `_outside`'s refusal.
_UNPLACED = ("", None)


def _stray(row: rows.Row, arguments: Mapping[str, object], paths) -> tuple[str, object] | None:
    if paths is None or row.number not in binding.ROLES:
        return _UNPLACED
    return binding.unbound(row.number, arguments, paths)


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


def _draft_of(arguments: Mapping[str, object], roots: Roots | None) -> str | None:
    named = arguments.get("draft")
    if not named or roots is None:
        return None
    return draft_paths.draft_named(roots(), draft_paths.real(str(named)))


def _filing(verb: str, arguments: Mapping[str, object], roots: Roots | None) -> bool:
    current = scope.load()
    if current.unrestricted:
        return True
    writes = [row for row in rows.rows_of(verb) if row.tier != 1 and rows.holds(row, arguments)]
    if any(row.always_denied for row in writes):
        raise _never(verb)
    bound = current.draft and roots and draft_paths.of(roots(), current.draft)
    strays = {row.number: _stray(row, arguments, bound) for row in writes}
    draft = _draft_of(arguments, roots) if current.only_reads else None
    followed = (draft, arguments.get("card")) in current.readings
    left = [
        row
        for row in writes
        if strays[row.number] is not None and not (followed and row.filed_under_read)
    ]
    needed = sorted((row for row in left if not row.unfiled_under_read), key=lambda row: row.base)
    read = _read_stray(verb, arguments, roots)
    if not needed and read is None:
        approved = draft and any(row.filed_under_read for row in left) and _use_once(current)
        return bool(writes) and (not left or bool(approved))
    if _use_once(current):
        return bool(needed) or (bool(writes) and not left)
    if not needed:
        raise _unread(verb, *read)
    name, value = strays[needed[0].number] or _UNPLACED
    if current.draft and name:
        raise _elsewhere(needed[0], name, value, current.draft)
    raise _outside(needed[0], current)


@contextmanager
def admit(verb: str, arguments: Mapping[str, object], roots: Roots | None = None) -> Iterator[None]:
    """Raises `WriteScopeRefused` before the run. Under `draft:`, a missing `roots` means the draft
    scope admits nothing.
    """
    if _RUN.get():
        yield
        return
    token = _RUN.set(_filing(verb, arguments, roots))
    try:
        yield
    finally:
        _RUN.reset(token)


def files() -> bool:
    filing = _RUN.get()
    return scope.load().unrestricted if filing is None else filing


def refuse_always(verb: str) -> None:
    """For the commands outside `results.command`: refused whenever the
    variable is set, whatever the file holds."""
    if not scope.load().unrestricted:
        raise _never(verb)
