"""LaTeX's citation commands, read as TeX reads their arguments."""

import bisect
import re
from collections.abc import Iterator
from typing import NamedTuple

# At most one newline, as TeX allows between arguments: more could bridge a blanked-out block.
WS = r"[ \t]*(?:\n[ \t]*)?"
# Matched by substring ("contains cite"): a missed command reads a fabricated key as no citation.
# Only the name and star, so the scan resumes inside the command's own notes and a command there
# is read too.
_COMMAND_RE = re.compile(rf"\\([A-Za-z]*[Cc]ite[A-Za-z]*)(?:{WS}\*)?")
# A biblatex multicite's notes, which only a multicite takes: to natbib and biblatex's `\cite`,
# `(` is the key. No two WS atoms are adjacent, which keeps the one-newline cap real.
_MULTICITE_RE = re.compile(r"(?i:.*cites|.*citetexts)")
_NOTES_RE = re.compile(rf"(?:{WS}\([^()]*\)){{0,2}}")
# With no brace group, TeX takes one token as the key: `\cite a` cites `a`. Never `}`, which no
# ledger key can hold, nor a `[` opening a note; after a multicite's notes even `[` is the key.
_TOKEN_RE = re.compile(rf"{WS}(\\[A-Za-z]+|\\[\s\S]|[^ \t\r\n{{}}\[\\])")
_NEXT_TOKEN_RE = re.compile(rf"{WS}(\\[A-Za-z]+|\\[\s\S]|[^ \t\r\n{{}}\\])")
_OPTION_RE = re.compile(rf"{WS}\[")
_KEYS_RE = re.compile(rf"{WS}\{{([^}}]+)\}}")
_NEXT_KEYS_RE = re.compile(r"\{([^}]+)\}")
_GROUPING_RE = re.compile(r"\\[\s\S]|[{}\[\]]")


class _Brackets:
    """Where each `[` closes: the first `]` outside any brace group opened after it, as TeX ends an
    optional argument. Built in one pass, on first use, so a run of unclosed `[` stays linear.
    """

    def __init__(self, text: str) -> None:
        self._text = text
        self._closes: "dict[int, int] | None" = None
        self._all: list[int] = []

    def _build(self) -> dict[int, int]:
        closes: dict[int, int] = {}
        waiting: list[list[int]] = [[]]
        for match in _GROUPING_RE.finditer(self._text):
            token = match.group()
            if token == "[":
                waiting[-1].append(match.start())
            elif token == "{":
                waiting.append([])
            elif token == "]":
                self._all.append(match.start())
                closes.update(dict.fromkeys(waiting[-1], match.start()))
                waiting[-1].clear()
            elif token == "}" and len(waiting) > 1:
                waiting.pop()
        return closes

    def after(self, pos: int, limit: int = -1) -> int:
        """Past the run of optional arguments at `pos`, at most `limit` of them. An unbalanced one
        ends at the next `]`, so a key after it is still read.
        """
        if self._closes is None and _OPTION_RE.match(self._text, pos):
            self._closes = self._build()
        while limit and (opened := _OPTION_RE.match(self._text, pos)):
            close = self._closes.get(opened.end() - 1)
            if close is None:
                later = bisect.bisect_left(self._all, opened.end())
                if later == len(self._all):
                    break
                close = self._all[later]
            pos = close + 1
            limit -= 1
        return pos


class Command(NamedTuple):
    """`groups` are matches whose group 1 is a run of keys: a `{...}` group's inside, or a token."""

    start: int
    end: int
    groups: list


def commands(text: str) -> Iterator[Command]:
    """Each citation command that names a key, a command inside another's note included. A
    multicite's later groups count only when directly adjacent.
    """
    brackets = _Brackets(text)
    for command in _COMMAND_RE.finditer(text):
        multicite = _MULTICITE_RE.fullmatch(command.group(1))
        at = _NOTES_RE.match(text, command.end()).end() if multicite else command.end()
        at = brackets.after(at)
        group = _KEYS_RE.match(text, at) or _TOKEN_RE.match(text, at)
        groups = []
        while group:
            groups.append(group)
            if group.re is _TOKEN_RE or group.re is _NEXT_TOKEN_RE:
                break
            at = group.end()
            noted = text.startswith("[", at)
            if noted:
                at = brackets.after(at, 2)
            group = _NEXT_KEYS_RE.match(text, at)
            if group is None and noted and multicite:
                group = _NEXT_TOKEN_RE.match(text, at)
        if groups:
            yield Command(command.start(), groups[-1].end(), groups)


def _braces_of_whole_notes_blanked(text: str) -> str:
    """A command's first note that is one whole brace group, `[{...}]`, loses those braces in the
    kernel and natbib, which then read the rest again: `\\citep[{[p.~3]}]{k}` cites `]`.
    """
    closes: dict[int, int] = {}
    opened: list[int] = []
    for match in _GROUPING_RE.finditer(text):
        if match.group() == "{":
            opened.append(match.start())
        elif match.group() == "}" and opened:
            closes[opened.pop()] = match.start()
    chars = list(text)
    for command in _COMMAND_RE.finditer(text):
        note = _OPTION_RE.match(text, command.end())
        close = closes.get(note.end()) if note else None
        if close is not None and text.startswith("]", close + 1):
            chars[note.end()] = chars[close] = " "
    return "".join(chars)


def _readings(text: str) -> tuple[str, ...]:
    stripped = _braces_of_whole_notes_blanked(text)
    return (text, stripped) if stripped != text else (text,)


def key_groups(text: str) -> Iterator[tuple[int, "re.Match"]]:
    """(command offset, key group) for each key group of each citation command. Where a note is one
    whole brace group, both readings count: biblatex keeps the braces, the kernel and natbib drop
    them.
    """
    seen = set()
    for source in _readings(text):
        for command in commands(source):
            for group in command.groups:
                if (group.start(1), group.group(1)) not in seen:
                    seen.add((group.start(1), group.group(1)))
                    yield command.start, group


def command_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of every citation command in either reading: what no edit may touch."""
    return sorted(
        {(command.start, command.end) for source in _readings(text) for command in commands(source)}
    )
