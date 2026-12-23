"""Which sentence each citation sits in: one entry per citekey per sentence."""

from dataclasses import dataclass, replace
from itertools import count

from chitragupta.core import sentences
from chitragupta.core.draft.citation_gate import CitationPlace, citation_places
from chitragupta.core.review import _blocks
from chitragupta.core.review._claim_sentence import tidy
from chitragupta.core.review._claim_span import ClaimSpan, sentence_span


@dataclass(frozen=True)
class Citing:
    """`line` is the first place's. `span` is the whole block when it is not plain prose.
    `sentence` is the block's first line and the sentence's index, -1 for the whole block.
    """

    line: int
    citekey: str
    claim: str
    span: ClaimSpan
    sentence: tuple[int, int]
    places: tuple[CitationPlace, ...]


def _sentence_index(
    raw: list[str], found: list[tuple[int, int]], row: int, column: int, mark: str
) -> int:
    """`mark` goes inside the key, where neither the block rules nor the sentence splitter look. -1
    when `text_of` drops the key, as in a LaTeX environment's optional argument.
    """
    marked = [*raw]
    marked[row] = marked[row][: column + 1] + mark + marked[row][column + 1 :]
    at = _blocks.text_of(marked).find(mark)
    return next((i for i, (first, last) in enumerate(found) if first < at <= last), -1)


def _as_written(_line: str, column: int, _ending: bool) -> int:
    return column


def citing(text: str, *, latex: bool = False) -> list[Citing]:
    """In order of each entry's first place."""
    # Not `splitlines()`: a place's row counts newline characters only.
    lines = text.split("\n")
    blocks = _blocks.spans(lines)
    mark = next(chr(code) for code in count(0xE000) if chr(code) not in text)
    split: dict[int, list[tuple[int, int]]] = {}
    found: dict[tuple, Citing] = {}
    for place in citation_places(text, latex=latex):
        # The key's own line, which `place.line` is not in a wrapped LaTeX command.
        line = text.count("\n", 0, place.start) + 1
        column = place.start - (text.rfind("\n", 0, place.start) + 1)
        start, end, block = next(each for each in blocks if each[0] <= line <= each[1])
        raw = lines[start - 1 : end]
        if start not in split:
            split[start] = sentences.spans(block)
        index = _sentence_index(raw, split[start], line - start, column, mark)
        first, last = (0, len(block)) if index < 0 else split[start][index]
        claim = tidy(block[first:last])
        span = sentence_span(start, raw, lines, first, last, _as_written)
        key = (place.citekey, claim, tuple(span.values()))
        entry = Citing(place.line, place.citekey, claim, span, (start, index), ())
        entry = found.get(key, entry)
        found[key] = replace(entry, places=(*entry.places, place))
    return list(found.values())


def by_line(found: list[Citing]) -> list[Citing]:
    """The order of the Source cards."""
    return sorted(found, key=lambda each: each.line)
