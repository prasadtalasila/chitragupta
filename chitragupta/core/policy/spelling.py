"""The spellings `decide` reads a line again in: without its trailer,
with a single-quoted `$` dropped, and with a leading `~/` expanded."""

import re
from pathlib import PurePath

from chitragupta.core.policy.lines import read_line

# A home spelled only of a bare word's characters, as `lines` reads one.
_HOME = re.compile(r"[A-Za-z0-9._/-]+")


# One trailer only, after the line it reads: what it adds prints less of
# the same output and runs nothing else.
_TRAILER = re.compile(
    r"(?P<line>.*?)(?P<redirect>[ \t]+2>&1)?"
    r"(?P<pipe>[ \t]*\|[ \t]*(?:head|tail)(?:[ \t]+(?:-n[ \t]+[0-9]+|-[0-9]+))?)?[ \t]*"
)


def untrailed(line: str) -> str | None:
    """The line without a trailing `2>&1`, `| head` or `| tail` (with `-n N`
    or `-N`), or both in that order; None when it has neither."""
    found = _TRAILER.fullmatch(line)
    if found is None or not (found["redirect"] or found["pipe"]) or not found["line"].strip():
        return None
    return found["line"]


_QUOTED = re.compile(r"'[^']*'")


# Only on a plain read line, where every quoted word is whole and no path
# holds a `$`: there a single-quoted `$` is literal to every shell.
def literal_dollars(line: str) -> str:
    """The line with each `$` in a single-quoted word dropped when it is a
    plain read line, for the expansion rule; else the line as given."""
    if read_line(line) is None:
        return line
    return _QUOTED.sub(lambda quoted: quoted[0].replace("$", ""), line)


# Only where a POSIX shell expands it: a `~/` that starts an unquoted,
# unescaped word. `~` alone, `~user`, `~+`, `~-` and a quoted `~` stay.
def home_expanded(line: str, home: PurePath | None) -> str | None:
    """The line with each word-leading `~/` replaced by `home`, or None when
    there is no home, it is not a bare path word, or there is no such word."""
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
