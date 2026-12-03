"""The caption check `style_tables.py` and `style_figures.py` share.

A caption says what the reader is looking at; what it means belongs in the
sentence that introduces it (WRITING-STANDARDS.md §10 and §13). Whether a
caption interprets is a judgement, so a hit is a `review` finding.
"""

import re

from chitragupta.core.draft import style_elements

EVALUATIVE = ("shows that", "demonstrates", "outperforms", "better", "clearly", "significant")

_EVALUATIVE_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(phrase) for phrase in EVALUATIVE) + r")(?!\w)",
    re.IGNORECASE,
)


def interprets(caption: str) -> "str | None":
    """The first evaluative phrase in `caption`, or None."""
    match = _EVALUATIVE_RE.search(caption)
    return match.group(0) if match else None


def caption_problems(
    rules: "dict[str, str]", elements: list, noun: str, standards_anchor: str
) -> "list[dict]":
    """One finding per caption that interprets instead of describing."""
    found = []
    for element in elements:
        phrase = interprets(element.caption)
        if phrase is None:
            continue
        found.append(
            style_elements.finding(
                rules,
                "caption-interprets",
                phrase,
                element.line,
                f"this {noun}'s caption says \"{phrase}\", which is an "
                f"interpretation. Describe what the {noun} holds and put "
                f"what it means in the sentence that introduces it "
                f"({standards_anchor}).",
                repair="review",
            )
        )
    return found
