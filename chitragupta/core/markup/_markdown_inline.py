"""Inline non-prose inside one paragraph, scanned left to right so whichever opens first wins: a
comment inside a code span stays code, and a backtick inside a comment stays comment.
"""

import bisect
import re

from chitragupta.core.markup._markdown_lines import Finder, matching_environments, matching_parens

_AUTOLINK_RE = re.compile(r"<[A-Za-z][A-Za-z0-9+.\-]{1,31}:[^\s<>]*>")
_BACKTICKS_RE = re.compile(r"`+")
_EMPTY_COMMENT_RE = re.compile(r"-?>")
# Before the first `-->`, either of these makes pandoc read the whole comment as text.
_BROKEN_END_RE = re.compile(r"--(?:\s+|!)>")
# Raw LaTeX is live in a LaTeX render, not code.
_RAW_TEX_RE = re.compile(r"\{=(?:latex|tex)\}")


def _backtick_runs(text: str) -> tuple[list, dict]:
    """(start, length) of each run, and the starts of the runs of each length."""
    runs = [(m.start(), m.end() - m.start()) for m in _BACKTICKS_RE.finditer(text)]
    starts: dict = {}
    for start, length in runs:
        starts.setdefault(length, []).append(start)
    return runs, starts


class InlineScanner:
    def __init__(self, container) -> None:
        self._box = container
        self._runs, self._run_starts = _backtick_runs(container.text)
        self._comments = Finder(container.text, re.compile("-->"))
        self._broken_ends = Finder(container.text, _BROKEN_END_RE)
        self._parens: "dict[int, int] | None" = None
        self._environments: "dict[int, int] | None" = None

    def scan(self, row: int, end_row: int) -> int:
        """Returns the row after the paragraph, later than `end_row` when a comment ran on past
        it.
        """
        box = self._box
        text = box.text
        pos = box.offsets[row]
        end = box.line_end(end_row - 1)
        brackets: list[int] = []
        while pos < end:
            char = text[pos]
            if text.startswith("\\begin{", pos):
                pos, end = self._environment(pos, end)
            elif char == "\\":
                pos += 2
            elif char == "`":
                pos = self._code_span(pos, end)
            elif text.startswith("<!--", pos):
                pos, end = self._comment(pos, end)
            elif char == "<":
                pos = self._autolink(pos)
            elif char in "[]":
                pos = self._bracket(pos, brackets)
            else:
                pos += 1
        return box.row_of(end) + 1 if end < len(text) else len(box.lines)

    def _code_span(self, pos: int, end: int) -> int:
        """Only if it closes inside the paragraph; returns where scanning resumes. A run with no
        closer of its length is retried one backtick shorter, as pandoc does: skipping it whole
        pairs the later spans differently and hides a citation.
        """
        run = bisect.bisect_right(self._runs, (pos, len(self._box.text))) - 1
        run_end = sum(self._runs[run])
        for start in range(pos, run_end):
            closers = self._run_starts.get(run_end - start, ())
            closing = bisect.bisect_left(closers, run_end)
            if closing < len(closers) and closers[closing] < end:
                return self._span(start, closers[closing] + run_end - start)
        return run_end

    def _span(self, start: int, stop: int) -> int:
        raw = _RAW_TEX_RE.match(self._box.text, stop)
        if raw:
            self._box.mark_raw_tex(start, raw.end(), block=False)
        else:
            self._box.mark(start, stop, code=True)
        return stop

    def _comment(self, pos: int, end: int) -> tuple[int, int]:
        """It runs to its `-->` even past a blank line, as pandoc's does, and the paragraph carries
        on from the line that closed it. Unclosed or broken, it is prose; `<!-->` and `<!--->`
        close themselves.
        """
        box = self._box
        empty = _EMPTY_COMMENT_RE.match(box.text, pos + 4)
        if empty:
            box.mark(pos, empty.end(), code=False)
            return empty.end(), end
        found = self._comments.find(pos + 4)
        broken = self._broken_ends.find(pos + 4)
        if found is None or (broken is not None and broken.start() < found.start()):
            return pos + 4, end
        box.mark(pos, found.end(), code=False)
        if found.end() > end:
            end = box.line_end(box.paragraph_end(box.row_of(found.end() - 1)) - 1)
        return found.end(), end

    def _environment(self, pos: int, end: int) -> tuple[int, int]:
        """Unblanked: pandoc passes a raw TeX environment to LaTeX whole, so a citation inside it is
        live, and reading its indented lines as code would hide that from the gate. Unmatched, it is
        prose.
        """
        if self._environments is None:
            self._environments = matching_environments(self._box.text)
        stop = self._environments.get(pos)
        if stop is None:
            return pos + 2, end
        if stop > end:
            box = self._box
            end = box.line_end(box.paragraph_end(box.row_of(stop - 1)) - 1)
        return stop, end

    def _autolink(self, pos: int) -> int:
        link = _AUTOLINK_RE.match(self._box.text, pos)
        if link is None:
            return pos + 1
        self._box.mark(pos + 1, link.end() - 1, code=False)
        return link.end()

    def _bracket(self, pos: int, brackets: list[int]) -> int:
        """A `]` closing `[^...` is a footnote reference, never link text: `[^1](@b)` is a reference
        followed by a live citation.
        """
        if self._box.text[pos] == "[":
            brackets.append(pos)
            return pos + 1
        if not brackets or self._box.text.startswith("[^", brackets.pop()):
            return pos + 1
        return self._destination(pos + 1)

    def _destination(self, pos: int) -> int:
        """Balanced parentheses, on one line. Pandoc's own target grammar is looser, and anything
        this declines stays prose.
        """
        if not self._box.text.startswith("(", pos):
            return pos
        if self._parens is None:
            self._parens = matching_parens(self._box.text)
        close = self._parens.get(pos)
        if close is None:
            return pos
        self._box.mark(pos, close + 1, code=False)
        return close + 1
