"""Pandoc's Markdown citation grammar, the one definition every module that finds a Pandoc citation
uses.
"""

import bisect
import re

from chitragupta.core.markup._braced_keys import braced_keys

# `:.#$%&-+?<>~/` only *between* key characters, so a sentence-final `.` is not eaten. A narrower
# body makes the gate check only a prefix of the key. Letters and digits are Unicode's. `*` may
# start a key: `@*` cites everything, so it is reported as key `*` and fails. A hyphen *run* is
# matched whole, unlike pandoc: bibtexparser produces `--` keys, and
# core/draft/render_output/_citeproc.py aliases them for pandoc using this pattern.
PANDOC_KEY = r"[\w*](?:\w|-+(?=\w)|[:.#$%&+?<>~/](?=\w)|[:/](?=/))*"

# What stands before decides, which a lookbehind cannot express (`_opens`).
_AT_RE = re.compile(rf"(-?)@(?:({PANDOC_KEY})|\{{)")
# A blank line (or a lone `>`) closes them. Blank in the *original* text: a blanked code line is
# still in its paragraph.
_BRACKET_RE = re.compile(r"\\[\s\S]|[\[\]]|\n[ \t>]*(?=\n)")


def _unescaped(text: str, slash: int) -> bool:
    """The run of backslashes ending there has odd length."""
    run = slash
    while run and text[run - 1] == "\\":
        run -= 1
    return (slash - run) % 2 == 0


def _escaped_char(text: str, at: int) -> bool:
    return at > 0 and text[at - 1] == "\\" and _unescaped(text, at - 1)


def _dot_run(text: str, pos: int) -> int:
    start = pos
    while start and text[start - 1] == "." and not _escaped_char(text, start - 1):
        start -= 1
    return pos - start


def _after_tex_command(text: str, pos: int) -> bool:
    """`
    ame` or `
    ame12`. Pandoc versions disagree on whether `@` after one opens a citation; reading all as
    citations covers both and can only over-report.
    """
    end = pos
    while end and text[end - 1] in "0123456789":
        end -= 1
    name = end
    while name and text[name - 1].isalpha():
        name -= 1
    return 0 < name < end and text[name - 1] == "\\" and _unescaped(text, name - 1)


def _opens(text: str, pos: int, latex: bool) -> bool:
    """Anything but a letter, digit or `.` may stand before (pandoc's rule), which keeps email
    addresses out; excluding more hides real citations. An odd backslash run escapes the `@`. An
    escaped `.` or one ending a three-dot ellipsis does not block. A raw TeX command before `@`
    counts only in Markdown.
    """
    if pos == 0:
        return True
    before = text[pos - 1]
    if before == "\\":
        return not _unescaped(text, pos - 1)
    if before == ".":
        return _escaped_char(text, pos - 1) or _dot_run(text, pos) % 3 == 0
    if not before.isalnum():
        return True
    return not latex and _after_tex_command(text, pos)


def _inside_brackets(text: str, source: str) -> tuple[list[int], list[bool]]:
    """Depth never goes below zero, erring towards "inside", where a label is a citation: the safe
    direction.
    """
    changes, inside = [0], [False]
    depth = 0
    for match in _BRACKET_RE.finditer(text):
        token = match.group()
        if token == "[":
            depth += 1
        elif token == "]":
            depth = max(depth - 1, 0)
        elif token.startswith("\n") and not source[match.start() : match.end()].strip(" \t>\n"):
            depth = 0
        if (depth > 0) != inside[-1]:
            changes.append(match.end())
            inside.append(depth > 0)
    return changes, inside


def citations(
    text: str,
    labels: "set[str] | frozenset" = frozenset(),
    *,
    latex: bool = False,
    source: "str | None" = None,
) -> list:
    """(start, end, key), in order. `text` is already blanked from `source`. `labels` are
    references, not citations, except inside a bracketed citation.
    """
    found = []
    braced = []
    for match in _AT_RE.finditer(text):
        at = match.start() + len(match.group(1))
        # A `-` marks the author suppressed, and opens only by `@`'s rule.
        if match.group(1) and _opens(text, match.start(), latex):
            start = match.start()
        elif match.group(1) or _opens(text, at, latex):
            start = at
        else:
            continue
        if match.group(2) is None:
            braced.append((start, match.end()))
        else:
            found.append((start, match.end(), match.group(2)))
    found.extend(braced_keys(text, braced))
    if any(key in labels for _, _, key in found):
        changes, inside = _inside_brackets(text, text if source is None else source)
        found = [
            cite
            for cite in found
            if cite[2] not in labels or inside[bisect.bisect_right(changes, cite[0]) - 1]
        ]
    return sorted(found)
