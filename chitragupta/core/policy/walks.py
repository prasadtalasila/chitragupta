"""One walk of a search's tree for one decision: every rule that asks what a recursive search
reaches reads the same walk, so a line's cost does not grow with the rules that judge it.
"""

import os
import stat
from collections.abc import Callable, Hashable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from chitragupta.core.policy import private

LIMIT = 10_000
_REPARSE = stat.FILE_ATTRIBUTE_REPARSE_POINT

T = TypeVar("T")

# Lives for one decision only: a tree may change between two, and each must see it as it is.
_MEMO: ContextVar[dict | None] = ContextVar("chitragupta_policy_walks", default=None)


# Strings, not paths: a rule reads ten thousand of these inside a hook's deadline.
@dataclass(frozen=True)
class Entry:
    path: str
    folded: str
    parts: tuple[str, ...]
    # None for a directory, or a file that cannot be read.
    status: os.stat_result | None


@dataclass(frozen=True)
class Tree:
    entries: tuple[Entry, ...]
    # Over the limit, or a link back into a directory the walk is inside: never a tree to allow.
    unbounded: bool


@contextmanager
def remembered() -> Iterator[None]:
    if _MEMO.get() is not None:
        yield
        return
    token = _MEMO.set({})
    try:
        yield
    finally:
        _MEMO.reset(token)


def _once(key: Hashable, make: Callable[[], T]) -> T:
    memo = _MEMO.get()
    if memo is None:
        return make()
    if key not in memo:
        memo[key] = make()
    return memo[key]


def _entry(real: str, is_dir: bool) -> Entry:
    status = None
    if not is_dir:
        try:
            status = os.stat(real)
        except (OSError, ValueError):
            pass
    folded = real.casefold()
    return Entry(real, folded, tuple(folded.split(os.sep)), status)


def _listed(real: str) -> list[os.DirEntry]:
    try:
        with os.scandir(real) as found:
            return list(found)
    except OSError:
        return []


# A Windows junction, or any other reparse point, leads elsewhere as a symbolic link does, and
# a name that cannot be classified is taken for one: only a plain name skips the resolving.
def _linked(child: os.DirEntry) -> bool:
    try:
        attributes = getattr(child.stat(follow_symlinks=False), "st_file_attributes", 0)
        return child.is_symlink() or child.is_junction() or bool(attributes & _REPARSE)
    except OSError:
        return True


# None when the name cannot be resolved, which no rule may take for a tree it has seen.
def _placed(real: str, child: os.DirEntry) -> tuple[str, bool] | None:
    try:
        if not _linked(child):
            return os.path.join(real, child.name), child.is_dir(follow_symlinks=False)
        path = os.path.realpath(child.path)
    except (OSError, ValueError):
        return None
    return path, os.path.isdir(path)


# As `glob` walks `**` with hidden names: every name under the start, a linked directory entered
# through its link and counted again. Only a link is resolved; any other name is its resolved
# directory's child.
def _walk(start: Path) -> Tree:
    top = os.path.realpath(start)
    if not os.path.isdir(top):
        return Tree((), False)
    entries = [_entry(top, True)]
    stack = [(top, frozenset({top}))]
    while stack:
        real, inside = stack.pop()
        for child in _listed(real):
            placed = _placed(real, child)
            if placed is None:
                return Tree(tuple(entries), True)
            path, is_dir = placed
            entries.append(_entry(path, is_dir))
            if len(entries) > LIMIT or (is_dir and path in inside):
                return Tree(tuple(entries), True)
            if is_dir:
                stack.append((path, inside | {path}))
    return Tree(tuple(entries), False)


def tree(start: Path) -> Tree:
    return _once(("tree", start), lambda: _walk(start))


def _folded_dir(path: Path) -> str:
    return str(path.resolve()).casefold().rstrip(os.sep)


def _folded_dirs(dirs: Sequence[Path]) -> tuple[str, ...]:
    return tuple(_folded_dir(d) for d in dirs)


def _under(path: str, directory: str) -> bool:
    return path == directory or path.startswith(directory + os.sep)


def _hidden(entry: Entry, hidden: Sequence[str], secret: bool) -> bool:
    if ".codex" in entry.parts or (secret and private.secret_parts(entry.parts)):
        return True
    return any(_under(entry.folded, d) for d in hidden)


def reaches(start: Path, hidden: Sequence[Path], secret: bool = False) -> bool:
    """Whether the tree holds a private directory or any `.codex`, is over the limit, or, with
    `secret`, holds a `.env` file or `.git` entry.
    """

    def judged() -> bool:
        found = tree(start)
        dirs = _once(("dirs", tuple(hidden)), lambda: _folded_dirs(hidden))
        return found.unbounded or any(_hidden(entry, dirs, secret) for entry in found.entries)

    return _once(("reaches", start, tuple(hidden), secret), judged)


@dataclass(frozen=True)
class _Project:
    root: str
    folded: str
    config: str
    owned: tuple[str, ...]


def _project(root: Path, config: Path, owned: Sequence[Path]) -> _Project:
    top = str(root.resolve()).rstrip(os.sep)
    return _Project(top, top.casefold(), _folded_dir(config), _folded_dirs(owned))


# `reach.secret_file` and `reach.private_path`, on a walked entry. A hard link to the config from
# inside the root is a file with a second link, so its inode is not compared here.
def _kept(entry: Entry, project: _Project) -> bool:
    folded, status, parts = entry.folded, entry.status, entry.parts
    if not _under(entry.path, project.root) or folded == project.config:
        return False
    inside = _under(folded, project.folded)
    below = folded[len(project.folded) :].split(os.sep) if inside else ()
    if private.secret_parts(below) or any(_under(folded, d) for d in project.owned):
        return False
    if status is not None and stat.S_ISREG(status.st_mode) and status.st_nlink > 1:
        return False
    return not ("opencode" in parts and "auth.json" in parts[parts.index("opencode") + 1 :])


def stays(start: Path, root: Path, config: Path, owned: Sequence[Path]) -> bool:
    """Whether the whole tree, within the limit, is in the project and holds no secret file."""

    def judged() -> bool:
        found = tree(start)
        project = _once(("project", *key), lambda: _project(root, config, owned))
        return not found.unbounded and all(_kept(entry, project) for entry in found.entries)

    key = (root, config, tuple(owned))
    return _once(("stays", start, *key), judged)
