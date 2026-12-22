"""A draft as a sequence of units: words, equations, code blocks, figures.

Citekeys, comments, inline code and LaTeX commands are no unit. Offsets are
the source's, so a tint lands on the characters the reader sees. Changing
what a unit is shifts every position a journal holds: raise the journal's
`v` with it.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from chitragupta.core._code_regions import latex_verbatim_spans
from chitragupta.core.draft._markdown_inert import blank, non_prose_spans
from chitragupta.core.draft.render_output._figures import (
    _FIGURE_MARKER_MD_RE,
    _FIGURE_MARKER_TEX_RE,
    _INPUT_WITH_MARKER_RE,
)

WORD = "word"
EQUATION = "equation"
CODE = "code"
FIGURE = "figure"
KINDS = (WORD, EQUATION, CODE, FIGURE)

_MD_NOT_PROSE = re.compile(
    r"https?://\S+|\$\$.*?\$\$|\$[^$\n]+\$|\[[^\]\n]*@[^\]\n]*\]|(?<![\w@])@[\w:.-]+|<!--.*?-->",
    re.DOTALL,
)
_TEX_NOT_PROSE = re.compile(
    r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath)(\*?)\}.*?\\end\{\1\2\}"
    r"|(?<!\\)%[^\n]*|\$\$.*?\$\$|\$[^$\n]+\$|\\\[.*?\\\]|\\\(.*?\\\)"
    r"|\\(?:cite\w*|ref|eqref|label|input|include|begin|end)\*?(?:\[[^\]]*\])*\{[^}]*\}"
    r"|\\[A-Za-z]+\*?",
    re.DOTALL,
)
_DISPLAY = re.compile(r"\$\$|\\\[|\\begin\{(?:equation|align|gather|multline|eqnarray|displaymath)")
_INLINE = re.compile(r"\$|\\\(")
_WORD = re.compile(r"[^\W_](?:[\w'’-]*[^\W_])?")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)", re.DOTALL)
_MATH_MARKER = re.compile(r"[ \t>]*<!--[ \t]*math[ \t]*-->[ \t]*\Z")
_EQUATION_MARKER = re.compile(r"[ \t>]*<!--[ \t]*equation:[ \t]*(\S+)[ \t]*-->")
_LABEL = re.compile(r"\\label\{([^}]*)\}")

Span = tuple[int, int]


@dataclass(frozen=True)
class Unit:
    kind: str
    text: str
    key: str | None = None
    start: int = 0
    end: int = 0


def key_of(kind: str, text: str) -> str | None:
    """What names a unit across an edit: a figure's name, an equation's label."""
    if kind == FIGURE:
        return text
    if kind != EQUATION:
        return None
    found = _EQUATION_MARKER.match(text) or _LABEL.search(text)
    return found.group(1) if found else None


def _unit(kind: str, text: str, start: int, end: int) -> Unit:
    return Unit(kind, text, key_of(kind, text), start, end)


def _closes(row: str, mark: str) -> bool:
    found = _FENCE.fullmatch(row.rstrip())
    return bool(
        found
        and found.group(1)[0] == mark[0]
        and len(found.group(1)) >= len(mark)
        and not found.group(2)
    )


def _fences(text: str) -> Iterator[tuple[Span, bool]]:
    """Each complete fence's span, and whether its opener is bare. Read from
    the code pandoc sees, so a fence in a comment or a raw LaTeX one is none."""
    rows = non_prose_spans(text, code_only=True)
    index = 0
    while index < len(rows):
        opener = _FENCE.fullmatch(text[slice(*rows[index])])
        last = index
        if opener:
            closers = range(index + 1, len(rows))
            mark = opener.group(1)
            last = next((i for i in closers if _closes(text[slice(*rows[i])], mark)), index)
        if last > index:
            yield (rows[index][0], rows[last][1]), not opener.group(2).strip()
        index = last + 1


def _marked(text: str, start: int) -> int | None:
    """Where the math markers above the fence at `start` begin, if any do."""
    line = text.rfind("\n", 0, start)
    above = text.rfind("\n", 0, max(line, 0)) + 1
    if line < 0 or not _MATH_MARKER.match(text[above:line]):
        return None
    label = text.rfind("\n", 0, max(above - 1, 0)) + 1
    return label if above and _EQUATION_MARKER.match(text[label : above - 1]) else above


def _blocks_md(text: str) -> Iterator[Unit]:
    for (start, end), bare in _fences(text):
        marked = _marked(text, start) if bare else None
        if marked is None:
            yield _unit(CODE, text[start:end], start, end)
        else:
            yield _unit(EQUATION, text[marked:end], marked, end)


def _figures(text: str, patterns: list[re.Pattern], code: list[Span]) -> Iterator[Unit]:
    seen = set()
    found = sorted(
        (match for pattern in patterns for match in pattern.finditer(text)),
        key=lambda match: match.start(),
    )
    for match in found:
        name = match.group(1).removesuffix(".tex")
        if name not in seen and not any(start <= match.start(1) < end for start, end in code):
            seen.add(name)
            yield _unit(FIGURE, name, match.start(), match.end())


def _prose(blanked: str, not_prose: re.Pattern) -> Iterator[Unit]:
    left = list(blanked)
    for match in not_prose.finditer(blanked):
        start, end = match.span()
        if _DISPLAY.match(match.group()):
            yield _unit(EQUATION, match.group(), start, end)
        elif _INLINE.match(match.group()):
            # No space inside, so a journal's inserted text splits on spaces exactly.
            yield Unit(WORD, "".join(match.group().split()), None, start, end)
        left[start:end] = re.sub(r"[^\n]", " ", match.group())
    for match in _WORD.finditer("".join(left)):
        yield Unit(WORD, match.group(), None, match.start(), match.end())


def _units_tex(text: str) -> Iterator[Unit]:
    code = latex_verbatim_spans(text)
    chars = list(text)
    for start, end in code:
        yield _unit(CODE, text[start:end], start, end)
        chars[start:end] = re.sub(r"[^\n]", " ", text[start:end])
    yield from _figures(text, [_INPUT_WITH_MARKER_RE, _FIGURE_MARKER_TEX_RE], code)
    yield from _prose("".join(chars), _TEX_NOT_PROSE)


def _units_md(text: str) -> Iterator[Unit]:
    yield from _blocks_md(text)
    yield from _figures(text, [_FIGURE_MARKER_MD_RE], non_prose_spans(text, code_only=True))
    yield from _prose(blank(text), _MD_NOT_PROSE)


def units(text: str, is_tex: bool) -> list[Unit]:
    found = _units_tex(text) if is_tex else _units_md(text)
    return sorted(found, key=lambda unit: unit.start)
