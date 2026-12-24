"""LaTeX's citation commands, read as TeX reads their arguments."""

import bisect
import re
from collections.abc import Iterator

# At most one newline, as TeX allows between arguments: more could bridge a blanked-out block.
WS = r"[ \t]*(?:\n[ \t]*)?"
# Matched by substring ("contains cite"): a missed command reads a fabricated key as no citation.
# Only the name and star, so the scan resumes inside the command's own notes and a command there
# is read too.
_COMMAND_RE = re.compile(rf"\\[A-Za-z]*[Cc]ite[A-Za-z]*(?:{WS}\*)?")
# A biblatex multicite's notes. No two WS atoms are adjacent, which keeps the one-newline cap real.
_NOTES_RE = re.compile(rf"(?:{WS}\([^()]*\)){{0,2}}")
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


def key_groups(text: str) -> Iterator[tuple[int, "re.Match"]]:
    """(command offset, key group) for each `{...}` group of each citation command, a command
    inside another's note included. A multicite's later groups count only when directly adjacent.
    """
    brackets = _Brackets(text)
    for command in _COMMAND_RE.finditer(text):
        notes = _NOTES_RE.match(text, command.end())
        group = _KEYS_RE.match(text, brackets.after(notes.end()))
        while group:
            yield command.start(), group
            at = group.end()
            if text.startswith("[", at):
                at = brackets.after(at, 2)
            group = _NEXT_KEYS_RE.match(text, at)
