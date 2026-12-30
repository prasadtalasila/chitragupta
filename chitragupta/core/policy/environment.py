"""The lines that could print the environment, which holds the secrets of every harness."""

import re
from collections.abc import Sequence

from chitragupta.core.policy import lines, spelling
from chitragupta.core.policy.line_reader import read

_ENVIRONMENT_PROGRAMS = frozenset(
    {"printenv", "set", "export", "declare", "typeset", "readonly", "compgen"}
)
_ENVIRONMENT_TEXT = re.compile(
    r"environb?(?![a-z0-9])|process\.env\b|%env\b|\benv:|\bgetenv\b|getenvironmentvariable"
    r"|(?:^|[\s'\"=:])/proc/"
)


def _ps_environment(args: Sequence[str]) -> bool:
    # BSD-style `e` shows each process's environment; `-e` only selects all.
    return any(arg == "-E" or (not arg.startswith("-") and "e" in arg) for arg in args)


def prints_environment(line: str) -> bool:
    if any(_ENVIRONMENT_TEXT.search(text.casefold()) for text in read(line).spellings):
        return True
    placed = spelling.programs_line(line)
    for program, args in read(placed).programs:
        if program in _ENVIRONMENT_PROGRAMS:
            return True
        if program == "ps" and _ps_environment(args):
            return True
    return any("env" in found for found in lines.bare_prefixes(placed))
