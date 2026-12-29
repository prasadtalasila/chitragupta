"""Which sentences of a draft carry a claim, and which are scaffolding. Reads only the draft: no
ledger, no corpus, no sync. Topic sentences are not excluded (no honest deterministic test), and
table rows are kept: a backtick citekey in a table is invisible to the gate, and dropping the rows
would hide that.
"""

import re
from dataclasses import dataclass

from chitragupta.core.draft import citation_gate
from chitragupta.core.markup import structure
from chitragupta.core import sentences
from chitragupta.core.review import _blocks, _claim_span

# A caption asserts nothing. pandoc's `: caption` line needs its space, which keeps a sentence
# opening on a colon.
CAPTION = re.compile(
    r"^\s*(?::[ \t]|!\[|\\caption\*?\{|(?:figure|table|listing|equation)\s+\d+\s*[.:])",
    re.IGNORECASE,
)

# A reference marker (WRITING-STANDARDS.md §13) sits inside a sentence, where `COMMENT` cannot see
# it. Replaced by its word, not nothing, so no noun goes missing; the number is the renderer's and
# is not guessed.
INLINE_REF = re.compile(
    r"[ \t]*<!--[ \t]*(?P<kind>table|figure|equation)ref:[ \t]*\S+?[ \t]*-->[ \t]*"
)

# A comment-only block, including `<!-- single-source: ... -->`, asserts nothing.
COMMENT = re.compile(r"^\s*(?:<!--|%)")

# Peeled off a block's edges, not matched as `COMMENT`, which would drop the adjoining paragraph
# with them (#1172). A `figure:` marker is meant to take its caption out.
MARKER_LINE = re.compile(
    r"^\s*(?:<!--\s*(?:single-source|own):.*-->|%\s*single-source:.*|\\label\{[^{}]*\})\s*$"
)

# Booktabs' rule above a LaTeX header row, the counterpart of markdown's `|---|` below one. An
# `\hline` table's header is reported as a claim: `\hline` separates every row, so it marks
# nothing.
TEX_HEADER_RULE = re.compile(r"\\toprule\b")


@dataclass(frozen=True)
class Sentence:
    """`block_cites` lets a caller tell one citation closing a paragraph of unrelated assertions."""

    line: int
    text: str
    cites: bool
    block_cites: bool
    span: _claim_span.ClaimSpan


def _reference_row(text: str, lines: list[str], latex: bool) -> "int | None":
    """From 0. In either format a LaTeX section of that name opens it too, alone on its line."""
    headings = structure.read(text, latex=latex)
    tex = [each.line - 1 for each in headings if each.kind == "tex"]
    rows = [row for row in tex if structure.is_reference_title(_blocks.text_of([lines[row]]))]
    if not latex and (found := structure.references(text)):
        rows.append(found[0])
    return min(rows, default=None)


def _excluded(block: list[str], next_line: str, latex: bool) -> bool:
    r"""Column names carry no claim, rows do. Markdown's `|---|` follows a header, so `next_line`
    decides it; booktabs' `\toprule` precedes it, inside the header's block.
    """
    first_line = block[0]
    if _blocks.TEX_HEADING.match(first_line) or (not latex and _blocks.HEADING.match(first_line)):
        return True
    if CAPTION.match(first_line) or COMMENT.match(first_line):
        return True
    if _blocks.TABLE_ROW.match(first_line) and _blocks.SEPARATOR_ROW.match(next_line):
        return True
    return any(TEX_HEADER_RULE.search(line) for line in block)


def _substituted(line: str) -> tuple[str, list[tuple[int, int, int, int]]]:
    """Each replacement as (processed start, processed end, raw start, raw end)."""
    out, marks, cursor, shift = [], [], 0, 0
    for match in INLINE_REF.finditer(line):
        word = f" {match['kind'].capitalize()} "
        out.append(line[cursor : match.start()])
        start = match.start() - shift
        marks.append((start, start + len(word), match.start(), match.end()))
        out.append(word)
        shift += match.end() - match.start() - len(word)
        cursor = match.end()
    out.append(line[cursor:])
    return "".join(out), marks


def _raw_column(line: str, column: int, ending: bool) -> int:
    """A column of the processed line as the same place in the draft's own; inside a substituted
    marker, the marker's near edge.
    """
    if COMMENT.match(line):
        return column
    delta = 0
    for start, end, raw_start, raw_end in _substituted(line)[1]:
        if column <= start:
            break
        if column < end:
            return raw_end if ending else raw_start
        delta = raw_end - end
    return column + delta


def _body(text: str, latex: bool) -> list[str]:
    """Up to the reference list and no further, as every genre puts the bibliography last. Code is
    blanked, so a fenced markup example is not a claim.
    """
    lines = [
        line if COMMENT.match(line) else _substituted(line)[0]
        for line in citation_gate._blank_code(text, latex=latex).splitlines()
    ]
    for each in structure.read(text, latex=latex):
        if each.last > each.line:
            # One heading on one line, or its second line reads as a sentence.
            lines[each.line - 1] = f"\\{each.command}{{{each.title}}}"
            lines[each.line : each.last] = [""] * (each.last - each.line)
    return lines[: _reference_row(text, lines, latex)]


def claim_blocks(text: str, *, latex: bool = False) -> list[tuple[int, list[str], str]]:
    """(first line, raw lines, prose text), in document order. `verbatim_digest/_runs.py` must read
    exactly these blocks. `latex` as `citation_gate.is_latex` says, or LaTeX's ``` `` ``` reads as
    code.
    """
    lines = _body(text, latex)
    found = []
    for start, end, block in _blocks.spans(lines):
        after = lines[end] if end < len(lines) else ""
        first, raw_block = _without_markers(start, lines[start - 1 : end])
        if not raw_block:
            continue
        if len(raw_block) != end - start + 1:
            block = _blocks.text_of(raw_block)
        if block.strip() and not _excluded(raw_block, after, latex):
            found.append((first, raw_block, block))
    return found


def _without_markers(start: int, raw_block: list[str]) -> tuple[int, list[str]]:
    """Empty when the block was only markers."""
    first, last = 0, len(raw_block)
    while first < last and MARKER_LINE.match(raw_block[first]):
        first += 1
    while last > first and MARKER_LINE.match(raw_block[last - 1]):
        last -= 1
    return start + first, raw_block[first:last]


def claim_sentences(text: str, *, latex: bool = False) -> list[Sentence]:
    """In document order. A row or list item is its own claim."""
    found = []
    original = text.splitlines()
    for start, raw_block, block in claim_blocks(text, latex=latex):
        block_cites = bool(citation_gate.extract_citekeys(block, latex=latex))
        for sent_start, sent_end in sentences.spans(block):
            found.append(
                Sentence(
                    _blocks.line_of_offset(start, raw_block, sent_start),
                    block[sent_start:sent_end],
                    bool(citation_gate.extract_citekeys(block[sent_start:sent_end], latex=latex)),
                    block_cites,
                    _claim_span.sentence_span(
                        start, raw_block, original, sent_start, sent_end, _raw_column
                    ),
                )
            )
    return found
