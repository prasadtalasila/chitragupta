"""The `python -m chitragupta.draft style` finding for an acronym expanded a
second time, which WRITING-STANDARDS.md §2 forbids. Vale's `Acronyms` covers
only the first use.

Advisory (`repair="review"`): an abstract and the body may each expand one
on purpose.
"""

import re
from pathlib import Path

from chitragupta.core import quote_spans
from chitragupta.core.draft import style_elements
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.draft.style_acronym_case import _prose
from chitragupta.core.draft.style_quotes import LATEX_QUOTED

RULES = {"acronym-repeat": "chitragupta.AcronymRepeat"}

_ACRONYM = re.compile(r"\(([A-Z]{2,6})\)")
_LOOK_BACK = 200
_BLOCK_QUOTE = re.compile(r"^[ \t]*>.*$", re.MULTILINE)
# Up to eight words. A blank line, a table cell or punctuation ends the
# phrase; a hard wrap does not.
_WORDS_BEFORE = re.compile(r"(?:\b[^\W\d_][\w'-]*(?:[ \t]+|[ \t]*\n[ \t]*)){2,8}\Z")


def _expansion(before: str, acronym: str) -> str | None:
    """The words ending `before` that `acronym` abbreviates: one per letter,
    else the shortest run of two or more, starting with its first letter.
    `None` when there is none: `Part (II)` expands nothing."""
    phrase = _WORDS_BEFORE.search(before)
    words = phrase.group().split() if phrase else []
    for start in [len(words) - len(acronym), *range(len(words) - 2, -1, -1)]:
        if start >= 0 and words[start][0].upper() == acronym[0]:
            return " ".join(words[start:])
    return None


def _quotes(text: str) -> list[tuple[int, int]]:
    """Quoted words are the source's, so a repeat inside them stands."""
    spans = [match.span() for match in LATEX_QUOTED.finditer(text)]
    spans += [match.span() for match in _BLOCK_QUOTE.finditer(text)]
    return spans + list(quote_spans.double_quoted(text))


def findings(draft: Path) -> list[dict]:
    """One finding per acronym, at its second expansion, however the two
    are worded."""
    text = _prose(draft)
    quotes = _quotes(text)
    first: dict[str, int] = {}
    found: dict[str, dict] = {}
    for match in _ACRONYM.finditer(text):
        acronym = match.group(1)
        written = _expansion(text[max(0, match.start() - _LOOK_BACK) : match.start()], acronym)
        if written is None or acronym in found:
            continue
        line = line_of(text, match.start())
        if acronym not in first:
            first[acronym] = line
            continue
        if any(start <= match.start() < end for start, end in quotes):
            continue
        message = (
            f"'{written} ({acronym})' expands {acronym} again; line {first[acronym]} already "
            f"did. Write {acronym} alone (WRITING-STANDARDS.md §2)."
        )
        found[acronym] = style_elements.finding(
            RULES, "acronym-repeat", f"{written} ({acronym})", line, message, "review"
        )
    return list(found.values())
