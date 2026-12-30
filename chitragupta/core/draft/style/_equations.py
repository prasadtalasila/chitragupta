"""The `draft style` findings about equations. Advisory: an unreferenced equation still renders.

Fenced code is not blanked first, unlike tables and figures: an equation's block is a fence.
`TexMathDelimiter` is the exception, since backslash delimiters are math only in a `.tex` draft and
pandoc's Markdown reader prints them as plain text.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.style import _elements, quotes as style_quotes
from chitragupta.core.draft.render_output import MARKDOWN_SUFFIXES, _equation_captions

RULES = {
    "orphan-marker": "chitragupta.EquationOrphanMarker",
    "duplicate-id": "chitragupta.EquationDuplicateId",
    "malformed-id": "chitragupta.EquationMalformedId",
    "unreferenced": "chitragupta.EquationUnreferenced",
    "unknown-ref": "chitragupta.EquationUnknownRef",
    "ref-outside-section": "chitragupta.EquationRefOutsideSection",
    "tex-delimiter": "chitragupta.TexMathDelimiter",
}

# One pair inside one paragraph, so a lone escaped `\(` never pairs with a closer paragraphs away.
_PARAGRAPH_BODY = r"(?P<body>(?:[^\n]|\n(?![ \t]*\n))+?)"
_TEX_MATH = (
    (re.compile(r"(?<!\\)\\\(" + _PARAGRAPH_BODY + r"\\\)"), "$"),
    (re.compile(r"(?<!\\)\\\[" + _PARAGRAPH_BODY + r"\\\]"), "$$"),
)
# `\[sic\]` is the escaped bracket Markdown needs to keep text from reading as a link, so a bracket
# pair counts only with a math sign in it.
_MATH_SIGN_RE = re.compile(r"[\\_^=<>{}+]")


def _finding(rule: str, match: str, line: int, message: str, repair: str = "edit") -> dict:
    return _elements.finding(RULES, rule, match, line, message, repair)


def _orphaned(text: str) -> "list[dict]":
    """An `equation:` marker with no `<!-- math -->` block directly below it, so nothing numbers it.
    Computed by subtraction from `_equation_captions.equations()`'s matches.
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
    prose = citation_gate._blank_code(text, prose_only=True)
    quotes = style_quotes.spans(prose, latex=False)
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
                    # Still reported in a quotation: the pdf prints it as plain text there too.
                    repair="review" if style_quotes.inside(pair.start(), quotes) else "edit",
                )
            )
    return found


def findings(draft: Path) -> "list[dict]":
    # `render`'s own Markdown test, so a draft is checked and rendered under the same contract.
    if draft.suffix.lower() not in MARKDOWN_SUFFIXES:
        return []
    # Not blanked: see the module docstring.
    text = draft.read_text(encoding="utf-8")
    equations = _equation_captions.equations(text)
    found = (
        _tex_delimited(text)
        + _orphaned(text)
        + _elements.id_problems(RULES, equations, "equation", "eq")
        + _elements.reference_problems(
            RULES,
            text,
            equations,
            _equation_captions.references(text),
            "equation",
            "docs/writing-standards/mathematics.md §12",
        )
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
