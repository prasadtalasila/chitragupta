"""One comment of a round of feedback: whether it may be shown, and what a person is warned of. A
comment naming a citekey the ledger does not hold is never shown, however the key is written.
"""

import hashlib
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.draft import citation_gate, quotes
from chitragupta.core.draft.authorship._units import WORD, units
from chitragupta.core.draft.style_edits import citation_spans
from chitragupta.core.markup.structure import HASH_LINE
from chitragupta.core.review import _blocks
from chitragupta.core.review._claim_span import ClaimSpan, span_at

Kind = Literal["question", "note", "rewrite"]
KINDS = ("question", "note", "rewrite")

_STARTS_A_BLOCK = re.compile(
    rf"{HASH_LINE}|"
    r"[|>]|```|~~~|\$\$|---|===|\*\*\*|___|[-*+:]\s|\d+[.)]\s|<[A-Za-z/!]|\[\^[^\]]+\]:"
)
_TEX_STRUCTURE = re.compile(
    r"\\(?:begin|end|item|input|include|chapter|(?:sub){0,2}section|paragraph)\b"
)
_SETEXT_UNDERLINE = re.compile(r"\s*(?:=+|-+)\s*$")
_TEX_COMMENT = re.compile(r"(?<!\\)%")
_TEX_INERT = re.compile(r"\\.|%[^\n]*", re.DOTALL)
_TEX_TABLE = re.compile(r"\\begin\{(tabular|tabularx|longtable)(\*?)\}.*?\\end\{\1\2\}", re.DOTALL)
# A key no citation marks: in backticks, or bare in the text.
_KEY_SHAPED = re.compile(r"(?<![\w@])[A-Za-z][\w:-]*_(?:(?:19|20)\d\d[a-z]?|nodate)(?!\w)")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


class FeedbackComment(TypedDict):
    id: str
    kind: Kind
    line: int
    span: ClaimSpan
    # The draft's own words, line breaks included.
    quote: str
    text: str
    warnings: list[str]


class Said(TypedDict):
    """A comment as the agent wrote it."""

    kind: Kind
    quote: str
    text: str


class LeftOut(ValueError):
    """Why a comment is not shown."""


class CitesAnother(LeftOut):
    def __init__(self, citekey: str) -> None:
        super().__init__(f"its rewrite cites {citekey}, which the section does not cite.")
        self.citekey = citekey


def _comment_id(kind: str, quote: str, text: str) -> str:
    folded = "\x00".join(" ".join(part.split()) for part in (kind, quote, text))
    return hashlib.sha256(folded.encode("utf-8")).hexdigest()[:8]


def _keys(text: str, latex: bool) -> list[str]:
    return citation_gate.extract_citekeys_from_line(text, latex=latex)


def named(text: str) -> list[str]:
    """In either format's citation or in none."""
    plain = text.replace("\\_", "_")
    found = [*_keys(text, False), *_keys(text, True), *_KEY_SHAPED.findall(plain)]
    return list(dict.fromkeys(found))


def without_citations(text: str) -> str:
    # The spans overlap: blanked at their own length, or one would eat the words after another.
    for start, end in citation_spans(text):
        text = text[:start] + " " * (end - start) + text[end:]
    return text


def _numbers(text: str) -> list[str]:
    return list(dict.fromkeys(_NUMBER.findall(without_citations(text))))


