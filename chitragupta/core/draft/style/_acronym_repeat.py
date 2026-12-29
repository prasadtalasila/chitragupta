"""The `python -m chitragupta.draft style` finding for an acronym expanded a
second time, which WRITING-STANDARDS.md §2 forbids. Vale's `Acronyms` covers
only the first use.

Advisory (`repair="review"`): an abstract and the body may each expand one
on purpose.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.style import _elements, quotes as style_quotes
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.draft.style._acronym_case import _prose

RULES = {"acronym-repeat": "chitragupta.AcronymRepeat"}

# Any letter, so a capital outside ASCII counts; `findings` keeps only the upper-case ones.
_ACRONYM = re.compile(r"\(([^\W\d_]{2,6})\)")
_LOOK_BACK = 200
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


def findings(draft: Path) -> list[dict]:
    """One finding per acronym, at its second expansion, however the two
    are worded. Quoted words are the source's, so a repeat inside them
    stands."""
    text = _prose(draft)
    quotes = style_quotes.spans(text, latex=citation_gate.is_latex(draft))
    first: dict[str, int] = {}
    found: dict[str, dict] = {}
    for match in _ACRONYM.finditer(text):
        acronym = match.group(1)
        written = _expansion(text[max(0, match.start() - _LOOK_BACK) : match.start()], acronym)
        if not acronym.isupper() or written is None or acronym in found:
            continue
        line = line_of(text, match.start())
        if acronym not in first:
            first[acronym] = line
            continue
        if style_quotes.inside(match.start(), quotes):
            continue
        message = (
            f"'{written} ({acronym})' expands {acronym} again; line {first[acronym]} already "
            f"did. Write {acronym} alone (WRITING-STANDARDS.md §2)."
        )
        found[acronym] = _elements.finding(
            RULES, "acronym-repeat", f"{written} ({acronym})", line, message, "review"
        )
    return list(found.values())
