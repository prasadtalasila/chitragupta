"""One answer for a terminal harness's call, from `decide_all`, or only its *deny* inside a webapp
session.
"""

import fnmatch
import os
import re
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import line_reader, lines, reads, rows, scope, terminal_paths, walks
from chitragupta.core.policy.actions import Action, Command, Decision, Layout, Tool, WriteFile
from chitragupta.core.policy.several import advised, decide_all, straightened

WEBAPP_DIR_PREFIX = "chitragupta-webapp-"
# Claude Code shows the question to the person itself; the webapp has no
# view of it, so there it asks as any unknown tool does.
QUESTION = Tool("AskUserQuestion")
_SCOPE_FILE = re.compile(r"scope-[0-9a-f]{16}")
_SIGN_OFFS = tuple(row.verb.split(" ", 1)[1] for row in rows.ROWS if row.sign_off)
_UNQUOTED = str.maketrans("", "", "'\"\\")
_QUOTES = str.maketrans("", "", "'\"")
_EXPANDS = frozenset("*?[]{}$`~")
_EXPANSION = re.compile(r"\$\{[^}]*\}?|\$\w*|`[^`]*`?|\{[^}]*\}?|~")
_NAMES = ("chitragupta", "cg")
GIT_WRITE = (
    "Refused: git runs programs that its config names (a `.git` directory, "
    "`.gitattributes`, `.gitmodules`, `.gitconfig` or the person's git config), "
    "so the agent may not write them under this harness."
)
CANNOT_ASK = "Chitragupta commands this harness cannot ask about are yours to run: "

Harness = Literal["claude", "codex", "opencode"]


@dataclass(frozen=True)
class Answer:
    verdict: Literal["allow", "deny", "ask", "pass"]
    message: str
    reason: str | None = field(default=None, compare=False)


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


def _normalised(line: str) -> str:
    return line_reader.joined(line).translate(_UNQUOTED).lower()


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
    words = line_reader.WHOLE_WORDS.split(normalised)
    programs = {_program(word) for word in line_reader.WHOLE_WORDS.split(line_reader.joined(line))}
    return (
        "chitragupt" in normalised
        or "cg" in words
        or "cg" in programs
        or any(program.startswith("chitragupta") for program in programs)
        or bool(lines.invocations(line))
        or any(_EXPANDS & set(word) and _expands_to_chitragupta(word) for word in words)
    )


def _listed(line: str) -> bool:
    words = lines.command(line)
    entry = None if words is None else lines.entry(words)
    if entry is None:
        return False
    found = rows.rows_of(rows.ENTRIES[entry])
    return not any(row.sign_off or row.always_denied for row in found)


def _signs_off(text: str) -> bool:
    collapsed = " ".join(_normalised(text).split())
    return any(verb in collapsed for verb in _SIGN_OFFS)


# For the text of a refusal, never for a verdict. Cut only between commands: never inside quotes, a
# subshell, a backtick or a redirect such as `2>&1`, so the quoted part is as the agent wrote it.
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
    for action in actions:
        if isinstance(action, WriteFile) and terminal_paths.git_config(
            reads.resolved(layout, action.path), layout
        ):
            return Answer("deny", GIT_WRITE)
    if decided.verdict == "ask":
        for action in actions:
            if not isinstance(action, Command):
                continue
            refused = _refused(action.line)
            if refused is not None:
                return refused
            refused_path = terminal_paths.refusal(action.line, layout)
            if refused_path is not None:
                return Answer("deny", refused_path)
    return Answer("pass", "")


# Codex and OpenCode may run a line in PowerShell, and the policy is not told which shell: a line
# with a curly quote is always answered for both readings, and a refusal of either stands.
def answer(
    actions: Sequence[Action], harness: Harness, environ: Mapping[str, str], layout: Layout
) -> Answer:
    with walks.remembered():
        found = _answer(actions, harness, environ, layout)
        straight = None if harness == "claude" else straightened(actions)
        if straight is None or found.verdict == "deny":
            return found
        again = _answer(straight, harness, environ, layout)
        return found if again.verdict != "deny" else replace(again, message=advised(again.message))


def _answer(
    actions: Sequence[Action], harness: Harness, environ: Mapping[str, str], layout: Layout
) -> Answer:
    # In a webapp session only a deny: its own channel asks and takes sign-offs.
    file = in_webapp(environ)
    if file is None and harness == "claude" and list(actions) == [QUESTION]:
        return Answer("allow", "", reason="known_tool")
    current = scope.TERMINAL if file is None else scope.parse(_scope_text(file), file)
    decided = decide_all(actions, current, layout)
    if decided.verdict == "deny":
        found = Answer("deny", decided.message or "")
    elif file is not None:
        found = Answer("pass", "")
    else:
        found = _terminal(actions, harness, decided, layout)
    return replace(found, reason=decided.reason)
