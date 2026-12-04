"""One answer for a terminal harness's call: Claude Code, Codex or OpenCode,
from `decide_all`, or only its *deny* inside a webapp session."""

import os
import re
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import cards, decide, lines, rows, scope
from chitragupta.core.policy.actions import Action, Command, Decision, Layout
from chitragupta.core.policy.several import decide_all

WEBAPP_DIR_PREFIX = "chitragupta-webapp-"
_SCOPE_FILE = re.compile(r"scope-[0-9a-f]{16}")
_SIGN_OFFS = tuple(tuple(row.verb.split()) for row in rows.ROWS if row.sign_off)
_DENIED = (
    tuple((verb,) for verb in sorted(decide.DENIED_VERBS))
    + tuple(sorted(decide.DENIED_PAIRS))
    + tuple(sorted(decide.DENIED_LEAVES))
)
_GLOB = frozenset("*?[")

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


def _heads(part: str) -> list[tuple[str, ...]]:
    return [
        tuple(word.lower() for word in words if not word.startswith("-"))
        for words in lines.invocations(part)
    ]


def _proper_prefix(cut: tuple[str, ...], verbs: tuple[tuple[str, ...], ...]) -> bool:
    return any(len(cut) < len(verb) and verb[: len(cut)] == cut for verb in verbs)


# On a line that is not plain, a head that stops short of a sign-off or an
# always-denied verb, or holds a glob, may become one when the shell runs it
# (`xargs`, `si?n`), so Codex and OpenCode, which do not ask, refuse it.
def _refusal(part: str, plain: bool) -> str | None:
    for head in _heads(part):
        if any(head[: len(verb)] == verb for verb in _SIGN_OFFS):
            return "sign_off"
        if plain:
            continue
        cut = head[: next((at for at, word in enumerate(head) if _GLOB & set(word)), len(head))]
        if _proper_prefix(cut, _SIGN_OFFS):
            return "sign_off"
        if _proper_prefix(cut, _DENIED):
            return "always_denied"
    return None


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


def _refused(actions: Sequence[Action]) -> Answer | None:
    for action in actions:
        if not isinstance(action, Command):
            continue
        plain = lines.plain(action.line) is not None
        for part in _commands(action.line):
            found = _refusal(part, plain)
            if found == "sign_off":
                return Answer("deny", f"Sign-offs are yours to run: `{part.strip()}`")
            if found == "always_denied":
                return Answer("deny", cards.MESSAGES["always_denied"])
    return None


def _scope_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _terminal(actions: Sequence[Action], harness: Harness, decided: Decision) -> Answer:
    if harness == "claude":
        if decided.verdict == "ask":
            return Answer("ask", decided.card or "")
        return Answer("allow", "")
    return _refused(actions) or Answer("pass", "")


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
    return _terminal(actions, harness, decided)
