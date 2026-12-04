"""Which file paths and which words of a line reach a private directory, read
by `decide` under every harness."""

import re
from collections.abc import Iterator
from pathlib import Path

from chitragupta.core.policy import homes, lines, private

SKILL_HOMES = (".claude", ".agents", ".opencode")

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
    """The directories every scope may read."""
    return [layout.content, *(layout.root / home / "skills" for home in SKILL_HOMES)]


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


def oversized(line: str) -> bool:
    """Whether the line, or a word of it, is longer than the policy reads."""
    return len(line) > MAX_LINE or any(len(word) > MAX_WORD for word in line.split())


def _reaches(word: str, layout, hidden: list[Path], exempt: set[Path]) -> bool:
    if homes.unexpanded(word, layout.home):
        return True
    word = homes.expanded(word, layout.home)
    try:
        resolved = _folded((layout.base / word).resolve())
    except (OSError, ValueError):
        return True
    return resolved not in exempt and any(d.is_relative_to(resolved) for d in hidden)


# An option's value may be attached after any letter of a short-option
# cluster (`-xzvC~`), so one candidate per letter, never per character: the
# work stays linear in the word. `--name=value` is split at the `=`.
def _candidates(words: set[str]) -> Iterator[str]:
    for word in words:
        yield word
        cluster = _CLUSTER.match(word)
        if cluster:
            yield from (v for at in range(2, cluster.end() + 1) if (v := word[at:]))


# Fails closed, on every word of every line, whatever the program: what reads
# a path, and whether it recurses, is not parsed. The root and its read
# roots keep their own rules.
def names_above(line: str, layout) -> bool:
    """Whether a word of the line, or an option's value, names a directory
    at or above a private one, or holds an expansion that could."""
    if oversized(line):
        return True
    hidden = [_folded(d.resolve()) for d in private.owned(layout)]
    exempt = {_folded(d.resolve()) for d in (layout.root, *read_roots(layout))}
    words = {w for text in lines.spellings(line) for w in _WORDS.split(text) if w}
    return any(
        _reaches(w, layout, hidden, exempt) for w in _candidates(words) if not _GLOB & set(w)
    )
