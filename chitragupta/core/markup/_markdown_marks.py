"""What `_markdown_inert`'s block scan records, container offsets mapped back to document
offsets.
"""

import bisect
from dataclasses import dataclass, field

from chitragupta.core.markup._markdown_lines import Line


@dataclass
class Found:
    """`spans` are (start, end, code), `code` saying whether code-only callers blank them too.
    `raw_tex` are (start, end, block), which none of `spans` covers.
    """

    spans: list = field(default_factory=list)
    labels: set = field(default_factory=set)
    raw_tex: list = field(default_factory=list)


class ContainerText:
    def __init__(self, lines: list[Line], found: Found) -> None:
        self.lines = lines
        self.found = found
        self.text = "\n".join(line.text for line in lines)
        self.offsets = []
        pos = 0
        for line in lines:
            self.offsets.append(pos)
            pos += len(line.text) + 1

    def row_of(self, pos: int) -> int:
        return bisect.bisect_right(self.offsets, pos) - 1

    def line_end(self, row: int) -> int:
        return self.offsets[row] + len(self.lines[row].text)

    def mark(self, start: int, end: int, *, code: bool) -> None:
        """Line by line; `code` says whether code-only callers blank it too."""
        row = self.row_of(start)
        while start < end:
            stop = min(end, self.line_end(row))
            if stop > start:
                base = self.lines[row].start - self.offsets[row]
                self.found.spans.append((base + start, base + stop, code))
            row += 1
            if row == len(self.lines):
                break
            start = self.offsets[row]

    def mark_raw_tex(self, start: int, end: int, *, block: bool) -> None:
        first, last = self.row_of(start), self.row_of(end - 1)
        self.found.raw_tex.append(
            (
                self.lines[first].start - self.offsets[first] + start,
                self.lines[last].start - self.offsets[last] + end,
                block,
            )
        )

    def mark_rows(self, first: int, last: int, *, code: bool) -> None:
        for row in range(first, last + 1):
            line = self.lines[row]
            self.found.spans.append((line.start, line.start + len(line.text), code))
