"""What the agent may currently change: `read`, or one draft, and the one-shot entries a person
approved. The webapp server owns the file.
"""

import json
import os
import re
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, TypeVar

VARIABLE = "CHITRAGUPTA_WRITE_SCOPE_FILE"

DRAFT_SUFFIXES = (".md", ".tex")

_ONCE = re.compile(r"once ([0-9a-f]{16}) (\[.*\])")


@dataclass(frozen=True)
class Once:
    nonce: str
    # The approved command's words from `-m` on, as `sys.orig_argv[1:]`.
    words: tuple[str, ...]


@dataclass(frozen=True)
class Scope:
    # POSIX, relative to the project root, under `content/drafts/`.
    draft: str | None = None
    unrestricted: bool = False
    terminal: bool = False
    # Each draft and card whose reading the webapp follows and shows.
    readings: tuple[tuple[str, str], ...] = ()
    once: tuple[Once, ...] = field(default=(), compare=False)
    # A used one-shot entry leaves its marker beside it.
    file: str | None = field(default=None, compare=False)

    @property
    def only_reads(self) -> bool:
        return self.draft is None and not (self.unrestricted or self.terminal)


T = TypeVar("T")

READ = Scope()
UNRESTRICTED = Scope(unrestricted=True)
TERMINAL = Scope(terminal=True)

# Opening a FIFO for reading waits for a writer unless it is non-blocking;
# O_BINARY keeps Windows from translating the bytes under the text layer.
_OPEN_FLAGS = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)

_OVERRIDE: ContextVar[Scope | None] = ContextVar("chitragupta_write_scope", default=None)


def draft_problem(path: str) -> str | None:
    """Shared by the parser and the bind route: a POSIX path under `content/drafts/`, free of empty,
    `.` and `..` parts, outside every `figures/`, ending in `.md` or `.tex`.
    """
    parts = path.split("/")
    if "\\" in path or parts[:2] != ["content", "drafts"] or len(parts) < 3:
        return f"`{path}` is not a path under `content/drafts/`."
    if {"", ".", ".."} & set(parts):
        return f"`{path}` has an empty, `.` or `..` part."
    if "figures" in parts:
        return f"`{path}` is inside a `figures/` directory, which holds figures, not drafts."
    if PurePosixPath(parts[-1]).suffix not in DRAFT_SUFFIXES:
        return f"`{path}` is not a draft: a draft's name ends in `.md` or `.tex`."
    return None


def _draft(line: str) -> str | None:
    if not line.startswith("draft:"):
        return None
    path = line.removeprefix("draft:")
    return None if draft_problem(path) else path


def _once(line: str) -> Once | None:
    matched = _ONCE.fullmatch(line)
    if matched is None:
        return None
    try:
        words = json.loads(matched.group(2))
    except ValueError:
        return None
    if not words or not all(isinstance(word, str) for word in words):
        return None
    return Once(matched.group(1), tuple(words))


def _reading(line: str) -> tuple[str, str] | None:
    try:
        draft, card = json.loads(line.removeprefix("reading "))
    except (ValueError, TypeError):
        return None
    named = isinstance(draft, str) and isinstance(card, str) and not draft_problem(draft)
    return (draft, card) if named else None


# Anything but the format is unparseable, which is `read` with no entry:
# a bad file can only refuse more.
def parse(text: str, file: str | None = None) -> Scope:
    lines = text.removesuffix("\n").split("\n")
    draft = _draft(lines[0])
    if lines[0] != "read" and draft is None:
        return READ
    reads = [line for line in lines[1:] if line.startswith("reading ")]
    readings = [_reading(line) for line in reads]
    entries = [_once(line) for line in lines[1:] if line not in reads]
    if None in entries or None in readings:
        return READ
    return Scope(
        draft=draft,
        readings=tuple(readings),  # type: ignore[arg-type]
        once=tuple(entries),  # type: ignore[arg-type]
        file=file,
    )


def load() -> Scope:
    """Read afresh on every call. `UNRESTRICTED` only with the variable unset; a file that is not a
    readable regular one is `READ`.
    """
    overridden = _OVERRIDE.get()
    if overridden is not None:
        return overridden
    path = os.environ.get(VARIABLE)
    if path is None:
        return UNRESTRICTED
    text = _regular_text(path)
    return READ if text is None else parse(text, path)


def clicked() -> bool:
    """A person's click: only the webapp server overrides with `UNRESTRICTED`, while a terminal has
    it from `load` with no override.
    """
    return _OVERRIDE.get() == UNRESTRICTED


def _regular_text(path: str) -> str | None:
    try:
        descriptor = os.open(path, _OPEN_FLAGS)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        with open(descriptor, encoding="utf-8", closefd=False) as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None
    finally:
        os.close(descriptor)


@contextmanager
def override(scope: Scope) -> Iterator[None]:
    token = _OVERRIDE.set(scope)
    try:
        yield
    finally:
        _OVERRIDE.reset(token)


# For a core call that is not a builder: run on the thread that makes the
# call, since the context variable a caller sets elsewhere would not follow it.
def run(scope: Scope, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    with override(scope):
        return fn(*args, **kwargs)
