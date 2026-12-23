"""The caption check tables and figures share. Whether a caption interprets is a judgement, so a hit
is a `review` finding.
"""

import re

from chitragupta.core.draft import style_elements

EVALUATIVE = ("shows that", "demonstrates", "outperforms", "better", "clearly", "significant")

_EVALUATIVE_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(phrase) for phrase in EVALUATIVE) + r")(?!\w)",
    re.IGNORECASE,
)


def interprets(caption: str) -> "str | None":
    match = _EVALUATIVE_RE.search(caption)
    return match.group(0) if match else None


def caption_problems(
    rules: "dict[str, str]", elements: list, noun: str, standards_anchor: str
) -> "list[dict]":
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
                f'this {noun}\'s caption says "{phrase}", which is an '
                f"interpretation. Describe what the {noun} holds and put "
                f"what it means in the sentence that introduces it "
                f"({standards_anchor}).",
                repair="review",
            )
        )
    return found
