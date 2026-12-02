"""What `decide` keeps from the agent for OpenCode: the server's password,
which answers the server's permission requests, the lines that could print
it with the rest of the environment, and the project's root config files,
which the next `opencode serve` loads."""

import glob
import os
import re
from collections.abc import Sequence
from pathlib import Path

from chitragupta.core.policy import lines

PASSWORD = "OPENCODE_SERVER_PASSWORD"
ROOT_CONFIGS = ("opencode.json", "opencode.jsonc")

_ENVIRONMENT_PROGRAMS = frozenset(
    {"printenv", "set", "export", "declare", "typeset", "readonly", "compgen"}
)
_ENVIRONMENT_TEXT = re.compile(
    r"environb?(?![a-z0-9])|process\.env\b|%env\b|\benv:|\bgetenv\b|getenvironmentvariable"
    r"|(?:^|[\s'\"=:])/proc/"
)


def names_password(line: str) -> bool:
    """Whether the line names the password in any spelling or case."""
    return any(PASSWORD.casefold() in text.casefold() for text in lines.spellings(line))


# Resolved, so a write through a link to it, or to the file it links to,
# is the same write; folded, for a case-insensitive file system.
def root_config(path: Path, root: Path) -> bool:
    """Whether a resolved path is one of the root's config files."""
    folded = str(path).casefold()
    return any(folded == str((root / name).resolve()).casefold() for name in ROOT_CONFIGS)


_GLOB = frozenset("*?[{")
_WORDS = re.compile(r"[\s;&|()<>`]+")
_UNSAFE_WORD = re.compile(r"^[/\\]|^[A-Za-z]:|[$~\\{}]|(?:^|/)\.\.(?:/|$)")
_MOVING = re.compile(r"[$`()]|(?:^|[\s;&|'\"\\])(?:-C|--directory\b|(?i:cd|pushd|popd|exec)\b)")
EXPANSION_LIMIT = 10_000


def _moves(line: str) -> bool:
    return any(_MOVING.search(text) for text in lines.spellings(line))


def _private(path: Path, private: Sequence[Path]) -> bool:
    folded = Path(str(path).casefold())
    if ".codex" in folded.parts:
        return True
    return any(folded.is_relative_to(Path(str(d.resolve()).casefold())) for d in private)


# Expanded on disk, each match resolved, so a link or `..` in what the glob
# reaches is followed; capped, as `**` over a cycle need not end.
def _expansion_reaches(root: Path, word: str, private: Sequence[Path]) -> bool:
    matches = glob.iglob(os.path.join(root, word), recursive=True, include_hidden=True)
    for count, match in enumerate(matches, start=1):
        if count > EXPANSION_LIMIT or _private(Path(match).resolve(), private):
            return True
    return False


# Fails closed: a glob passes only when it is relative and plain, the line
# stays in the root, and its expansion now reaches nothing private.
def glob_reaches(line: str, root: Path, private: Sequence[Path]) -> bool:
    """Whether a glob in the line could reach a private directory: any glob
    that is not plain and relative in a line that stays in the root, or one
    whose expansion now holds a private path."""
    globs = {w for text in lines.spellings(line) for w in _WORDS.split(text) if _GLOB & set(w)}
    if not globs:
        return False
    if _moves(line) or any(_UNSAFE_WORD.search(word) for word in globs):
        return True
    return any(_expansion_reaches(root, word, private) for word in globs)


# Walked as a recursive search reads the tree, hidden names and links
# included, so a private directory linked in, or any `.codex`, is found.
def search_reaches(path: Path, private: Sequence[Path]) -> bool:
    """Whether a recursive search from the resolved `path` could read a
    private directory: one at, inside or below it, or reached through it."""
    folded = Path(str(path).casefold())
    if any(Path(str(d.resolve()).casefold()).is_relative_to(folded) for d in private):
        return True
    tree = Path(glob.escape(str(path)))
    return _private(path, private) or _expansion_reaches(tree, "**", private)


def _ps_environment(args: list[str]) -> bool:
    # BSD-style `e` shows each process's environment; `-e` only selects all.
    return any(arg == "-E" or (not arg.startswith("-") and "e" in arg) for arg in args)


def prints_environment(line: str) -> bool:
    """Whether the line could print the environment, the password with it."""
    if any(_ENVIRONMENT_TEXT.search(text.casefold()) for text in lines.spellings(line)):
        return True
    for program, args in lines.programs(line):
        if program in _ENVIRONMENT_PROGRAMS:
            return True
        if program == "ps" and _ps_environment(args):
            return True
    return any("env" in found for found in lines.bare_prefixes(line))


# The shell glob rule's test, in every position: braces, a variable, `~`, a
# backslash, a drive or an absolute start, or a `..` anywhere fails closed.
def pattern_reaches(pattern: str, base: Path, private: Sequence[Path]) -> bool:
    """Whether a search tool's glob, matched under the resolved `base`, could
    leave it or reach a private directory once expanded."""
    if _UNSAFE_WORD.search(pattern):
        return True
    return _expansion_reaches(Path(glob.escape(str(base))), pattern, private)
