"""The `python -m chitragupta.draft style` findings about equations.

Plain Python, like `style_tables.py`: an equation no sentence refers to
is issue 457's checkable half. Which equations to number is an authoring
judgement (WRITING-STANDARDS.md §12), not decidable here. Advisory, not
part of `_math.py`'s `MathMappingError` gate: an unreferenced equation
still renders. There is no caption or id companion; the nearest is
`EquationOrphanMarker`, a marker with no `<!-- math -->` block below it.
Marker syntax lives in `core/draft/render_output/_equation_captions.py`; `.tex`
fragments are out of scope, as for tables.

Fenced code is not blanked first, unlike tables and figures: an
equation's block is a fence, so blanking would erase every real one. A
tutorial showing equation markup as an example is therefore read as a
real equation; accepted, as no fence pattern avoids that.

`TexMathDelimiter` is the exception, scanning a blanked copy: `\\(…\\)`
and `\\[…\\]` are math only in a `.tex` draft. Pandoc's default
Markdown reader reads each backslash as an escape, so the pdf and the
webapp's Read view print the math as plain text.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate, style_elements
from chitragupta.core.draft.render_output import _equation_captions, _paths

RULES = {
    "orphan-marker": "chitragupta.EquationOrphanMarker",
    "duplicate-id": "chitragupta.EquationDuplicateId",
    "malformed-id": "chitragupta.EquationMalformedId",
    "unreferenced": "chitragupta.EquationUnreferenced",
    "unknown-ref": "chitragupta.EquationUnknownRef",
    "ref-outside-section": "chitragupta.EquationRefOutsideSection",
    "tex-delimiter": "chitragupta.TexMathDelimiter",
}

# One pair inside one paragraph: a blank line ends the search, so a lone
# escaped `\(` never pairs with a closer paragraphs away.
_PARAGRAPH_BODY = r"(?P<body>(?:[^\n]|\n(?![ \t]*\n))+?)"
_TEX_MATH = (
    (re.compile(r"(?<!\\)\\\(" + _PARAGRAPH_BODY + r"\\\)"), "$"),
    (re.compile(r"(?<!\\)\\\[" + _PARAGRAPH_BODY + r"\\\]"), "$$"),
)
# `\[sic\]` is the escaped bracket Markdown needs to keep text from
# reading as a link, so a bracket pair counts only with a math sign in it.
_MATH_SIGN_RE = re.compile(r"[\\_^=<>{}+]")


def _finding(rule: str, match: str, line: int, message: str) -> dict:
    """One finding in the shape `style_occurrences.group` merges, bound to `RULES`."""
    return style_elements.finding(RULES, rule, match, line, message)


def _orphaned(text: str) -> "list[dict]":
    """An `equation:` marker naming no `<!-- math -->` block directly
    below it, so nothing numbers it.

    Computed by subtraction from `_equation_captions.equations()`'s
    matches. Separate from `_equation_captions.warnings`, which is a bare
    render-time stderr line; this carries a §-anchor.
    """
    declared_starts = {m.start() for m in _equation_captions._EQUATION_ASCII_RE.finditer(text)}
    found = []
    for marker in _equation_captions._MARKER_RE.finditer(text):
        if marker.start() in declared_starts:
            continue
        eq_id = marker.group("id")
        found.append(
            _finding(
                "orphan-marker",
                eq_id,
                _equation_captions.line_of(text, marker.start()),
                f"`{eq_id}` names no `<!-- math -->` block directly below it, "
                "so nothing numbers it (docs/writing-standards/mathematics.md §12).",
            )
        )
    return found


def _tex_delimited(text: str) -> "list[dict]":
    """Every `\\(…\\)` or `\\[…\\]` pair pandoc would print as text."""
    prose = citation_gate._blank_code(text, prose_only=True)
    found = []
    for pattern, dollars in _TEX_MATH:
        for pair in pattern.finditer(prose):
            body = " ".join(pair.group("body").split())
            if dollars == "$$" and not _MATH_SIGN_RE.search(body):
                continue
            shown = " ".join(pair.group(0).split())
            found.append(
                _finding(
                    "tex-delimiter",
                    shown,
                    _equation_captions.line_of(text, pair.start()),
                    f"Write `{dollars}{body}{dollars}`, not `{shown}`: pandoc's "
                    "Markdown reader reads LaTeX's math delimiters as escaped "
                    "punctuation, so the pdf prints the math as plain text "
                    "(docs/writing-standards/mathematics.md §12).",
                )
            )
    return found


def findings(draft: Path) -> "list[dict]":
    """Every equation finding for `draft`, ordered by where it is."""
    # `render`'s own Markdown test, so a draft is checked and rendered
    # under the same contract.
    if draft.suffix.lower() not in _paths._MARKDOWN_SUFFIXES:
        return []
    # Not blanked: see the module docstring.
    text = draft.read_text(encoding="utf-8")
    equations = _equation_captions.equations(text)
    found = (
        _tex_delimited(text)
        + _orphaned(text)
        + style_elements.id_problems(RULES, equations, "equation", "eq")
        + style_elements.reference_problems(
            RULES,
            text,
            equations,
            _equation_captions.references(text),
            "equation",
            "docs/writing-standards/mathematics.md §12",
        )
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
