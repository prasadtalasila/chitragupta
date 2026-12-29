"""The `draft style` finding for a LaTeX chapter heading that states its own number, so the document
it is read into numbers it twice.

A Markdown draft is deliberately silent: the `--fragment` render drops the prefix, and reporting it
would authorise `agenda-reviser` to edit a heading doing its job.
"""

from pathlib import Path

from chitragupta.core.draft import citation_gate, style_elements
from chitragupta.core.draft.render_output import _paths
from chitragupta.core.draft.render_output._chapter_number import SELF_NUMBERED_TITLE
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.markup import structure

RULES = {
    "chapter-self-numbered": "chitragupta.ChapterSelfNumbered",
}


def findings(draft: Path) -> "list[dict]":
    if draft.suffix.lower() in _paths._MARKDOWN_SUFFIXES:
        return []
    text = draft.read_text(encoding="utf-8")
    # A chapter command in `verbatim` is a sample. Offsets are preserved, so the title is read back
    # from the original text.
    scannable = citation_gate._blank_code(text, latex=True)
    found = []
    for heading in structure.chapters(scannable, latex=True):
        # Up to the first brace, which is as much as the report shows.
        title = text[heading.start : heading.end].split("}")[0]
        if not SELF_NUMBERED_TITLE.match(title):
            continue
        # A title can wrap over lines, which would break the report's one-line shape.
        quoted = " ".join(title.split())[:60]
        found.append(
            style_elements.finding(
                RULES,
                "chapter-self-numbered",
                quoted,
                line_of(text, heading.at),
                f"`{quoted}` states its own chapter number or appendix letter. The "
                "document this fragment is `\\input` into numbers the chapter itself, so it "
                "is printed twice -- at the chapter opening and in the table "
                "of contents. Drop the prefix and leave the number to the "
                "enclosing document (WRITING-STANDARDS.md §15).",
            )
        )
    return found
