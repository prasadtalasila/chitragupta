"""Which of a paper's indexed figures a piece of its own text references.

Reads `Fig. 3`, `Figs. 5 and 6`, `Figures 2-4`, `FIGURE 7`, `Fig. 4(b)` and
`Fig. 14.3`, and resolves each number against the caption numbers in
`<citekey>.figures.json`. A number no caption carries is reported, never
guessed.
"""

import re
from typing import Literal, TypedDict

from chitragupta.core.draft import draft_figures

_RANGE_CAP = 20

_KEYWORD = r"\b(?:fig(?:ure)?s?)\b\.?"
_NUMBER = r"\d+(?:\.\d+)?"
_ITEM = rf"{_NUMBER}(?:[a-z]\b|\([a-z]\))?"
_SEPARATOR = r"\s*(?:,\s*(?:and\s+)?|and|&|[-–])\s*"
_REFERENCE = re.compile(rf"{_KEYWORD}\s*{_ITEM}(?:{_SEPARATOR}{_ITEM})*", re.IGNORECASE)
_PARTS = re.compile(
    rf"(?P<sep>{_SEPARATOR})?(?P<number>{_NUMBER})(?:(?P<letter>[a-z])\b|\((?P<paren>[a-z])\))?",
    re.IGNORECASE,
)
_CAPTION = re.compile(rf"\s*{_KEYWORD}\s*(?P<number>\d+(?:\.\d+)?)", re.IGNORECASE)


class FigureRef(TypedDict):
    number: str
    panel: str | None
    raw: str


class FigureRefs(TypedDict):
    status: Literal["indexed", "not_indexed"]
    cites: list[str]
    unresolved: list[str]


def _too_far(start: str, end: str) -> bool:
    return "." not in start + end and int(end) - int(start) > _RANGE_CAP


def _between(start: str, end: str, budget: int) -> list[str] | None:
    """The numbers after `start` up to `end`, at most `budget` of them,
    bounded before they are built: a range's end is untrusted text."""
    if "." in start or "." in end or int(end) <= int(start):
        return None
    return [str(n) for n in range(int(start) + 1, min(int(end), int(start) + budget) + 1)]


def _items(match: re.Match) -> list[FigureRef]:
    text = match.group(0)
    keyword = re.match(rf"{_KEYWORD}\s*", text, re.IGNORECASE)
    head = text[: keyword.end()]
    found: list[FigureRef] = []
    for part in _PARTS.finditer(text, keyword.end()):
        sep = part.group("sep") or ""
        number = part.group("number")
        ranged = bool(found) and sep.strip() in ("-", "\u2013")
        if ranged and _too_far(found[-1]["number"], number):
            # `Fig. 2 - 2020 data` is a figure and a year, not 2019 figures.
            continue
        between = _between(found[-1]["number"], number, _RANGE_CAP - len(found)) if ranged else None
        if between:
            found.extend(FigureRef(number=n, panel=None, raw=f"{head}{n}") for n in between[:-1])
            if between[-1] != number:
                found.append(FigureRef(number=between[-1], panel=None, raw=f"{head}{between[-1]}"))
                break
        panel = part.group("letter") or part.group("paren")
        raw = f"{head}{part.group(0)[len(sep) :]}"
        found.append(FigureRef(number=number, panel=panel.lower() if panel else None, raw=raw))
        if len(found) >= _RANGE_CAP:
            break
    return found


def references(text: str) -> list[FigureRef]:
    """Every figure `text` references, in order, a repeated number once."""
    seen: set[str] = set()
    found: list[FigureRef] = []
    for match in _REFERENCE.finditer(text):
        for ref in _items(match):
            if ref["number"] not in seen:
                seen.add(ref["number"])
                found.append(ref)
    return found


def caption_number(caption: str | None) -> str | None:
    """The figure number a caption opens with, or None."""
    match = _CAPTION.match(caption or "")
    return match.group("number") if match else None


class Resolver:
    """Resolves references, reading each citekey's figure index once."""

    def __init__(self) -> None:
        self._indexes: dict[str, dict[str, str] | None] = {}

    def _numbered(self, citekey: str) -> dict[str, str] | None:
        if citekey not in self._indexes:
            try:
                records, _reason = draft_figures.figures(citekey)
            except (KeyError, draft_figures.FigureIndexError):
                # One paper's missing row or tampered index must not
                # sink a search over all of them.
                records = None
            if records is None:
                self._indexes[citekey] = None
            else:
                numbered: dict[str, tuple[int, str]] = {}
                for record in records:
                    number = caption_number(record.get("caption"))
                    page = record.get("page") or 0
                    if number and (number not in numbered or page < numbered[number][0]):
                        numbered[number] = (page, record["cite"])
                self._indexes[citekey] = {n: cite for n, (_, cite) in numbered.items()}
        return self._indexes[citekey]

    def resolve(self, citekey: str, text: str) -> FigureRefs:
        numbered = self._numbered(citekey)
        if numbered is None:
            return FigureRefs(status="not_indexed", cites=[], unresolved=[])
        cites: list[str] = []
        unresolved: list[str] = []
        for ref in references(text):
            cite = numbered.get(ref["number"])
            if cite is None:
                unresolved.append(ref["raw"])
            else:
                cites.append(cite)
        return FigureRefs(status="indexed", cites=cites, unresolved=unresolved)


def resolve(citekey: str, text: str) -> FigureRefs:
    """`text`'s references resolved against `citekey`'s figure index."""
    return Resolver().resolve(citekey, text)
