"""The `draft style` finding for a body section that uses none of `scope.md`'s `key_terms`; none
recorded means no findings. A person decides: a section may rightly stand apart.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.style import _elements
from chitragupta.core.draft.dossier._argument import argument_fields
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.markup import structure

RULES = {"key-terms-absent": "chitragupta.KeyTermsAbsent"}

_GLOSSARY = re.compile(r"^(?:\d+(?:\.\d+)*[.)]?[ \t]*)?Glossary$", re.IGNORECASE)


def _uses(body: str, terms: "tuple[str, ...]") -> bool:
    return any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", body, re.IGNORECASE) for term in terms)


def _words(heading: structure.Heading, scannable: str) -> str:
    return scannable[heading.start : heading.end].strip()


def _ends(text: str, scannable: str, latex: bool) -> "list[structure.Heading]":
    """What ends a section: a chapter does and is none; a LaTeX `\\paragraph` does not."""
    headings = structure.read(text, latex=latex)
    if latex:
        return [each for each in headings if each.command != "paragraph"]
    return [each for each in headings if each.kind == "hash" and _words(each, scannable)]


def findings(draft: Path) -> "list[dict]":
    terms = argument_fields(draft).key_terms
    if not terms:
        return []
    text = draft.read_text(encoding="utf-8")
    latex = citation_gate.is_latex(draft)
    scannable = structure.tex_shown(text) if latex else structure.code_blanked(text)
    others = _ends(text, scannable, latex)
    headings = [each for each in others if each.level > 1 and each.closed]
    found = []
    for index, heading in enumerate(headings):
        title = _words(heading, scannable)
        if structure.is_reference_title(title):
            continue
        if _GLOSSARY.match(title) and index == len(headings) - 1:
            continue
        following = [each.at for each in others if each.at > heading.at]
        body = text[heading.end + latex : following[0] if following else len(text)]
        if not body.strip() or _uses(body, terms):
            continue
        found.append(
            _elements.finding(
                RULES,
                "key-terms-absent",
                title,
                line_of(text, heading.at),
                f"the section '{title}' uses none of the key terms in scope.md "
                f"({', '.join(terms)}). Say how it serves the argument, or whether it "
                "belongs (WRITING-STANDARDS.md §3).",
                repair="review",
            )
        )
    return found
