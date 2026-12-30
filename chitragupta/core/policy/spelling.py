"""The other spellings `decide` reads a line in."""

import itertools
import re
from collections.abc import Sequence
from pathlib import PurePath

from chitragupta.core.policy import lines
from chitragupta.core.policy.line_reader import read

_HOME = re.compile(r"[A-Za-z0-9._/-]+")


# As `lines` spells a pattern word. Never a leading `-` inside the quotes: the shell strips them,
# and grep would read `'--file=x'` as an option that reads a file.
_PATTERN = (
    r"(?:'(?!-)(?:[^'\"\\`\x00-\x1f\x7f-\U0010ffff]|\\[|().])*'"
    r"|\"(?!-)(?:[^'\"\\`$\x00-\x1f\x7f-\U0010ffff]|\\[|().])*\""
    r"|[A-Za-z0-9_][A-Za-z0-9._]*)"
)
_GREP = rf"grep(?:[ \t]+(?:-[incvwFE]+|-[CABm][ \t]*[0-9]+))*[ \t]+{_PATTERN}"
_PIPED = rf"(?:head|tail)(?:[ \t]+(?:-n[ \t]+[0-9]+|-[0-9]+))?|wc[ \t]+-l|{_GREP}"

# One trailer only, after the line it reads: what it adds reads the same
# output again and runs nothing else.
_TRAILER = re.compile(
    rf"(?P<line>.*?)(?P<redirect>[ \t]+2>&1)?(?P<pipe>[ \t]*\|[ \t]*(?:{_PIPED}))?[ \t]*"
)


def _trailer(line: str) -> re.Match[str] | None:
    found = _TRAILER.fullmatch(line)
    if found is None or not (found["redirect"] or found["pipe"]) or not found["line"].strip():
        return None
    return found


def untrailed(line: str) -> str | None:
    """None when it has no trailer: a `2>&1`, a pipe into `head`, `tail`, `wc -l` or a read-only
    `grep`, or both in that order.
    """
    found = _trailer(line)
    return None if found is None else found["line"]


def redirected_only(line: str) -> bool:
    found = _trailer(line)
    return found is not None and not found["pipe"]


_QUOTED = re.compile(r"'[^']*'")


# Only on a plain read line, where every quoted word is whole and no path
# holds a `$`: there a single-quoted `$` is literal to every shell.
def literal_dollars(line: str) -> str:
    if lines.read_line(line) is None:
        return line
    return _QUOTED.sub(lambda quoted: quoted[0].replace("$", ""), line)


# Only where a POSIX shell expands it: a `~/` that starts an unquoted,
# unescaped word. `~` alone, `~user`, `~+`, `~-` and a quoted `~` stay.
def home_expanded(line: str, home: PurePath | None) -> str | None:
    if home is None or not _HOME.fullmatch(str(home)):
        return None
    out, quote, start, found = [], None, True, False
    chars = iter(enumerate(line))
    for at, char in chars:
        if quote is None and start and line.startswith("~/", at):
            out.append(str(home))
            found = True
        elif quote is None and char == "\\":
            out.append(char + next(chars, (at, ""))[1])
            start = False
            continue
        else:
            out.append(char)
        if quote is not None:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        start = quote is None and char in " \t"
    return "".join(out) if found else None


_LITERAL = re.compile(r"'[^']*'|\"[^\"$`\\]*\"")
_ESCAPED = re.compile(r"\\.")


# A quoted word whose text the shell passes as written; a double-quoted one
# holding a `$`, backtick or backslash may run or expand, so is not masked.
def quoted_masked(line: str) -> str | None:
    out, at = [], 0
    while at < len(line):
        escaped = _ESCAPED.match(line, at)
        quoted = None if escaped else _LITERAL.match(line, at)
        if escaped or quoted is None and line[at] not in "'\"":
            end = escaped.end() if escaped else at + 1
            out.append(line[at:end])
            at = end
        elif quoted is None:
            return None
        else:
            out.append("q")
            at = quoted.end()
    return "".join(out)


_DATA_PROGRAMS = frozenset({"cat", "head", "tail", "ls", "grep", "egrep", "fgrep", "wc", "echo"})
_SCRIPT_OPTIONS = frozenset({"-I", "-P", "-u", "-B", "-E", "-s", "-S"})


# A program that only reads its words as data: a reader, or `python`
# running a chitragupta module; a script or another module may run a word.
def _reads_its_words(program: str, args: Sequence[str]) -> bool:
    if program in _DATA_PROGRAMS:
        return True
    rest = list(itertools.dropwhile(_SCRIPT_OPTIONS.__contains__, args))
    return (
        program in ("python", "python3")
        and rest[:1] == ["-m"]
        and (rest[1:2] != [] and rest[1].startswith("chitragupta."))
    )


# Masked only where every program the line runs reads its words as data:
# there a quoted phrase is never a program.
def programs_line(line: str) -> str:
    masked = quoted_masked(line)
    if masked is None or not all(_reads_its_words(*found) for found in read(masked).programs):
        return line
    return masked
