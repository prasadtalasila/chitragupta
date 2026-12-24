"""The markers that open a skeleton's entries, and what is near enough to one to ask about.

A point missed in silence is recorded as cut and never written again, so whatever a person may have
meant as a marker is found, however it is typed.
"""

import re
from collections.abc import Iterator
from typing import Literal, get_args

Kind = Literal[
    "point",
    "figure",
    "table",
    "example",
    "exercise",
    "gap",
    "result",
    "serves",
    "not_grounded",
    "unused_pick",
]

LABELS: dict[str, Kind] = dict(
    zip(
        (
            "Point",
            "Figure idea",
            "Table idea",
            "Worked example",
            "Exercise",
            "Gap",
            "Your result",
            "Serves",
            "Not grounded",
            "Unused pick",
        ),
        get_args(Kind),
        strict=True,
    )
)
_NAMES = "|".join(LABELS)
_MD_MARKER = re.compile(rf"^ {{0,3}}\*\*({_NAMES}):\*\*(.*)$")
_TEX_MARKER = re.compile(rf"^\s*(?:\\noindent\s*)?\\textbf\{{({_NAMES}):\}}(.*)$")

# Python's `\s` holds the non-breaking spaces; the rest print nothing and are pasted unseen.
_SPACE = r"[\s\u00ad\u200b\u2060\ufeff]"
_LOOSE = "|".join(name.replace(" ", f"{_SPACE}+") for name in LABELS)
# Possessive where two parts could share a run of text: matched in every split, a long one hangs.
# `Exercise 3 (Objective 1, easy)` is how finished prose names one.
_NAME = rf"(?P<name>{_LOOSE})s?(?P<numbered>{_SPACE}*(?:\d++|\([^()]*+\)))*+"
_COLON = rf"(?:{_SPACE}|[*_}}\]]|</?\w+>)*[:：]"
_MARKUP = rf"(?:\*{{2,3}}|(?<!\w)[*_]{{1,3}}|<\w+>|\\[A-Za-z]++\*?{_SPACE}*+\{{?){_SPACE}*+"
_LIST_OR_QUOTE = (
    rf"(?:{_SPACE}|[->*_+|~\"'{{\[\]•·–—“‘]|\(?\w{{1,3}}[.)]"
    rf"|\[\^[^\]]*\]:|</?\w+>|\\label\{{[^}}]*\}}|\\[A-Za-z]++)*"
)
_BOLD = re.compile(rf"{_MARKUP}{_NAME}{_COLON}", re.IGNORECASE)
_LEADING = re.compile(rf"^{_LIST_OR_QUOTE}{_NAME}{_COLON}", re.IGNORECASE)
_NO_COLON = re.compile(
    rf"^{_LIST_OR_QUOTE}(?<=[*_{{>]){_NAME}(?:{_SPACE}|[-.;,–—])*(?:[*_}}]|</)",
    re.IGNORECASE,
)

_KIND_OF = {name.replace(" ", "").casefold(): kind for name, kind in LABELS.items()}
_NUMBERED_IN_PROSE: frozenset[Kind] = frozenset({"example", "exercise"})


def folded(text: str) -> str:
    return " ".join(text.split())


def marker(line: str, latex: bool) -> tuple[Kind, str] | None:
    found = (_TEX_MARKER if latex else _MD_MARKER).match(line)
    return (LABELS[found.group(1)], folded(found.group(2))) if found else None


def opens(line: str) -> bool:
    """Whether a line starts like a marker, so the entry above does not swallow it."""
    return bool(_LEADING.match(line) or _NO_COLON.match(line))


def inside(line: str, start: int = 0) -> int | None:
    """Where a marker in bold, or another markup, is at or after `start`."""
    found = _BOLD.search(line, start)
    return found.start() if found else None


def left_in(line: str) -> Iterator[Kind]:
    """The markers that finished prose would not hold: in it, `**Exercise 3:**` is a name and a
    wrapped line may start with `point:`.
    """
    leading = _LEADING.match(line)
    found = [*_BOLD.finditer(line)]
    if leading and leading.group("name")[0].isupper():
        found.append(leading)
    for one in found:
        kind = _KIND_OF[re.sub(rf"{_SPACE}+", "", one.group("name")).casefold()]
        if not (one.group("numbered") and kind in _NUMBERED_IN_PROSE):
            yield kind
