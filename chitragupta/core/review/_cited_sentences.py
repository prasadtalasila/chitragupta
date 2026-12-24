"""Each citing sentence once, with its citekeys, their Source cards and where each is written."""

from typing import TypedDict

from chitragupta.core.review._citing import Citing
from chitragupta.core.review._claim_span import ClaimSpan, span_at
from chitragupta.core.review._sources_cards import SourceCard


# Lines from 1, columns from 0 in characters, `to_col` past the last one; a key never spans a line.
class CitedPlace(TypedDict):
    line: int
    from_col: int
    to_col: int


class CitedKey(TypedDict):
    citekey: str
    # The Source card's `key`.
    card: str
    places: list[CitedPlace]


class CitedSentence(TypedDict):
    span: ClaimSpan
    citekeys: list[CitedKey]


def _places(text: str, each: Citing) -> list[CitedPlace]:
    spans = [span_at(text, place.start, place.end) for place in each.places]
    return [
        CitedPlace(line=at["from_line"], from_col=at["from_col"], to_col=at["to_col"])
        for at in spans
    ]


def cited_sentences(text: str, found: list[Citing], cards: list[SourceCard]) -> list[CitedSentence]:
    """`found` and `cards` in the same order; a sentence's entries need not be adjacent in it."""
    grouped: dict[tuple[int, int], CitedSentence] = {}
    for each, card in zip(found, cards, strict=True):
        sentence = grouped.setdefault(each.sentence, CitedSentence(span=each.span, citekeys=[]))
        sentence["citekeys"].append(
            CitedKey(citekey=each.citekey, card=card["key"], places=_places(text, each))
        )
    return list(grouped.values())
