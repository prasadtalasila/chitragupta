"""What `decide` keeps from the agent for OpenCode: the server's password,
which answers the server's permission requests, the lines that could print
it with the rest of the environment, and the project's root config files,
which the next `opencode serve` loads."""

import fnmatch
import glob
import os
import re
from collections.abc import Sequence
from pathlib import Path

from chitragupta.core.policy import homes, lines, private

PASSWORD = "OPENCODE_SERVER_PASSWORD"
ROOT_CONFIGS = ("opencode.json", "opencode.jsonc")

_ENVIRONMENT_PROGRAMS = frozenset(
    {"printenv", "set", "export", "declare", "typeset", "readonly", "compgen"}
)
_ENVIRONMENT_TEXT = re.compile(
    r"environb?(?![a-z0-9])|process\.env\b|%env\b|\benv:|\bgetenv\b|getenvironmentvariable"
    r"|(?:^|[\s'\"=:])/proc/"
)


_XDG_VARIABLES = ("xdg_data_home", "xdg_config_home")
_PATH_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")


def _opencode_segment(word: str) -> bool:
    parts = [part for part in re.split(r"[/\\]+", word) if part]
    if len(parts) < 2 and not re.search(r"[/\\]", word):
        return False
    for part in parts:
        if part == "opencode":
            return True
        if _GLOB & set(part) and any(map(str.isalpha, part)):
            if fnmatch.fnmatchcase("opencode", re.sub(r"\{[^}]*\}", "*", part)):
                return True
    return False


# Fails closed, as the `.codex` segment rule does: a path segment that is, or
# could glob to, `opencode`, or an XDG variable.
def names_person_dirs(line: str, layout) -> bool:
    """Whether the line could reach the person's OpenCode data or config."""
    if not layout.opencode_dirs:
        return False
    for text in lines.spellings(line):
        folded = text.casefold()
        if any(name in folded for name in _XDG_VARIABLES):
            return True
        if any(_opencode_segment(word) for word in _PATH_WORDS.split(folded)):
            return True
    return False


_FIXED_NAMES = frozenset({"opencode", ".codex", "chitragupta-webapp"})
_SUBSHELL = re.compile(r"`|\$\(|(?:^|[\s;&|])\(")
_DIRECTORY_FLAG = re.compile(
    r"\b(?:env|git|make|tar)\b[^;&|]*?\s(?:-[A-Za-z]*[CD]|--directory(?:[\s=]|$))"
)
_GREPS = frozenset({"grep", "egrep", "fgrep"})
_PATTERNED = _GREPS | {"rg", "rgrep", "ag", "ack", "fd", "fdfind"}
_WALKERS = frozenset({"find", "tree", "du"})
_WRAPPERS = frozenset(
    {"env", "sudo", "doas", "nice", "timeout", "nohup", "stdbuf", "xargs", "busybox"}
    | {"command", "builtin"}
)
_MOVE_SHORT = re.compile(r"-[a-z]*[cd].*", re.IGNORECASE)
_DURATION = re.compile(r"[0-9.]+[smhd]?")


def _private_names(layout) -> set[str]:
    return _FIXED_NAMES | {d.name.casefold() for d in private.owned(layout)}


def _inside(word: str, root: Path, base: Path) -> bool:
    if word in ("", "-") or (_GLOB | {"$", "`"}) & set(word) or word.startswith("~"):
        return False
    try:
        return (base / word).resolve().is_relative_to(root.resolve())
    except (OSError, ValueError):
        return False


# Where the line moves to, when no program or word says, is not known.
def _moved_away(line: str, root: Path, base: Path) -> bool:
    if lines.plain(line) is None and _SUBSHELL.search(line):
        return True
    if _DIRECTORY_FLAG.search(line) or any(".." in re.split(r"[/\\]", t) for t in line.split()):
        return True
    for program, args in lines.programs(line):
        if program in ("popd", "exec"):
            return True
        targets = [a for a in args if a == "-" or not a.startswith("-")]
        if program in ("cd", "pushd") and not (targets and _inside(targets[0], root, base)):
            return True
    return False


def _names_relative(line: str, names: set[str]) -> str | None:
    found = None
    for text in lines.spellings(line):
        for word in filter(None, _PATH_WORDS.split(text.casefold())):
            if word in names:
                return "scope_file"
            if re.search(r"[/\\]", word) and not re.match(r"^(?:[/\\~$]|[a-z]:)", word):
                found = "moved"
    return found


def recursive(program: str, args: list[str]) -> bool:
    if program in _GREPS:
        return lines.searches((program, *args))
    if program == "ls":
        return any(re.fullmatch(r"-[A-Za-z]*R[A-Za-z]*|--recursive", a) for a in args)
    if program == "git":
        return any((_PATTERNED | _WALKERS).intersection(lines.names(a)) for a in args)
    return program in _PATTERNED or program in _WALKERS


