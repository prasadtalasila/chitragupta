"""From a selection to the whole sentences holding it, and a reply put back into them. A sentence's
own citation belongs to it, and offsets are the draft's, so a hard-wrapped sentence keeps its line
breaks in `quote`.
"""

import re
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import sentences
from chitragupta.core.draft import quotes
from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.draft.style_edits import citation_spans, line_start
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _blocks
from chitragupta.core.review._claim_span import ClaimSpan, span_at
from chitragupta.core.review._feedback_checks import Place
from chitragupta.core.review._feedback_sections import lines_of
from chitragupta.core.review.feedback import MAX_TEXT

_MARKER = re.compile(r"\s*(?:(?:[-*+]|\d+[.)])\s+|\\item\b\s*)?")
_QUOTED = re.compile(r"\s*(?:(?:[-*+]|\d+[.)])\s+)*>")
_WORD = re.compile(r"\w")
_NOTHING = "Select some words first."
_STRUCTURE = "Headings, tables, equations and code cannot be rewritten here."
_ONE_PARAGRAPH = "Select words within one paragraph."
_REPEATED = "These words are in the draft more than once. Select more of the paragraph."
_QUOTATION = "A block quotation cannot be rewritten here."
_CHANGED = "The sentence has changed since you asked. Select it again."

Span = tuple[int, int]
Block = tuple[int, int, str]


class CannotRewrite(UsageRefused):
    pass


class Selected(NamedTuple):
    words: str
    quote: str
    lead: str
    trail: str
    paragraph: str
    first: int
    last: int
    section: str | None


def section_at(text: str, suffix: str, line: int) -> tuple[str | None, int, int]:
    held = [cut for cut in cuts(text, suffix) if cut.line <= line]
    if not held:
        return (None, *lines_of(text, suffix, None, None))
    return (held[-1].title, *lines_of(text, suffix, held[-1].title, held[-1].line))


def _bounds(text: str, span: ClaimSpan) -> Span:
    lines = text.split("\n")
    start = line_start(lines, span["from_line"]) + span["from_col"]
    end = line_start(lines, span["to_line"]) + span["to_col"]
    chosen = text[start:end]
    start += len(chosen) - len(chosen.lstrip())
    end -= len(chosen) - len(chosen.rstrip())
    return (start, end) if start < end else (0, 0)


def _leading_cite(block: str, cites: list[Span], start: int) -> int:
    ends = (end for low, end in cites if low == start and block.startswith("[@", start))
    return max(ends, default=start)


def _sentences(block: str) -> list[Span]:
    cites, merged = citation_spans(block), []
    for start, end in sentences.spans(block):
        cite = _leading_cite(block, cites, start)
        if merged and cite > start:
            rest = block[cite:end]
            merged[-1] = (merged[-1][0], end if not _WORD.search(rest) else cite)
            start = cite + len(rest) - len(rest.lstrip())
        if start < end and not (merged and merged[-1][1] == end):
            merged.append((start, end))
    return merged


def _touched(lines: list[str], blocks: list[Block], chosen: Span) -> list[tuple[Block, Span]]:
    found = []
    for block in blocks:
        low = line_start(lines, block[0])
        high = line_start(lines, block[1]) + len(lines[block[1] - 1])
        if low < chosen[1] and chosen[0] < high:
            found.append((block, (max(low, chosen[0]), min(high, chosen[1]))))
    return found


def _refusal(place: Place, blocks: list[Block], chosen: Span) -> CannotRewrite | None:
    text, lines = place.text, place.text.split("\n")
    touched = _touched(lines, blocks, chosen)
    prose = all(place.in_one_paragraph(*c, span_at(text, *c)) for _, c in touched)
    single = place.in_one_paragraph(*chosen, span_at(text, *chosen))
    if not single and not (len(touched) > 1 and prose):
        return CannotRewrite(_STRUCTURE)
    quoted = any(_QUOTED.match(row) for (a, z, _), _ in touched for row in lines[a - 1 : z])
    if quoted and not place.latex:
        return CannotRewrite(_QUOTATION)
    return None if single else CannotRewrite(_ONE_PARAGRAPH)


def _widen(text: str, lines: list[str], block: Block, chosen: Span) -> Span:
    first, last, _ = block
    marker = _MARKER.match(lines[first - 1])
    base = line_start(lines, first) + (marker.end() if marker else 0)
    stop = line_start(lines, last) + len(lines[last - 1].rstrip())
    if max(chosen[0], base) >= chosen[1]:
        raise CannotRewrite(_NOTHING)
    found = [(base + a, base + b) for a, b in _sentences(text[base:stop])]
    return (
        next(a for a, b in found if b > chosen[0]),
        [b for a, b in found if a < chosen[1]][-1],
    )


def selected_at(draft: Path, text: str, span: ClaimSpan) -> Selected:
    start, end = _bounds(text, span)
    if start == end:
        raise CannotRewrite(_NOTHING)
    lines, span = text.split("\n"), span_at(text, start, end)
    section, first, last = section_at(text, draft.suffix, span["from_line"])
    blocks = _blocks.spans(lines)
    place = Place(draft, text, first, last, set())
    refusal = _refusal(place, blocks, (start, end))
    if refusal:
        raise refusal
    block = next(b for b in blocks if b[0] <= span["from_line"] and span["to_line"] <= b[1])
    low, high = _widen(text, lines, block, (start, end))
    quote = text[low:high]
    if len(quote) > MAX_TEXT:
        raise CannotRewrite("Select fewer words.")
    if len(quotes.find(text, quote)) > 1:
        raise CannotRewrite(_REPEATED)
    words = max(start, low)
    return Selected(
        text[words:end],
        quote,
        text[low:words],
        text[end:high],
        "\n".join(lines[block[0] - 1 : block[1]]),
        first,
        last,
        section,
    )


def again(draft: Path, text: str, held: Selected) -> Selected:
    found = quotes.find(text, held.quote)
    if not found:
        raise CannotRewrite(_CHANGED)
    solid = [
        at for at, char in enumerate(text[slice(*found[0])], found[0][0]) if not char.isspace()
    ]
    skipped, kept = (len("".join(part.split())) for part in (held.lead, held.words))
    low, high = solid[skipped], solid[skipped + kept - 1] + 1
    return selected_at(draft, text, span_at(text, low, high))


def whole(held: Selected, reply: str) -> str:
    return " ".join((held.lead + reply + held.trail).split())
