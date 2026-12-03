"""Which file paths and which words of a line reach a private directory, read
by `decide` under every harness."""

import re
from pathlib import Path

from chitragupta.core.policy import homes, lines, private

SKILL_HOMES = (".claude", ".agents", ".opencode")

_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
_GLOB = frozenset("*?[{")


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


def _reaches(word: str, layout, hidden: list[Path], exempt: set[Path]) -> bool:
    if homes.unexpanded(word, layout.home):
        return True
    word = homes.expanded(word, layout.home)
    try:
        resolved = _folded((layout.root / word).resolve())
    except (OSError, ValueError):
        return True
    return resolved not in exempt and any(d.is_relative_to(resolved) for d in hidden)


# Fails closed, on every word of every line, whatever the program: what reads
# a path, and whether it recurses, is not parsed; an option's attached value
# may start anywhere in a cluster (`-xzvC~`), so every suffix is read. The
# root and its read roots keep their own rules.
def names_above(line: str, layout) -> bool:
    """Whether a word of the line, or an option's value, names a directory
    at or above a private one, or holds an expansion that could."""
    hidden = [_folded(d.resolve()) for d in private.owned(layout)]
    exempt = {_folded(d.resolve()) for d in (layout.root, *read_roots(layout))}
    words = {w for text in lines.spellings(line) for w in _WORDS.split(text) if w}
    words |= {w[at:] for w in words if w.startswith("-") for at in range(2, len(w))}
    return any(_reaches(w, layout, hidden, exempt) for w in words if not _GLOB & set(w))
