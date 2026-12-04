"""The terminal line rule for Codex and OpenCode, which cannot ask: a line
`decide` asks about is refused when a word may reach a protected path, a
directory holding one, or when the line moves where the rule cannot follow."""

import fnmatch
import glob
import os
import re
from pathlib import Path

from chitragupta.core.policy import decide, homes, lines, opencode, terminal_git
from chitragupta.core.policy.actions import Layout

PROTECTED = "Refused: this line names a protected path ({}), which this harness cannot ask about."
UNPLACED = (
    "Refused: this line changes directory in a way the policy cannot follow, which this "
    "harness cannot ask about: `{}`"
)
EXPANSION_LIMIT = 1_000
_WORDS = re.compile(r"[\s;&|()<>]+")
_UNQUOTED = str.maketrans("", "", "'\"\\")
_PATTERN = frozenset("*?[]")
_GLOB_LETTERS = str.maketrans("*?[]", "xxxx")
_UNSURE = frozenset("{}$`")
_MOVERS = frozenset({"cd", "pushd", "popd", "chdir"})
_SHORT_MOVE = re.compile(r"-[A-Za-z]*C")
_GIT_FILES = (".gitattributes", ".gitmodules", ".gitconfig")
_LEDGER_FILES = ("", "-wal", "-shm", "-journal")


def _folded(path: Path | str) -> tuple[str, ...]:
    return Path(str(path).casefold()).parts


# Git runs programs its config and attributes name, so under a harness that
# cannot ask these are not the agent's to write either.
def _person_git(layout: Layout) -> list[Path]:
    found = [Path("/etc/gitconfig")]
    if layout.home is not None:
        found += [layout.home / ".gitconfig", layout.home / ".config" / "git"]
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        found.append(Path(xdg) / "git")
    return [path.resolve() for path in found]


def git_config(path: Path, layout: Layout) -> bool:
    """Whether a resolved path is in any `.git` directory, is a
    `.gitattributes`, `.gitmodules` or `.gitconfig`, or is the person's or
    the system's git config."""
    folded = Path(str(path).casefold())
    if ".git" in folded.parts or folded.name in _GIT_FILES:
        return True
    return any(folded.is_relative_to(str(p).casefold()) for p in _person_git(layout))


def _targets(layout: Layout) -> list[tuple[str, ...]]:
    root = layout.root.resolve()
    ledger = layout.ledger.resolve()
    named = [
        layout.papers.resolve(),
        layout.bib.resolve(),
        *(ledger.with_name(ledger.name + suffix) for suffix in _LEDGER_FILES),
        *(root / home for home in decide.AGENT_HOMES),
        *(root / name for name in homes.INSTRUCTIONS),
        *(root / name for name in opencode.ROOT_CONFIGS),
        root / ".git",
        *_person_git(layout),
    ]
    return [_folded(path) for path in named]


def _words(part: str) -> list[str]:
    return [word for word in _WORDS.split(part.translate(_UNQUOTED)) if word]


def _literal(word: str, layout: Layout) -> bool:
    expanded = homes.expanded(word, layout.home)
    return not (homes.unexpanded(word, layout.home) or (_PATTERN | _UNSURE) & set(expanded))


def _moves(words: list[str]) -> bool:
    if _MOVERS.intersection(words) or opencode._wrapper_option(words):
        return True
    for word in words:
        option = word.casefold().split("=", 1)[0]
        long = any(lines.abbreviates(option, name) for name in ("--chdir", "--directory"))
        if long or _SHORT_MOVE.match(word):
            return True
    return False


# Each command's directory in turn: a plain `cd <literal>` is followed, any
# other move is not, and the line is refused.
def _bases(parts: list[str], layout: Layout) -> tuple[list[Path], set[int], str | None]:
    bases, operands = [layout.base], set()
    for at, part in enumerate(parts):
        words = _words(part)
        placed = (
            len(words) == 2
            and words[0] in ("cd", "pushd")
            and not words[1].startswith("-")
            and _literal(words[1], layout)
        )
        if placed:
            bases.append((bases[-1] / homes.expanded(words[1], layout.home)).resolve())
            operands.add(at)
        elif _moves(words):
            return bases, operands, part.strip()
    return bases, operands, None


def _matches(pattern: tuple[str, ...], target: tuple[str, ...]) -> bool:
    return all(fnmatch.fnmatchcase(name, part) for name, part in zip(target, pattern))


def _reaches(path: Path, layout: Layout, targets: list[tuple[str, ...]]) -> bool:
    folded = _folded(path)
    held = any(target[: len(folded)] == folded for target in targets)
    return held or decide._protected(path, layout) or git_config(path, layout)


def _tokens(pattern: str) -> list[str]:
    return re.findall(r"\[!?\]?[^\]]*\]|.", pattern, re.DOTALL)


# Whether some name the pattern matches ends in `.bib`: its tokens, read
# from the end, can consume the suffix, and what is left matches anything.
def _may_be_bib(pattern: str) -> bool:
    tokens, suffix = _tokens(pattern.casefold()), ".bib"

    def fits(at: int, left: int) -> bool:
        if left == 0:
            return True
        if at < 0:
            return False
        token, char = tokens[at], suffix[left - 1]
        if token == "*":
            return any(fits(at - 1, left - used) for used in range(left + 1))
        return (token == "?" or fnmatch.fnmatchcase(char, token)) and fits(at - 1, left - 1)

    return fits(len(tokens) - 1, len(suffix))


def _glob_reaches(pattern: str, layout: Layout, targets: list[tuple[str, ...]]) -> bool:
    folded = _folded(os.path.normpath(pattern))
    named = _may_be_bib(folded[-1]) or any(fnmatch.fnmatchcase(n, folded[-1]) for n in _GIT_FILES)
    dotted = (part for part in folded if part[:1] in ".?[")
    if named or any(fnmatch.fnmatchcase(".git", part) for part in dotted):
        return True
    if any(_matches(folded, target) for target in targets):
        return True
    found = glob.iglob(pattern, include_hidden=True)
    for count, match in enumerate(found, start=1):
        if count > EXPANSION_LIMIT or _reaches(Path(match).resolve(), layout, targets):
            return True
    return False


def _word_reaches(word: str, base: Path, layout: Layout, targets) -> bool:
    expanded = homes.expanded(word, layout.home)
    if homes.unexpanded(word, layout.home) or _UNSURE & set(expanded):
        return True
    joined = os.path.join(base, expanded)
    if _PATTERN & set(word):
        return _glob_reaches(joined, layout, targets)
    return _reaches(Path(joined).resolve(), layout, targets)


# A plain read on the read list writes nothing, whatever its globs match.
def _read(part: str) -> bool:
    return lines.read_line(part.strip().translate(_GLOB_LETTERS)) is not None


def refusal(line: str, layout: Layout) -> str | None:
    """Why a line `decide` asks about is refused under a harness that cannot
    ask, or None."""
    parts = re.split(r"\|\||&&|[;&|\r\n]", line.replace("\\\r\n", "").replace("\\\n", ""))
    git = terminal_git.refusal(line, [_words(part) for part in parts])
    if git is not None:
        return git
    bases, operands, unplaced = _bases(parts, layout)
    if unplaced is not None:
        return UNPLACED.format(unplaced)
    targets = _targets(layout)
    for at, part in enumerate(parts):
        for word in () if at in operands or _read(part) else _words(part):
            for named in dict.fromkeys((word, word.rsplit("=", 1)[-1])):
                if named and any(_word_reaches(named, b, layout, targets) for b in bases):
                    return PROTECTED.format(named)
    return None
