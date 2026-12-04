"""One answer for a terminal harness's call: Claude Code, Codex or OpenCode,
from `decide_all`, or only its *deny* inside a webapp session."""

import os
import re
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import cards, lines, rows, scope
from chitragupta.core.policy.actions import Action, Command, Decision, Layout
from chitragupta.core.policy.several import decide_all

WEBAPP_DIR_PREFIX = "chitragupta-webapp-"
_SCOPE_FILE = re.compile(r"scope-[0-9a-f]{16}")
_SIGN_OFFS = tuple(tuple(row.verb.split()) for row in rows.ROWS if row.sign_off)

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


def _signs_off(part: str) -> bool:
    for words in lines.invocations(part):
        head = tuple(word.lower() for word in words if not word.startswith("-"))
        if any(head[: len(verb)] == verb for verb in _SIGN_OFFS):
            return True
    return False


def _sign_off(actions: Sequence[Action]) -> str | None:
    for action in actions:
        if isinstance(action, Command):
            for part in lines.SEPARATOR.split(action.line):
                if _signs_off(part):
                    return part.strip()
    return None


def _scope_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _terminal(actions: Sequence[Action], harness: Harness, decided: Decision) -> Answer:
    signed = _sign_off(actions)
    if signed is not None:
        if harness == "claude":
            return Answer("ask", decided.card or cards.why("sign_off"))
        return Answer("deny", f"Sign-offs are yours to run: `{signed}`")
    if harness != "claude":
        return Answer("pass", "")
    if decided.verdict == "ask":
        return Answer("ask", decided.card or "")
    return Answer("allow", "")


def answer(
    actions: Sequence[Action], harness: Harness, environ: Mapping[str, str], layout: Layout
) -> Answer:
    """*deny* from `decide_all` everywhere; in a webapp session nothing else,
    since its own channel asks and takes sign-offs."""
    file = in_webapp(environ)
    current = scope.TERMINAL if file is None else scope.parse(_scope_text(file), file)
    decided = decide_all(actions, current, layout)
    if decided.verdict == "deny":
        return Answer("deny", decided.message or "")
    if file is not None:
        return Answer("pass", "")
    return _terminal(actions, harness, decided)
