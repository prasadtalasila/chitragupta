"""Where a Source card's citing sentence is in the draft as written, so the
webapp can follow it through edits and select it without matching text.

The same block and sentence `citation_provenance.claims()` quotes: the
block from `_blocks.spans`, then the first sentence holding the key, as
`_claim_sentence.sentence_around` picks it. Exact only in a plain
paragraph, where `text_of` joins lines with one space; anywhere else the
whole block, which still holds the sentence.
"""

from typing import TypedDict

from chitragupta.core import sentences
from chitragupta.core.draft import citation_gate
from chitragupta.core.review import _blocks


# Lines from 1, columns from 0 in characters, `to_col` past the last one.
class ClaimSpan(TypedDict):
    from_line: int
    from_col: int
    to_line: int
    to_col: int


def _content(raw: str) -> tuple[int, str]:
    """Where a line's words start, and the words, as `text_of` joins them."""
    unquoted = _blocks._QUOTE_MARKER.sub("", raw)  # pylint: disable=protected-access
    return len(raw) - len(unquoted.lstrip()), unquoted.strip()


def _at(start: int, block: list[str], offset: int) -> tuple[int, int]:
    """An offset into `text_of(block)` as a line and column."""
    cursor = 0
    for index, raw in enumerate(block[:-1]):
        lead, words = _content(raw)
        if offset <= cursor + len(words):
            return start + index, lead + max(0, offset - cursor)
        cursor += len(words) + 1
    return start + len(block) - 1, _content(block[-1])[0] + max(0, offset - cursor)


def _block(start: int, end: int, lines: list[str]) -> ClaimSpan:
    return ClaimSpan(
        from_line=start,
        from_col=_content(lines[start - 1])[0],
        to_line=end,
        to_col=len(lines[end - 1].rstrip()),
    )


def span_of(lines: list[str], line: int, citekey: str) -> ClaimSpan:
    block = next(((s, e) for s, e, _ in _blocks.spans(lines) if s <= line <= e), None)
    if block is None:
        width = len(lines[line - 1].rstrip()) if 0 < line <= len(lines) else 0
        return ClaimSpan(from_line=line, from_col=0, to_line=line, to_col=width)
    start, end = block
    raw = lines[start - 1 : end]
    if not _blocks._is_plain_paragraph(raw):  # pylint: disable=protected-access
        return _block(start, end, lines)
    text = _blocks.text_of(raw)
    for first, last in sentences.spans(text):
        if citekey in citation_gate.extract_citekeys_from_line(text[first:last]):
            (from_line, from_col), (to_line, to_col) = _at(start, raw, first), _at(start, raw, last)
            return ClaimSpan(from_line=from_line, from_col=from_col, to_line=to_line, to_col=to_col)
    return _block(start, end, lines)


def sentence_span(lines: list[str], line: int, sentence: str) -> ClaimSpan:
    block = next(((s, e) for s, e, _ in _blocks.spans(lines) if s <= line <= e), None)
    if block is None:
        return span_of(lines, line, "")
    start, end = block
    raw = lines[start - 1 : end]
    if not _blocks._is_plain_paragraph(raw):  # pylint: disable=protected-access
        return _block(start, end, lines)
    text = _blocks.text_of(raw)
    at = text.find(sentence)
    while sentence and at >= 0:
        if _at(start, raw, at)[0] == line:
            (from_line, from_col), (to_line, to_col) = (
                _at(start, raw, at),
                _at(start, raw, at + len(sentence)),
            )
            return ClaimSpan(from_line=from_line, from_col=from_col, to_line=to_line, to_col=to_col)
        at = text.find(sentence, at + 1)
    return _block(start, end, lines)
