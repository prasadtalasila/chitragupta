"""One answer for a terminal harness's call: Claude Code, Codex or OpenCode,
from `decide_all`, or only its *deny* inside a webapp session."""

import fnmatch
import os
import re
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import decide, homes, lines, rows, scope
from chitragupta.core.policy.actions import Action, Command, Decision, Layout
from chitragupta.core.policy.several import decide_all

WEBAPP_DIR_PREFIX = "chitragupta-webapp-"
_SCOPE_FILE = re.compile(r"scope-[0-9a-f]{16}")
_SIGN_OFFS = tuple(row.verb.split(" ", 1)[1] for row in rows.ROWS if row.sign_off)
_UNQUOTED = str.maketrans("", "", "'\"\\")
_QUOTES = str.maketrans("", "", "'\"")
_WORDS = re.compile(r"[\s;&|()<>]+")
_GLOB = frozenset("*?[]{}$`~")
_EXPANSION = re.compile(r"\$\{[^}]*\}?|\$\w*|`[^`]*`?|\{[^}]*\}?|~")
_NAMES = ("chitragupta", "cg")
CANNOT_ASK = "Chitragupta commands this harness cannot ask about are yours to run: "
PROTECTED = "Refused: this line names a protected path ({}), which this harness cannot ask about."
_CHANGES_DIR = frozenset({"cd", "pushd"})

Harness = Literal["claude", "codex", "opencode"]


@dataclass(frozen=True)
class Answer:
    verdict: Literal["allow", "deny", "ask", "pass"]
    message: str


def scope_file_name(name: str) -> bool:
    return _SCOPE_FILE.fullmatch(name) is not None


# A variable naming anything but a webapp scope file is treated as absent,
# so a stray `export` does not switch the terminal policy off.
def in_webapp(environ: Mapping[str, str]) -> str | None:
    path = environ.get(scope.VARIABLE)
    if path is None:
        return None
    try:
        regular = stat.S_ISREG(os.stat(path).st_mode)
    except (OSError, ValueError):
        return None
    named = Path(path)
    shaped = scope_file_name(named.name) and named.parent.name.startswith(WEBAPP_DIR_PREFIX)
    return path if regular and shaped else None


def _joined(line: str) -> str:
    return line.replace("\\\r\n", "").replace("\\\n", "")


def _normalised(line: str) -> str:
    return _joined(line).translate(_UNQUOTED).lower()


def _program(word: str) -> str:
    return re.split(r"[/\\]", word.translate(_QUOTES))[-1].lower().removesuffix(".exe")


def _expands_to_chitragupta(word: str) -> bool:
    pattern = _EXPANSION.sub("*", word)
    parts = [pattern, *re.split(r"[./]", pattern)]
    named = [part for part in parts if part.strip("*?")]
    return any(fnmatch.fnmatchcase(name, part) for part in named for name in _NAMES)


# Codex and OpenCode cannot ask: a line that may run chitragupta, however it
# is spelled, passes only as a plain listed command with no sign-off or
# always-denied mode.
def _chitragupta_ish(line: str) -> bool:
    normalised = _normalised(line)
    words = _WORDS.split(normalised)
    programs = {_program(word) for word in _WORDS.split(_joined(line))}
    return (
        "chitragupt" in normalised
        or "cg" in words
        or "cg" in programs
        or any(program.startswith("chitragupta") for program in programs)
        or bool(lines.invocations(line))
        or any(_GLOB & set(word) and _expands_to_chitragupta(word) for word in words)
    )


def _listed(line: str) -> bool:
    words = lines.plain(line)
    entry = None if words is None else lines.entry(words)
    if entry is None:
        return False
    found = rows.rows_of(rows.ENTRIES[entry])
    return not any(row.sign_off or row.always_denied for row in found)


def _signs_off(text: str) -> bool:
    collapsed = " ".join(_normalised(text).split())
    return any(verb in collapsed for verb in _SIGN_OFFS)


# Cut only between commands: never inside quotes, a subshell, a backtick or a
# redirect such as `2>&1`, so the quoted part is as the agent wrote it.
def _commands(line: str) -> list[str]:
    parts, start, quote, depth, at = [], 0, None, 0, 0
    while at < len(line):
        char = line[at]
        if quote == "'":
            quote = None if char == "'" else quote
        elif char == "\\":
            at += 1
        elif quote is not None:
            quote = None if char == quote else quote
        elif char in "'\"`":
            quote = char
        elif char in "()":
            depth += 1 if char == "(" else -1
        elif depth == 0 and _boundary(line, at):
            parts.append(line[start:at])
            start = at + 1
        at += 1
    return [*parts, line[start:]]


def _boundary(line: str, at: int) -> bool:
    char = line[at]
    if char in ";\n\r":
        return True
    redirect = line[at - 1 : at] in ("<", ">") or line[at : at + 2] == "&>"
    return char in "&|" and not redirect


def _refused(line: str) -> Answer | None:
    if not _chitragupta_ish(line) or _listed(line):
        return None
    if _signs_off(line):
        parts = (p.strip() for p in _commands(line) if _signs_off(p))
        quoted = next((p for p in parts if _chitragupta_ish(p)), line.strip())
        return Answer("deny", f"Sign-offs are yours to run: `{quoted}`")
    return Answer("deny", f"{CANNOT_ASK}`{line.strip()}`")


def _word_path(base: Path, word: str, layout: Layout) -> Path:
    return (base / homes.expanded(word, layout.home)).resolve()


# Every directory the line could be in when a word is read: the root and each
# `cd` in turn, so a word is judged wherever it may land.
def _bases(words: list[str], layout: Layout) -> list[Path]:
    bases = [layout.root]
    for before, word in zip(words, words[1:]):
        if before in _CHANGES_DIR and word:
            bases.append(_word_path(bases[-1], word, layout))
    return bases


# A plain read on the read list writes nothing, so it may name one.
def _names_protected(line: str, layout: Layout) -> str | None:
    if lines.read_line(line) is not None:
        return None
    words = _WORDS.split(_joined(line).translate(_UNQUOTED))
    bases = _bases(words, layout)
    for word in words:
        for named in dict.fromkeys((word, word.rsplit("=", 1)[-1])):
            if named and any(
                decide._protected(_word_path(base, named, layout), layout) for base in bases
            ):
                return named
    return None


def _scope_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _terminal(
    actions: Sequence[Action], harness: Harness, decided: Decision, layout: Layout
) -> Answer:
    if harness == "claude":
        if decided.verdict == "ask":
            return Answer("ask", decided.card or "")
        return Answer("allow", "")
    if decided.verdict == "ask":
        for action in actions:
            if not isinstance(action, Command):
                continue
            refused = _refused(action.line)
            if refused is not None:
                return refused
            named = _names_protected(action.line, layout)
            if named is not None:
                return Answer("deny", PROTECTED.format(named))
    return Answer("pass", "")


def answer(
    actions: Sequence[Action], harness: Harness, environ: Mapping[str, str], layout: Layout
) -> Answer:
    # In a webapp session only a deny: its own channel asks and takes sign-offs.
    file = in_webapp(environ)
    current = scope.TERMINAL if file is None else scope.parse(_scope_text(file), file)
    decided = decide_all(actions, current, layout)
    if decided.verdict == "deny":
        return Answer("deny", decided.message or "")
    if file is not None:
        return Answer("pass", "")
    return _terminal(actions, harness, decided, layout)
