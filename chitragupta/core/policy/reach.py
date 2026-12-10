"""Which file paths and which words of a line reach a private directory, read
by `decide` under every harness."""

import glob
import os
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

from chitragupta.core.policy import homes, lines, opencode, private, scope, state_home

SKILL_HOMES = (".claude", ".agents", ".opencode")
CONFIG = "config.toml"

# No ordinary command comes near either bound, and a path is at most 4096
# bytes on Linux; past them the line is refused unread, so no rule's cost
# grows with what the agent sends.
MAX_LINE = 16 * 1024
MAX_WORD = 4 * 1024

_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
_GLOB = frozenset("*?[{")
_CLUSTER = re.compile(r"-[A-Za-z0-9]+")


def _folded(path: Path) -> Path:
    return Path(str(path).casefold())


def read_roots(layout) -> list[Path]:
    """The directories every scope may read a named file in."""
    return [layout.root]


def search_roots(layout) -> list[Path]:
    """The directories every scope may search."""
    return [layout.content, *(layout.root / home / "skills" for home in SKILL_HOMES)]


# Folded, and by inode too: a hard link to a secret cannot be traced back to
# it, so any file in the project with a second link is refused alike.
def secret_file(path: Path, layout) -> bool:
    """Whether a resolved path is the root's `config.toml`, a `.env` file or
    anything at or under a `.git` entry in the project, or a file in the
    project with more than one hard link: each can hold keys."""
    config = (layout.root / CONFIG).resolve()
    if _folded(path) == _folded(config):
        return True
    root = _folded(layout.root.resolve())
    inside = _folded(path).is_relative_to(root)
    if inside and private.secret_part(_folded(path).relative_to(root)):
        return True
    try:
        stat = os.stat(path)
    except (OSError, ValueError):
        return False
    if inside and path.is_file() and stat.st_nlink > 1:
        return True
    try:
        return os.path.samestat(stat, os.stat(config))
    except (OSError, ValueError):
        return False


# The `.codex` segment rule's counterpart: an `opencode` segment with an
# `auth.json` after it is the person's key, wherever their data directory is.
def private_path(path: Path, layout) -> bool:
    """Whether a resolved path is in a private directory or is an OpenCode
    `auth.json`."""
    folded = _folded(path)
    if any(folded.is_relative_to(_folded(d.resolve())) for d in private.owned(layout)):
        return True
    parts = folded.parts
    return "opencode" in parts and "auth.json" in parts[parts.index("opencode") + 1 :]


# Walked as `opencode.search_reaches` walks, hidden names and links
# followed, capped alike; a link out of the project fails it, wherever to.
def search_stays(path: Path, layout) -> bool:
    """Whether a recursive search from the resolved `path` reads only inside
    the project root, and no secret file or private path."""
    root = layout.root.resolve()
    tree = os.path.join(glob.escape(str(path)), "**")
    for count, match in enumerate(glob.iglob(tree, recursive=True, include_hidden=True), 1):
        found = Path(match).resolve()
        if count > opencode.EXPANSION_LIMIT or not found.is_relative_to(root):
            return False
        if secret_file(found, layout) or private_path(found, layout):
            return False
    return True


def oversized(line: str) -> bool:
    """Whether the line, or a word of it, is longer than the policy reads."""
    return len(line) > MAX_LINE or any(len(word) > MAX_WORD for word in line.split())


def _reaches(word: str, layout, hidden: list[Path], exempt: set[Path]) -> str | None:
    if homes.unexpanded(word, layout.home):
        return "expansion"
    word = homes.expanded(word, layout.home)
    try:
        resolved = _folded((layout.base / word).resolve())
    except (OSError, ValueError):
        return "scope_file"
    if resolved in exempt:
        return None
    return "above_private" if any(d.is_relative_to(resolved) for d in hidden) else None


# An option's value may be attached after any letter of a short-option
# cluster (`-xzvC~`), so one candidate per letter, never per character: the
# work stays linear in the word. `--name=value` is split at the `=`.
def _candidates(words: Iterable[str]) -> Iterator[str]:
    for word in words:
        yield word
        cluster = _CLUSTER.match(word)
        if cluster:
            yield from (v for at in range(2, cluster.end() + 1) if (v := word[at:]))


# Fails closed, on every word of every line, whatever the program: what reads
# a path, and whether it recurses, is not parsed. The root and its read
# roots keep their own rules.
def blocked_word(line: str, layout) -> tuple[str, str] | None:
    """The first word, in line order, at or above a private directory or holding
    an expansion, with its reason."""
    hidden = [_folded(d.resolve()) for d in private.owned(layout)]
    exempt = {_folded(d.resolve()) for d in (layout.root, *search_roots(layout))}
    words = dict.fromkeys(w for text in lines.spellings(line) for w in _WORDS.split(text) if w)
    for word in _candidates(words):
        if _GLOB & set(word):
            continue
        reason = _reaches(word, layout, hidden, exempt)
        if reason is not None:
            return reason, word
    return None


def names_above(line: str, layout) -> bool:
    """Whether a word of the line, or an option's value, names a directory
    at or above a private one, or holds an expansion that could."""
    return oversized(line) or blocked_word(line, layout) is not None


# `scope_file` checks run first: a line that names something private keeps
# that reason whatever else it holds.
def private_line(line: str, layout) -> tuple[str, str] | None:
    forms = {
        f for d in private.named(layout) for f in (str(d), d.as_posix(), str(d.resolve()), d.name)
    }
    for text in lines.spellings(line):
        if any(form.casefold() in text.casefold() for form in forms):
            return "scope_file", ""
    if homes.names_variable(line, scope.VARIABLE) or homes.names_codex_variable(line):
        return "scope_file", ""
    segment = homes.codex_segment(line)
    if segment == ".codex" or state_home.named(line):
        return "scope_file", ""
    found = opencode.secrets_reason(line, layout)
    if found is not None:
        return found, ""
    if segment is not None:
        return "expansion", segment
    glob = opencode.glob_word(line, layout.base, private.owned(layout))
    return None if glob is None else ("expansion", glob)
