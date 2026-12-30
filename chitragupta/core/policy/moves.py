"""Whether a line changes directory. Four rules ask, three here and one in `terminal_paths.py`, and
each for its own reason: made alike, some line a rule refuses today would pass.
"""

import re
from pathlib import Path

from chitragupta.core.policy import lines
from chitragupta.core.policy.line_reader import OPENS_GLOB, PATH_WORDS, read

_SUBSHELL = re.compile(r"`|\$\(|(?:^|[\s;&|])\(")
_DIRECTORY_FLAG = re.compile(
    r"\b(?:env|git|make|tar)\b[^;&|]*?\s(?:-[A-Za-z]*[CD]|--directory(?:[\s=]|$))"
)
# Not `lines._PREFIXES`: `time -p` changes no directory, and `exec` is a move by itself.
_WRAPPERS = frozenset(
    {"env", "sudo", "doas", "nice", "timeout", "nohup", "stdbuf", "xargs", "busybox"}
    | {"command", "builtin"}
)
_MOVE_SHORT = re.compile(r"-[a-z]*[cd].*", re.IGNORECASE)
_DURATION = re.compile(r"[0-9.]+[smhd]?")
_MOVING = re.compile(
    r"[$`()]|(?:^|[\s;&|'\"\\])(?:-[A-Za-z]*[CD]|--directory\b|(?i:cd|pushd|popd|exec)\b)"
)


def _inside(word: str, root: Path, base: Path) -> bool:
    if word in ("", "-") or (OPENS_GLOB | {"$", "`"}) & set(word) or word.startswith("~"):
        return False
    try:
        return (base / word).resolve().is_relative_to(root.resolve())
    except (OSError, ValueError):
        return False


# Whether the line may leave the project: a plain `cd` inside it does not. Where it moves to,
# when no program or word says, is not known.
def leaves_project(line: str, root: Path, base: Path) -> bool:
    if lines.plain(line) is None and _SUBSHELL.search(line):
        return True
    if _DIRECTORY_FLAG.search(line) or any(".." in re.split(r"[/\\]", t) for t in line.split()):
        return True
    for program, args in read(line).programs:
        if program in ("popd", "exec"):
            return True
        targets = [a for a in args if a == "-" or not a.startswith("-")]
        if program in ("cd", "pushd") and not (targets and _inside(targets[0], root, base)):
            return True
    return False


def _move_option(word: str) -> bool:
    folded = word.casefold()
    long = any(lines.abbreviates(folded, option) for option in ("--chdir", "--directory"))
    return long or bool(_MOVE_SHORT.fullmatch(word))


# Any option to a program that runs another may change its directory.
def wrapper_option(words: list[str]) -> bool:
    wrapped = False
    for word in words:
        if _WRAPPERS.intersection(lines.names(word)):
            wrapped = True
        elif wrapped and word.startswith("-"):
            return True
        elif not (lines.ASSIGNMENT.match(word) or _DURATION.fullmatch(word)):
            return False
    return False


# Any move at all, since a search starts where the line moved to. A subshell is a move
# `leaves_project` already reads.
def moves_a_search(line: str) -> bool:
    if any(p in ("cd", "pushd", "popd", "exec") for p, _ in read(line).programs):
        return True
    for text in read(line).spellings:
        commands = [part.split() for part in lines.SEPARATOR.split(text)]
        if any(_move_option(word) for words in commands for word in words):
            return True
        if any(wrapper_option(words) for words in commands):
            return True
    return False


def _long_move(word: str) -> bool:
    folded = word.lstrip("'\"\\").casefold()
    return any(lines.abbreviates(folded, option) for option in ("--chdir", "--directory"))


# Could any word be a move? The widest of the four, for the globs, whose expansion is read from
# where the line starts. `-D` is sudo's, `--chdir` env's and sudo's, either one attached or
# abbreviated.
def may_move(line: str) -> bool:
    found = read(line)
    return any(map(_MOVING.search, found.spellings)) or any(
        map(_long_move, found.words(PATH_WORDS))
    )
