"""The `draft style` findings about figures. A `.tex` fragment is out of scope. There is no id
finding: a marker's id is its base name, so it always has one.
"""

from pathlib import Path

from chitragupta.core.draft.style import _captions, _elements
from chitragupta.core.markup import structure
from chitragupta.core.draft.render_output import (
    FIGURE_MARKER_MD_RE,
    MARKDOWN_SUFFIXES,
    _figure_captions,
    _tables,
)

RULES = {
    "no-caption": "chitragupta.FigureNoCaption",
    "duplicate-id": "chitragupta.FigureDuplicateId",
    "malformed-id": "chitragupta.FigureMalformedId",
    "unreferenced": "chitragupta.FigureUnreferenced",
    "unknown-ref": "chitragupta.FigureUnknownRef",
    "ref-outside-section": "chitragupta.FigureRefOutsideSection",
    "caption-interprets": "chitragupta.CaptionInterprets",
}


def _finding(rule: str, match: str, line: int, message: str) -> dict:
    return _elements.finding(RULES, rule, match, line, message)


def _uncaptioned(text: str, figures: "list[_figure_captions.Figure]") -> "list[dict]":
    """Computed by subtraction from `_figure_captions.figures()`'s pairs, so the marker syntax is
    never copied.
    """
    captioned = {figure.line for figure in figures}
    found = []
    for match in FIGURE_MARKER_MD_RE.finditer(text):
        line = _tables.line_of(text, match.start())
        if line in captioned:
            continue
        found.append(
            _finding(
                "no-caption",
                _figure_captions._figure_id(match.group(1)),
                line,
                "this figure has no caption. Put one on the line directly "
                "below the marker: a figure the reader meets without one "
                "carries no number and nothing can refer to it "
                "(docs/writing-standards/figures.md §10).",
            )
        )
    return found


def findings(draft: Path) -> "list[dict]":
    # `render`'s own Markdown test, so a draft is checked and rendered under the same contract.
    if draft.suffix.lower() not in MARKDOWN_SUFFIXES:
        return []
    # Blanked in place, so a tutorial's example figure markup is not read as a real figure and line
    # numbers stay true.
    source = draft.read_text(encoding="utf-8")
    text = structure.code_blanked(source)
    figures = _figure_captions.figures(text)
    found = (
        _uncaptioned(text, figures)
        + _elements.id_problems(RULES, figures, "figure", "fig")
        + _elements.reference_problems(
            RULES,
            source,
            figures,
            _figure_captions.references(text),
            "figure",
            "docs/writing-standards/figures.md §10",
        )
        + _captions.caption_problems(
            RULES, figures, "figure", "docs/writing-standards/figures.md §10"
        )
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
