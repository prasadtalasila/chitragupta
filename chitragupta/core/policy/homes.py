"""What `decide` keeps from the agent on every harness: the variables that
name the scope file and the Codex home, the person's whole Codex home, and
the root's instruction files, which every later session loads."""

import fnmatch
import os
import re
import shlex
from collections.abc import Sequence
from itertools import takewhile
from pathlib import Path

from chitragupta.core.policy import lines

CODEX_VARIABLE = "CODEX_HOME"
INSTRUCTIONS = ("AGENTS.md", "CLAUDE.md")

_HOME_PREFIX = re.compile(r"^(?:~|\$HOME|\$\{HOME\})(?=[/\\]|$)")
_WORDS = re.compile(r"[\s;&|()<>`]+")
_GLOB = frozenset("*?[{")
_BRACES = re.compile(r"\{[^}]*\}")
_EXPANSION = re.compile(r"[$`{~]")
_SEGMENTS = re.compile(r"[\s/\\'\"=;&|()<>`:$]+")


def names_variable(line: str, variable: str) -> bool:
    """Whether the line names `variable` other than in a leading assignment."""
    folded = variable.casefold()
    named = max(text.casefold().count(folded) for text in lines.spellings(line))
    if not named:
        return False
    try:
        words = shlex.split(line)
    except ValueError:
        return True
    leading = takewhile(lines.ASSIGNMENT.match, words)
    assigned = sum(word.casefold().startswith(folded + "=") for word in leading)
    return named > assigned


def names_codex_variable(line: str) -> bool:
    """Whether the line names `CODEX_HOME` in any spelling, assignments included."""
    return any(CODEX_VARIABLE.casefold() in text.casefold() for text in lines.spellings(line))


# Wherever the line runs from (a `cd`, `env -C`, `git -C`, a subshell), any
# path segment that is, or could glob to, `.codex` may reach a Codex home.
def codex_segment(line: str) -> str | None:
    """`.codex` when a path segment of the line is `.codex`, in any case; else
    the first glob that could match it and is more than wildcards; else None."""
    found = None
    for text in lines.spellings(line):
        for segment in _SEGMENTS.split(text.casefold()):
            if segment == ".codex":
                return segment
            # A bare `*` stays: only a shell with dot-globbing on reaches `.codex`.
            if (
                found is None
                and _GLOB & set(segment)
                and (segment[:1] in ".{[" or any(map(str.isalpha, segment)))
            ):
                if fnmatch.fnmatchcase(".codex", _BRACES.sub("*", segment)):
                    found = segment
    return found


def names_codex_segment(line: str) -> bool:
    return codex_segment(line) is not None


def expanded(path: str, home: Path | None) -> str:
    """`path` with a leading `~`, `$HOME` or `${HOME}` replaced by `home`."""
    if home is None:
        return path
    return _HOME_PREFIX.sub(lambda _: str(home), path, count=1)


def unexpanded(path: str, home: Path | None) -> bool:
    """Whether `path` still holds an expansion the shell would make, a `$`,
    backtick, brace or `~`, once a leading home is replaced."""
    rest = _HOME_PREFIX.sub("", path, count=1) if home is not None else path
    return bool(_EXPANSION.search(rest))


# Folded and resolved: `..`, a link and another case reach the same files.
def in_codex_dirs(path: Path, dirs: Sequence[Path]) -> bool:
    folded = Path(str(path).casefold())
    return any(folded.is_relative_to(Path(str(d.resolve()).casefold())) for d in dirs)


def _parts(path: str) -> list[str]:
    return [part for part in re.split(r"[/\\]+", os.path.normpath(path).casefold()) if part]


def _glob_reaches(pattern: str, dirs: Sequence[Path]) -> bool:
    wanted = _parts(_BRACES.sub("*", pattern))
    for directory in dirs:
        parts = _parts(str(directory.resolve()))
        for at, part in enumerate(parts):
            if at >= len(wanted):
                break
            if wanted[at] == "**":
                return True
            if not fnmatch.fnmatchcase(part, wanted[at]):
                break
        else:
            return True
    return False


def _word_reaches(word: str, root: Path, home: Path | None, dirs: Sequence[Path]) -> bool:
    path = os.path.join(root, expanded(word, home))
    if _GLOB & set(word):
        return _glob_reaches(path, dirs)
    try:
        return in_codex_dirs(Path(path).resolve(), dirs)
    except (OSError, ValueError):
        return True


def names_codex_dirs(line: str, root: Path, home: Path | None, dirs: Sequence[Path]) -> bool:
    """Whether a word of the line names, or could glob, a path in the Codex home."""
    for text in lines.spellings(line):
        for word in filter(None, _WORDS.split(text)):
            if any(_word_reaches(w, root, home, dirs) for w in (word, word.split("=", 1)[-1])):
                return True
    return False


def root_instructions(path: Path, root: Path) -> bool:
    """Whether a resolved path is the root's `AGENTS.md` or `CLAUDE.md`."""
    folded = str(path).casefold()
    return any(folded == str((root / name).resolve()).casefold() for name in INSTRUCTIONS)
