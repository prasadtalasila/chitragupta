"""The `python -m chitragupta.draft style` finding about a body section
that uses none of the author's key terms (WRITING-STANDARDS.md §3).

The terms are `scope.md`'s `key_terms` field; none recorded means no
findings. A person decides: a section may rightly stand apart.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate, style_elements
from chitragupta.core.draft.dossier._argument import argument_fields
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.references_section import REFERENCE_TITLE

RULES = {"key-terms-absent": "chitragupta.KeyTermsAbsent"}

_HEADING = re.compile(r"^(?P<marks>#{2,6})[ \t]+(?P<title>\S.*?)[ \t]*$", re.MULTILINE)
_ANY_HEADING = re.compile(r"^#{1,6}[ \t]+\S", re.MULTILINE)
# The section shape `review/_units._HEADING_RE` reads; draft may not import review.
_TEX_HEADING = re.compile(
    r"^[ \t]*\\(?:sub){0,2}section\*?\{(?P<title>[^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", re.MULTILINE
)
_TEX_ANY_HEADING = re.compile(r"^[ \t]*\\(?:chapter|(?:sub){0,2}section)\*?\{", re.MULTILINE)
_REFERENCES = re.compile(rf"^{REFERENCE_TITLE}$", re.IGNORECASE)
_GLOSSARY = re.compile(r"^(?:\d+(?:\.\d+)*[.)]?[ \t]*)?Glossary$", re.IGNORECASE)


def _uses(body: str, terms: "tuple[str, ...]") -> bool:
    return any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", body, re.IGNORECASE) for term in terms)


def findings(draft: Path) -> "list[dict]":
    """One finding per body section with none of `key_terms`."""
    terms = argument_fields(draft).key_terms
    if not terms:
        return []
    text = draft.read_text(encoding="utf-8")
    latex = citation_gate.is_latex(draft)
    scannable = citation_gate._blank_code(text, latex=latex)
    heading_re, boundary_re = (
        (_TEX_HEADING, _TEX_ANY_HEADING) if latex else (_HEADING, _ANY_HEADING)
    )
    headings = list(heading_re.finditer(scannable))
    others = [match.start() for match in boundary_re.finditer(scannable)]
    found = []
    for index, heading in enumerate(headings):
        title = heading.group("title").strip()
        if _REFERENCES.match(title):
            continue
        if _GLOSSARY.match(title) and index == len(headings) - 1:
            continue
        following = [start for start in others if start > heading.start()]
        body = text[heading.end() : following[0] if following else len(text)]
        if not body.strip() or _uses(body, terms):
            continue
        found.append(
            style_elements.finding(
                RULES,
                "key-terms-absent",
                title,
                line_of(text, heading.start()),
                f"the section '{title}' uses none of the key terms in scope.md "
                f"({', '.join(terms)}). Say how it serves the argument, or whether it "
                "belongs (WRITING-STANDARDS.md §3).",
                repair="review",
            )
        )
    return found
