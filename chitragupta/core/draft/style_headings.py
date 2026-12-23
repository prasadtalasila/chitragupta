"""The `draft style` finding for a LaTeX chapter heading that states its own number, so the document
it is read into numbers it twice.

A Markdown draft is deliberately silent: the `--fragment` render drops the prefix, and reporting it
would authorise `agenda-reviser` to edit a heading doing its job.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate, style_elements
from chitragupta.core.draft.render_output import _paths
from chitragupta.core.draft.render_output._chapter_number import (
    CHAPTER_COMMAND,
    SELF_NUMBERED_TITLE,
)
from chitragupta.core.draft.render_output._tables import line_of

RULES = {
    "chapter-self-numbered": "chitragupta.ChapterSelfNumbered",
}

# Both are `_chapter_number`'s, imported so this check and the repair cannot drift apart.
_CHAPTER_RE = re.compile(rf"{CHAPTER_COMMAND}([^}}]*)\}}")


def findings(draft: Path) -> "list[dict]":
    if draft.suffix.lower() in _paths._MARKDOWN_SUFFIXES:
        return []
    text = draft.read_text(encoding="utf-8")
    # A chapter command in `verbatim` is a sample. Offsets are preserved, so the title is read back
    # from the original text.
    scannable = citation_gate._blank_code(text, latex=True)
    found = []
    for match in _CHAPTER_RE.finditer(scannable):
        title = text[match.start(1) : match.end(1)]
        if not SELF_NUMBERED_TITLE.match(title):
            continue
        # A title can wrap over lines, which would break the report's one-line shape.
        quoted = " ".join(title.split())[:60]
        found.append(
            style_elements.finding(
                RULES,
                "chapter-self-numbered",
                quoted,
                line_of(text, match.start()),
                f"`{quoted}` states its own chapter number or appendix letter. The "
                "document this fragment is `\\input` into numbers the chapter itself, so it "
                "is printed twice -- at the chapter opening and in the table "
                "of contents. Drop the prefix and leave the number to the "
                "enclosing document (WRITING-STANDARDS.md §15).",
            )
        )
    return found
