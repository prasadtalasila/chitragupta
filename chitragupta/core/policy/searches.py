"""What a recursive search or a glob reaches, on every harness: a line's, or a search tool's."""

import glob
import os
import re
from collections.abc import Sequence
from pathlib import Path

from chitragupta.core.policy import homes, lines, private, walks
from chitragupta.core.policy.moves import may_move

_GLOB = frozenset("*?[{")
_PATH_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
_WORDS = re.compile(r"[\s;&|()<>`]+")
_UNSAFE_WORD = re.compile(r"^[/\\]|^[A-Za-z]:|[$~\\{}]|(?:^|/)\.\.(?:/|$)")
EXPANSION_LIMIT = walks.LIMIT
_GREPS = frozenset({"grep", "egrep", "fgrep"})
_PATTERNED = _GREPS | {"rg", "rgrep", "ag", "ack", "fd", "fdfind"}
_WALKERS = frozenset({"find", "tree", "du"})


def recursive(program: str, args: list[str]) -> bool:
    if program in _GREPS:
        return lines.searches((program, *args))
    if program == "ls":
        return any(re.fullmatch(r"-[A-Za-z]*R[A-Za-z]*|--recursive", a) for a in args)
    if program == "git":
        return any((_PATTERNED | _WALKERS).intersection(lines.names(a)) for a in args)
    return program in _PATTERNED or program in _WALKERS


def searches(line: str) -> bool:
    return any(recursive(program, args) for program, args in lines.programs(line))


# Every word that is not an option may be where it searches, and whatever
# the options, the cwd may be searched too: which word is the pattern, and
# whether any word is a path, depends on options the rule does not parse.
def _starts(program: str, args: list[str]) -> list[str]:
    words = [a for a in args if not a.startswith("-")]
    return words if words and program == "ls" else [*words, "."]


def _search_start_reaches(start: str, layout, hidden) -> bool:
    if homes.unexpanded(start, layout.home):
        return True
    try:
        resolved = (layout.base / homes.expanded(start, layout.home)).resolve()
    except (OSError, ValueError):
        return True
    return search_reaches(resolved, hidden)


def line_reaches(line: str, layout) -> bool:
    hidden = private.owned(layout)
    for program, args in lines.programs(line):
        if not recursive(program, args):
            continue
        if any(_search_start_reaches(s, layout, hidden) for s in _starts(program, args)):
            return True
    return False


def _search_names(word: str) -> set[str]:
    return {name.partition(".")[0] for name in lines.names(word.lstrip("!'\"\\"))}


# Fails closed: a search program named anywhere, behind a runner the policy cannot read or in a
# quoted string, searches from every word after it and from the cwd, and one named more often than
# a program the line runs is refused wherever it would start.
def unplaced_search(line: str, layout) -> bool:
    hidden = private.owned(layout)
    placed = sum(recursive(program, args) for program, args in lines.programs(line))
    for text in lines.spellings(line):
        words = [word for word in _PATH_WORDS.split(text) if word]
        named = 0
        for at, word in enumerate(words):
            args = words[at + 1 :]
            found = [p for p in _search_names(word) if recursive(p, args)]
            named += bool(found)
            for program in found:
                if any(_search_start_reaches(s, layout, hidden) for s in _starts(program, args)):
                    return True
        if named > placed:
            return True
    return False


def _private(path: Path, hidden: Sequence[Path], secret: bool = False) -> bool:
    folded = Path(str(path).casefold())
    if ".codex" in folded.parts or (secret and private.secret_part(folded)):
        return True
    return any(folded.is_relative_to(Path(str(d.resolve()).casefold())) for d in hidden)


# Expanded on disk, each match resolved, so a link or `..` in what the glob
# reaches is followed; capped, as `**` over a cycle need not end.
# With `secret`, a `.env` file or `.git` entry is refused as a read of it is.
def _expansion_reaches(root: Path, word: str, hidden: Sequence[Path], secret=False) -> bool:
    matches = glob.iglob(os.path.join(root, word), recursive=True, include_hidden=True)
    for count, match in enumerate(matches, start=1):
        if count > EXPANSION_LIMIT or _private(Path(match).resolve(), hidden, secret):
            return True
    return False


# Fails closed: a glob passes only when it is relative and plain, the line
# stays in the root, and its expansion now reaches nothing private.
def glob_word(line: str, root: Path, private: Sequence[Path]) -> str | None:
    globs = dict.fromkeys(
        w for text in lines.spellings(line) for w in _WORDS.split(text) if _GLOB & set(w)
    )
    unsafe = next((word for word in globs if _UNSAFE_WORD.search(word)), None)
    if unsafe is not None or not globs:
        return unsafe
    if may_move(line):
        return next(iter(globs))
    return next((word for word in globs if _expansion_reaches(root, word, private)), None)


# Walked as a recursive search reads the tree, hidden names and links
# included, so a private directory linked in, or any `.codex`, is found.
def search_reaches(path: Path, hidden: Sequence[Path], secret: bool = False) -> bool:
    """At, below or through `path`; with `secret`, a `.env` file or `.git` entry counts too."""
    folded = Path(str(path).casefold())
    if any(Path(str(d.resolve()).casefold()).is_relative_to(folded) for d in hidden):
        return True
    return _private(path, hidden) or walks.reaches(path, hidden, secret)


# The shell glob rule's test, in every position: braces, a variable, `~`, a
# backslash, a drive or an absolute start, or a `..` anywhere fails closed.
def pattern_reaches(pattern: str, base: Path, private: Sequence[Path]) -> bool:
    if _UNSAFE_WORD.search(pattern):
        return True
    return _expansion_reaches(Path(glob.escape(str(base))), pattern, private, secret=True)
