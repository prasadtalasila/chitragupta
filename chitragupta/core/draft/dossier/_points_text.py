"""Which lines of a skeleton are no text of its own: code, comments and front matter."""

import re
from bisect import bisect_right
from itertools import accumulate

from chitragupta.core.markup import _markdown_inert
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier._points_markers import left_in

_FRONT_MATTER = re.compile(r"\A---[ \t]*\n((?:.*\n)*?)(?:---|\.\.\.)[ \t]*(?:\n|\Z)")
# The gate runs on a bare python3, so no YAML parser reads it.
_FIELD = re.compile(r"^[A-Za-z_][\w-]*[ \t]*:(?:[ \t]|$)")
_UNDER_A_FIELD = re.compile(r"^(?:[ \t]+\S|-[ \t]|#|[ \t]*$)")
_INLINE_CODE = re.compile(r"^(`+)[^`].*\1$")
_FENCE = re.compile(r"^(`{3,}|~{3,})")


def normal(text: str) -> str:
    # One line ending, so `sections` and the citation scan count lines alike.
    return "\n".join(text.splitlines())


def _front_matter(text: str) -> int:
    """How many lines it takes. A file may open with a rule instead, so only `key: value` lines and
    what goes under them count: what is taken for front matter is not read as points.
    """
    found = _FRONT_MATTER.match(text)
    lines = found[1].splitlines() if found else []
    if not found or not lines or not _FIELD.match(lines[0]):
        return 0
    if any(found[1].count(one) != found[1].count(other) for one, other in ("[]", "{}")):
        return 0
    if any(kind for line in lines for kind in left_in(line)):
        return 0
    if not all(_FIELD.match(line) or _UNDER_A_FIELD.match(line) for line in lines):
        return 0
    return len(found.group().splitlines())


def _fence_end(lines: list[str], code: set[int], start: int) -> int | None:
    opener = _FENCE.match(lines[start - 1].lstrip())
    if not opener:
        return None
    closer = re.compile(rf"{re.escape(opener[1][0])}{{{len(opener[1])},}}")
    for number in range(start + 1, len(lines) + 1):
        if number not in code and lines[number - 1].strip():
            return None
        if closer.fullmatch(lines[number - 1].strip()):
            return number
    return None


def _indented(lines: list[str], code: set[int]) -> set[int]:
    """The lines that are code only by where they start, which may be a paragraph someone moved."""
    found, end = set(), 0
    for number in sorted(code):
        if number <= end:
            continue
        end = _fence_end(lines, code, number) or 0
        if not end:
            found.add(number)
    return found


class Lines:
    """`shown` has code and comments blanked. `inert` maps a line to whether it is code; a comment's
    line is not. `indented` are the lines that are code by their indent alone.
    """

    def __init__(self, text: str, latex: bool) -> None:
        self.raw = text.split("\n")
        self.indented: set[int] = set()
        if latex:
            self.shown = citation_gate._blank_code(text, latex=True).split("\n")
            self.inert = self._latex()
        else:
            self.shown = _markdown_inert.blank(text).split("\n")
            self.inert = self._markdown(text)
            self.indented = _indented(self.raw, {at for at, code in self.inert.items() if code})

    def _latex(self) -> dict[int, bool]:
        return {
            number: not line.lstrip().startswith("%")
            for number, (line, left) in enumerate(zip(self.raw, self.shown), 1)
            if line.strip() and not left.strip()
        }

    def _markdown(self, text: str) -> dict[int, bool]:
        code = set(_markdown_inert.non_prose_spans(text, code_only=True))
        starts = [0, *accumulate(len(line) + 1 for line in self.raw)]
        found = {}
        for start, end in _markdown_inert.non_prose_spans(text):
            number = bisect_right(starts, start)
            line, at = self.raw[number - 1], starts[number - 1]
            lead = len(line) - len(line.lstrip())
            whole = start <= at + lead and end >= at + len(line.rstrip())
            if line.strip() and whole and not _INLINE_CODE.match(line.strip()):
                found[number] = (start, end) in code
        return found | dict.fromkeys(range(1, _front_matter(text) + 1), False)
