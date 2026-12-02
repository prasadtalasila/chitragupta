"""What `decide` keeps from the agent for OpenCode: the server's password,
which answers the server's permission requests, the lines that could print
it with the rest of the environment, and the project's root config files,
which the next `opencode serve` loads."""

import fnmatch
import os
import re
from pathlib import Path

from chitragupta.core.policy import homes, lines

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
_BRACES = re.compile(r"\{[^}]*\}")
_VARIABLE = re.compile(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?")


def _parts(path: str) -> list[str]:
    return [part for part in re.split(r"[/\\]+", os.path.normpath(path).casefold()) if part]


# Whether `wanted`, laid over `target` from `start`, matches every part of
# it: a path in the home, or the home itself.
def _covers(wanted: list[str], target: list[str], start: int) -> bool:
    for offset, pattern in enumerate(wanted):
        at = start + offset
        if pattern == "**" or at >= len(target):
            return True
        if not fnmatch.fnmatchcase(target[at], pattern):
            return False
    return start + len(wanted) >= len(target)


def _anchored(base: Path, pattern: str) -> list[str]:
    parts = re.split(r"[/\\]+", os.path.join(base, pattern))
    at = next((i for i, part in enumerate(parts) if _GLOB & set(part)), len(parts))
    literal = Path(os.sep.join(parts[:at]) or os.sep).resolve()
    return _parts(str(literal)) + _parts("/".join(parts[at:]))


def _glob_reaches(word: str, bases: list[Path], home: Path | None, target: list[str]) -> bool:
    if word.startswith("$") and homes.expanded(word, home) == word:
        wanted = _parts(_VARIABLE.sub("*", _BRACES.sub("*", word)))[1:]
        return any(_covers(wanted, target, start) for start in range(len(target)))
    pattern = _VARIABLE.sub("*", _BRACES.sub("*", homes.expanded(word, home)))
    return any(_covers(_anchored(base, pattern), target, 0) for base in bases)


# Every word of the line may be where it runs (`cd`, `git -C`, `pushd`), so
# a glob is laid over the home from the root and from each.
def names_home_glob(line: str, root: Path, home: Path | None, opencode_home: Path | None) -> bool:
    """Whether a glob in the line could match the OpenCode home or a path in it."""
    if opencode_home is None:
        return False
    target = _parts(str(opencode_home.resolve()))
    for text in lines.spellings(line):
        words = [word.split("=", 1)[-1] for word in _WORDS.split(text) if word]
        globs = [w for w in words if _GLOB & set(w)]
        if not globs:
            continue
        plain = [w for w in words if not (_GLOB & set(w)) and "$" not in w]
        bases = [root.resolve(), *(Path(root, homes.expanded(w, home)).resolve() for w in plain)]
        if any(_glob_reaches(word, bases, home, target) for word in globs):
            return True
    return False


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