@dataclass(frozen=True)
class Place:
    draft: Path
    text: str
    first: int
    last: int
    citable: set[str]
    # Citekeys a rewrite may cite besides the section's.
    also: frozenset[str] = frozenset()

    @property
    def latex(self) -> bool:
        return citation_gate.is_latex(self.draft)

    @cached_property
    def _lines(self) -> list[str]:
        return self.text.split("\n")

    @cached_property
    def _not_prose(self) -> list[tuple[int, int]]:
        found = [(u.start, u.end) for u in units(self.text, self.latex) if u.kind != WORD]
        tables = _TEX_TABLE.finditer(self.text) if self.latex else ()
        return found + [match.span() for match in tables]

    @cached_property
    def _read(self) -> str:
        """Offsets kept."""
        return citation_gate._blank_code(self.text, latex=self.latex, prose_only=True)  # pylint: disable=protected-access

    @cached_property
    def _blocks(self) -> list[tuple[int, int, str]]:
        return _blocks.spans(self._lines)

    @cached_property
    def cited(self) -> set[str]:
        found = citation_gate.extract_citekeys(self.text, latex=self.latex)
        return {key for line, key in found if self.first <= line <= self.last}

    @cached_property
    def numbers(self) -> set[str]:
        return set(_numbers("\n".join(self._lines[self.first - 1 : self.last])))

    def in_one_paragraph(self, start: int, end: int, span: ClaimSpan) -> bool:
        if any(start < high and low < end for low, high in self._not_prose):
            return False
        if not self._read[start:end].strip():
            return False
        held = [b for b in self._blocks if b[0] <= span["from_line"] and span["to_line"] <= b[1]]
        if not held:
            return False
        block = self._lines[held[0][0] - 1 : held[0][1]]
        if any(map(_SETEXT_UNDERLINE.match, block[1:])):
            return False
        item = _blocks.LIST_ITEM.match(block[0]) or block[0].lstrip().startswith("\\item")
        return bool(item) or _blocks._is_plain_paragraph(block)  # pylint: disable=protected-access


def _placed(quote: str, place: Place) -> tuple[int, int, ClaimSpan]:
    found = quotes.find(place.text, quote)
    if not found:
        raise LeftOut("its quote is not in the draft as written.")
    if len(found) > 1:
        raise LeftOut(f"its quote is in the draft {len(found)} times; quote more of the sentence.")
    (start, end) = found[0]
    span = span_at(place.text, start, end)
    if span["from_line"] < place.first or span["to_line"] > place.last:
        raise LeftOut("its quote is outside the section.")
    if not place.in_one_paragraph(start, end, span):
        raise LeftOut("its quote is not words of one paragraph.")
    return start, end, span


def _unpaired(text: str) -> tuple[int, int]:
    """How many braces of `text` close, and open, without their pair in it."""
    closing = opening = 0
    for char in _TEX_INERT.sub("", text):
        if char == "{":
            opening += 1
        elif char == "}" and opening:
            opening -= 1
        elif char == "}":
            closing += 1
    return closing, opening


def _check_rewrite(quote: str, text: str, place: Place) -> None:
    for key in named(text):
        if key not in place.cited and key not in place.also:
            raise CitesAnother(key)
    if text == " ".join(quote.split()):
        raise LeftOut("its rewrite changes nothing.")
    if _STARTS_A_BLOCK.match(text) or _TEX_STRUCTURE.search(text):
        raise LeftOut(
            "its rewrite starts a heading, list, table or code block, or holds LaTeX structure."
        )
    if place.latex and _TEX_COMMENT.search(text):
        raise LeftOut("its rewrite holds a % that would start a LaTeX comment.")
    if place.latex and _unpaired(text) != _unpaired(quote):
        raise LeftOut("its rewrite leaves a LaTeX brace without its pair.")


def _warnings(quote: str, text: str, place: Place) -> Iterator[str]:
    lost = Counter(_keys(quote, place.latex)) - Counter(_keys(text, place.latex))
    for key in lost:
        yield f"Drops the citation [@{key}]"
    for number in _numbers(text):
        if number not in place.numbers:
            yield f"Adds the number {number}"


def checked(said: Said, place: Place) -> FeedbackComment:
    """Raises `LeftOut` when `said` may not be shown."""
    start, end, span = _placed(said["quote"], place)
    quote, text = place.text[start:end], said["text"].strip()
    for key in named(text):
        if key not in place.citable:
            raise LeftOut(f"it names {key}, which is not a parsed paper in the ledger.")
    warnings: list[str] = []
    if said["kind"] == "rewrite":
        text = " ".join(text.split())
        _check_rewrite(quote, text, place)
        warnings = list(_warnings(quote, text, place))
    return FeedbackComment(
        id=_comment_id(said["kind"], quote, text),
        kind=said["kind"],
        line=span["from_line"],
        span=span,
        quote=quote,
        text=text,
        warnings=warnings,
    )
