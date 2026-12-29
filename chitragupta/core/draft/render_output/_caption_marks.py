"""What a numbered table, figure and equation share: finding the references to one, and the two
mistakes an id can carry. How each is drawn stays in its own module.
"""

import re

from chitragupta.core.draft.render_output._markers import live


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def marks(pattern: "re.Pattern[str]", text: str) -> "list[tuple[str, int]]":
    """(id, 1-based line)."""
    return [(m.group("id"), line_of(text, m.start())) for m in pattern.finditer(text)]


def reused(ids: "list[str]", noun: str) -> "list[str]":
    return [
        f"`{each}` is declared by more than one {noun}"
        for each in sorted(set(ids))
        if ids.count(each) > 1
    ]


def undeclared(
    pattern: "re.Pattern[str]", text: str, latex: bool, ids: "list[str]", noun: str
) -> "list[str]":
    return [
        f"`{ref}` is referred to but no {noun} declares it"
        for ref in sorted({m.group("id") for m in live(pattern, text, latex)} - set(ids))
    ]