def searches(line: str) -> bool:
    """Whether a program of the line is a recursive search."""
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


def _searches_reach(line: str, layout) -> bool:
    hidden = private.owned(layout)
    for program, args in lines.programs(line):
        if not recursive(program, args):
            continue
        if any(_search_start_reaches(s, layout, hidden) for s in _starts(program, args)):
            return True
    return False


def _search_names(word: str) -> set[str]:
    return {name.partition(".")[0] for name in lines.names(word.lstrip("!'\"\\"))}


# The owner's rules (2026-12-03), failing closed: a search program named
# anywhere, behind a runner the policy cannot read or in a quoted string,
# searches from every word after it and from the cwd, and one named more
# often than a program the line runs is refused wherever it would start.
def unplaced_search(line: str, layout) -> bool:
    """Whether a word anywhere in the line names a recursive search that is
    not a program the line runs, or that could reach a private directory."""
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


def _move_option(word: str) -> bool:
    folded = word.casefold()
    long = any(lines.abbreviates(folded, option) for option in ("--chdir", "--directory"))
    return long or bool(_MOVE_SHORT.fullmatch(word))


# Any option to a program that runs another may change its directory.
def _wrapper_option(words: list[str]) -> bool:
    wrapped = False
    for word in words:
        if _WRAPPERS.intersection(lines.names(word)):
            wrapped = True
        elif wrapped and word.startswith("-"):
            return True
        elif not (lines.ASSIGNMENT.match(word) or _DURATION.fullmatch(word)):
            return False
    return False


# A subshell is a move `_moved_away` already reads.
def _changes_directory(line: str) -> bool:
    if any(p in ("cd", "pushd", "popd", "exec") for p, _ in lines.programs(line)):
        return True
    for text in lines.spellings(line):
        commands = [part.split() for part in lines.SEPARATOR.split(text)]
        if any(_move_option(word) for words in commands for word in words):
            return True
        if any(_wrapper_option(words) for words in commands):
            return True
    return False


# A search starts where the line moved to, which the rule does not track.
def _moves_or_searches(line: str, layout) -> str | None:
    moved = _moves(line) and _moved_away(line, layout.root, layout.base)
    named = _names_relative(line, _private_names(layout)) if moved else None
    if named is not None:
        return named
    if any(recursive(program, args) for program, args in lines.programs(line)):
        if moved or _changes_directory(line):
            return "moved"
    return "scope_file" if _searches_reach(line, layout) else None


def secrets_reason(line: str, layout) -> str | None:
    """Why the line could name the server's password or reach a Codex home of
    the person's or their OpenCode directories: `moved` when it changes
    directory and then searches or names a relative path, `scope_file`
    otherwise; None when it cannot."""
    if names_password(line) or names_person_dirs(line, layout):
        return "scope_file"
    found = _moves_or_searches(line, layout)
    if found is not None:
        return found
    dirs = private.person(layout)
    if dirs and homes.names_codex_dirs(line, layout.base, layout.home, dirs):
        return "scope_file"
    return None


def names_secrets(line: str, layout) -> bool:
    return secrets_reason(line, layout) is not None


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
_MOVING = re.compile(
    r"[$`()]|(?:^|[\s;&|'\"\\])(?:-[A-Za-z]*[CD]|--directory\b|(?i:cd|pushd|popd|exec)\b)"
)
EXPANSION_LIMIT = 10_000


def _long_move(word: str) -> bool:
    folded = word.lstrip("'\"\\").casefold()
    return any(lines.abbreviates(folded, option) for option in ("--chdir", "--directory"))


# `-D` is sudo's, `--chdir` env's and sudo's, either one attached or abbreviated.
def _moves(line: str) -> bool:
    for text in lines.spellings(line):
        if _MOVING.search(text) or any(_long_move(w) for w in _PATH_WORDS.split(text)):
            return True
    return False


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
def glob_word(line: str, root: Path, private: Sequence[Path]) -> str | None:
    """The first glob in the line that could reach a private directory: any
    glob that is not plain and relative in a line that stays in the root, or
    one whose expansion now holds a private path."""
    globs = dict.fromkeys(
        w for text in lines.spellings(line) for w in _WORDS.split(text) if _GLOB & set(w)
    )
    if not globs:
        return None
    unsafe = [word for word in globs if _UNSAFE_WORD.search(word)]
    if unsafe:
        return unsafe[0]
    if _moves(line):
        return next(iter(globs))
    return next((word for word in globs if _expansion_reaches(root, word, private)), None)


def glob_reaches(line: str, root: Path, private: Sequence[Path]) -> bool:
    return glob_word(line, root, private) is not None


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
