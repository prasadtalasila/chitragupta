"""Which file paths and words of a line reach a private directory, under every harness."""

import os
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

from chitragupta.core.policy import (
    homes,
    line_reader,
    lines,
    moves,
    opencode,
    private,
    scope,
    searches,
    state_home,
    walks,
)

SKILL_HOMES = (".claude", ".agents", ".opencode")
CONFIG = "config.toml"

# Past either bound the line is refused unread, so no rule's cost grows with what the agent sends.
MAX_LINE = 16 * 1024
MAX_WORD = 4 * 1024

_GLOB = frozenset("*?[{")
_CLUSTER = re.compile(r"-[A-Za-z0-9]+")
_FIXED_NAMES = frozenset({"opencode", ".codex", "chitragupta-webapp"})


def _folded(path: Path) -> Path:
    return Path(str(path).casefold())


def read_roots(layout) -> list[Path]:
    return [layout.root]


def search_roots(layout) -> list[Path]:
    return [layout.content, *(layout.root / home / "skills" for home in SKILL_HOMES)]


# Folded, and by inode too: a hard link to a secret cannot be traced back to it, so any file in the
# project with a second link is refused alike.
def secret_file(path: Path, layout) -> bool:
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


# An `opencode` segment with an `auth.json` after it is the person's key, wherever their data
# directory is.
def private_path(path: Path, layout) -> bool:
    folded = _folded(path)
    if any(folded.is_relative_to(_folded(d.resolve())) for d in private.owned(layout)):
        return True
    parts = folded.parts
    return "opencode" in parts and "auth.json" in parts[parts.index("opencode") + 1 :]


# Walked as `searches.search_reaches` walks, hidden names and links
# followed, capped alike; a link out of the project fails it, wherever to.
def search_stays(path: Path, layout) -> bool:
    return walks.stays(path, layout.root, layout.root / CONFIG, private.owned(layout))


def oversized(line: str) -> bool:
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
    hidden = [_folded(d.resolve()) for d in private.owned(layout)]
    exempt = {_folded(d.resolve()) for d in (layout.root, *search_roots(layout))}
    words = dict.fromkeys(
        w for text in lines.spellings(line) for w in line_reader.PATH_WORDS.split(text) if w
    )
    for word in _candidates(words):
        if _GLOB & set(word):
            continue
        reason = _reaches(word, layout, hidden, exempt)
        if reason is not None:
            return reason, word
    return None


def names_above(line: str, layout) -> bool:
    """An option's value counts, and so does an expansion that could name one."""
    return oversized(line) or blocked_word(line, layout) is not None


def _private_names(layout) -> set[str]:
    return _FIXED_NAMES | {d.name.casefold() for d in private.owned(layout)}


def _names_relative(line: str, names: set[str]) -> str | None:
    found = None
    for text in lines.spellings(line):
        for word in filter(None, line_reader.PATH_WORDS.split(text.casefold())):
            if word in names:
                return "scope_file"
            if re.search(r"[/\\]", word) and not re.match(r"^(?:[/\\~$]|[a-z]:)", word):
                found = "moved"
    return found


# A search starts where the line moved to, which the rule does not track.
def _moves_or_searches(line: str, layout) -> str | None:
    moved = moves.may_move(line) and moves.leaves_project(line, layout.root, layout.base)
    if moved and (named := _names_relative(line, _private_names(layout))):
        return named
    if searches.searches(line):
        if moved or moves.moves_a_search(line):
            return "moved"
    return "scope_file" if searches.line_reaches(line, layout) else None


def _secrets_reason(line: str, layout) -> str | None:
    """`moved` for a move then a search or relative path, else `scope_file`."""
    if opencode.names_password(line) or opencode.names_person_dirs(line, layout):
        return "scope_file"
    moved = _moves_or_searches(line, layout)
    dirs = private.person(layout)
    codex = bool(dirs) and homes.names_codex_dirs(line, layout.base, layout.home, dirs)
    return "scope_file" if codex else moved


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
    found = _secrets_reason(line, layout)
    if found is not None:
        return found, ""
    if segment is not None:
        return "expansion", segment
    glob = searches.glob_word(line, layout.base, private.owned(layout))
    return None if glob is None else ("expansion", glob)
