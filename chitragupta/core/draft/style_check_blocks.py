"""The `python -m chitragupta.draft style` finding about a textbook
section that introduces a glossary term and closes with no Check yourself
block (`::: {.check}`).

A person decides: a section may rightly need no check. Apparatus sections
neither need a block nor count as introducing a term.
"""

import re
from pathlib import Path

from chitragupta.core.draft import apparatus, citation_gate, dossier, style_elements
from chitragupta.core.draft.render_output._check_blocks import has_check_block
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.references_section import REFERENCE_TITLE

RULES = {"section-no-check": "chitragupta.SectionNoCheck"}

REFERENCE = ".claude/skills/textbook-chapter-writer/references/check-yourself.md"

_SECTION = re.compile(r"^##[ \t]+(?P<title>\S.*?)[ \t]*(?:\{[^}]*\})?[ \t]*$", re.MULTILINE)
_APPARATUS = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)]?[ \t]*)?(?:before you start|background|(?:learning )?objectives"
    rf"|summary\b.*|exercises\b.*|glossary|{REFERENCE_TITLE})$",
    re.IGNORECASE,
)
_ACRONYM = re.compile(r"^(?P<name>.+?)\s*\((?P<acronym>[^()]+)\)$")


def _pattern(term: str) -> "re.Pattern[str]":
    found = _ACRONYM.match(term)
    name, acronym = (found["name"], found["acronym"]) if found else (term, None)
    words = r"\s+".join(re.escape(word) for word in name.split())
    spelled = rf"(?i:{words}(?:e?s)?)"
    if acronym:
        spelled += rf"|{re.escape(acronym)}s?"
    return re.compile(rf"(?<![\w-])(?:{spelled})(?![\w-])")


def _sections(text: str) -> "list[tuple[str, int, str]]":
    """`(title, heading offset, body)` for each `##` section; deeper
    headings stay inside the section above them."""
    scannable = citation_gate._blank_code(text, latex=False)
    headings = list(_SECTION.finditer(scannable))
    found = []
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        found.append((heading["title"], heading.start(), scannable[heading.end() : end]))
    return found


def findings(draft: Path) -> "list[dict]":
    """One finding per body section that first uses a glossary term and
    has no check block."""
    if not apparatus.is_textbook(draft):
        return []
    terms = {term: _pattern(term) for term in dossier.glossary_terms(draft)}
    if not terms:
        return []
    text = draft.read_text(encoding="utf-8")
    seen: set = set()
    found = []
    for title, offset, body in _sections(text):
        if _APPARATUS.match(title):
            continue
        new = [term for term, pattern in terms.items() if term not in seen and pattern.search(body)]
        seen.update(new)
        if new and not has_check_block(body):
            found.append(
                style_elements.finding(
                    RULES,
                    "section-no-check",
                    title,
                    line_of(text, offset),
                    f"the section '{title}' introduces {', '.join(new)} and has no Check "
                    "yourself block. Close it with one, or say why it needs none "
                    f"({REFERENCE}).",
                    repair="review",
                )
            )
    return found
