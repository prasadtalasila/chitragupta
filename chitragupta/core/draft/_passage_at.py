"""Which parsed passage a selection on a PDF page belongs to: by its place, then by its words.

Points and boxes are PDF points from the page's bottom-left corner, as a parse records them.
"""

from collections.abc import Sequence
from typing import Literal, TypedDict

from chitragupta.core.draft._flat_text import SLIVER, flatten, strip_markers

Point = tuple[float, float]
Selection = Literal["one", "several", "none"]
Found = tuple[Selection, int | None]

# A glyph's rectangle and the parser's box differ by about this much.
MARGIN = 2.0
ENOUGH = 0.6


class OnPage(TypedDict):
    page: int | None
    text: str


def _holds(box: Sequence[float], point: Point) -> bool:
    left, top, right, bottom = box
    low, high = sorted((top, bottom))
    x, y = point
    return left - MARGIN <= x <= right + MARGIN and low - MARGIN <= y <= high + MARGIN


def _area(box: Sequence[float]) -> float:
    return abs((box[2] - box[0]) * (box[1] - box[3]))


def _holder(boxes: dict[int, Sequence[float]], point: Point) -> int | None:
    held = [index for index, box in boxes.items() if _holds(box, point)]
    return min(held, key=lambda index: _area(boxes[index]), default=None)


def _by_words(passages: Sequence[OnPage], page: int, words: str | None) -> Found:
    needle = flatten(strip_markers(words or ""))
    if len(needle) < SLIVER:
        return "none", None
    held = [
        index
        for index, passage in enumerate(passages)
        if passage["page"] == page and needle in flatten(strip_markers(passage["text"]))
    ]
    return ("one", held[0]) if len(held) == 1 else ("none", None)


def passage_at(
    passages: Sequence[OnPage],
    boxes: Sequence[Sequence[float] | None],
    page: int,
    at: Sequence[Point],
    words: str | None,
) -> Found:
    known = {
        index: box
        for index, (passage, box) in enumerate(zip(passages, boxes, strict=True))
        if box is not None and passage["page"] == page
    }
    held = [index for point in at if (index := _holder(known, point)) is not None]
    if len(set(held)) > 1:
        return "several", None
    if held and len(held) >= ENOUGH * len(at):
        return "one", held[0]
    return _by_words(passages, page, words)
