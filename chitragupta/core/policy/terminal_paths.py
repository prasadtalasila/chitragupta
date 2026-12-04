"""The terminal line rule for Codex and OpenCode, which cannot ask: a line
`decide` asks about is refused when a word may reach a protected path, a
directory holding one, or when the line moves where the rule cannot follow."""

import fnmatch
import glob
import os
import re
from pathlib import Path

from chitragupta.core.policy import decide, homes, lines, opencode
from chitragupta.core.policy.actions import Layout

PROTECTED = "Refused: this line names a protected path ({}), which this harness cannot ask about."
UNPLACED = (
    "Refused: this line changes directory in a way the policy cannot follow, which this "
    "harness cannot ask about: `{}`"
)
GIT_CLEAN = (
    "Refused: `git clean` deletes untracked files, the ledger and drafts among them; "
    "run it yourself."
)
GIT_UNREAD = (
    "Refused: this line runs git with a subcommand the policy cannot read (an alias, "
    "`xargs` or an expansion), which this harness cannot ask about."
)
EXPANSION_LIMIT = 1_000
_GIT_VALUED = frozenset(
    {"-c", "-C", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env"}
)
_WORDS = re.compile(r"[\s;&|()<>]+")
_UNQUOTED = str.maketrans("", "", "'\"\\")
_PATTERN = frozenset("*?[]")
_GLOB_LETTERS = str.maketrans("*?[]", "xxxx")
_UNSURE = frozenset("{}$`")
_MOVERS = frozenset({"cd", "pushd", "popd", "chdir"})
_SHORT_MOVE = re.compile(r"-[A-Za-z]*C")
_LEDGER_FILES = ("", "-wal", "-shm", "-journal")


def _folded(path: Path | str) -> tuple[str, ...]:
    return Path(str(path).casefold()).parts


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
    return held or decide._protected(path, layout)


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
    if _may_be_bib(folded[-1]) or any(_matches(folded, target) for target in targets):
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


def _subcommand(after: list[str]) -> tuple[int, str | None]:
    at = 0
    while at < len(after) and after[at].startswith("-"):
        at += 2 if after[at] in _GIT_VALUED else 1
    return at, after[at] if at < len(after) else None


# Every `git clean` deletes the ignored ledger, drafts and papers, a dry run
# included, since an option's value can look like `-n`. A subcommand the
# line does not spell (an alias, `xargs`, an expansion) is not read.
def _git(words: list[str]) -> str | None:
    for at, word in enumerate(words):
        if "git" not in lines.names(word):
            continue
        before = {name for w in words[:at] for name in lines.names(w)}
        after = words[at + 1 :]
        end, sub = _subcommand(after)
        if "xargs" in before or any("alias." in w.casefold() for w in after):
            return GIT_UNREAD
        if sub is not None and (_PATTERN | _UNSURE) & set(sub):
            return GIT_UNREAD
        if sub == "clean" or "clean" in after[:end]:
            return GIT_CLEAN
    return None


def refusal(line: str, layout: Layout) -> str | None:
    """Why a line `decide` asks about is refused under a harness that cannot
    ask, or None."""
    parts = re.split(r"\|\||&&|[;&|\r\n]", line.replace("\\\r\n", "").replace("\\\n", ""))
    git = next(filter(None, (_git(_words(part)) for part in parts)), None)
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
