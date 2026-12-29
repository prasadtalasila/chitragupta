"""The `draft style` finding for a textbook section that introduces a glossary term and closes with
no Check yourself block. A person decides: a section may rightly need no check.
"""

import re
from pathlib import Path

from chitragupta.core.draft import apparatus, dossier
from chitragupta.core.draft.style import _elements
from chitragupta.core.draft.render_output._check_blocks import has_check_block
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.markup import structure

RULES = {"section-no-check": "chitragupta.SectionNoCheck"}

REFERENCE = ".claude/skills/textbook-chapter-writer/references/check-yourself.md"

_ATTRIBUTES = re.compile(r"[ \t]*(?:\{[^}]*\})?[ \t]*$")
_APPARATUS = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)]?[ \t]*)?(?:before you start|background|(?:learning )?objectives"
    r"|(?:chapter )?summary(?:\s+and\b.*)?|exercises(?:\s+and\b.*)?|further reading|glossary)$",
    re.IGNORECASE,
)
_PARENTHETICAL = re.compile(r"^(?P<name>.+?)\s*\((?P<inside>[^()]+)\)$")
_ACRONYM = re.compile(r"(?=(?:.*[A-Z]){2})[A-Z][A-Za-z0-9&/-]*")


def _plural(word: str) -> str:
    if len(word) > 1 and word[-1] in "yY" and word[-2].lower() not in "aeiou":
        return rf"{re.escape(word[:-1])}(?:y|ies)"
    return rf"{re.escape(word)}(?:e?s)?"


def _pattern(term: str) -> "re.Pattern[str]":
    """A qualifier in brackets is dropped; an acronym in brackets is a second, case-sensitive
    spelling.
    """
    found = _PARENTHETICAL.match(term)
    name = found["name"] if found else term
    acronym = found["inside"] if found and _ACRONYM.fullmatch(found["inside"]) else None
    *head, last = name.split()
    words = r"\s+".join([*(re.escape(word) for word in head), _plural(last)])
    spelled = rf"(?i:{words})"
    if acronym:
        spelled += rf"|{re.escape(acronym)}s?"
    return re.compile(rf"(?<![\w-])(?:{spelled})(?![\w-])")


def _sections(text: str) -> "list[tuple[str, int, str]]":
    """`(title, heading offset, body)`; deeper headings stay inside the section above them."""
    scannable = structure.code_blanked(text)
    headings = [each for each in structure.read(text) if each.kind == "hash" and each.level == 2]
    headings = [each for each in headings if scannable[each.start : each.end].strip()]
    ends = [each.at for each in headings[1:]] + [len(text)]
    return [
        (
            _ATTRIBUTES.sub("", scannable[each.start : each.end], count=1),
            each.at,
            scannable[each.end : end],
        )
        for each, end in zip(headings, ends)
    ]


def findings(draft: Path) -> "list[dict]":
    if not apparatus.is_textbook(draft):
        return []
    terms = {term: _pattern(term) for term in dossier.glossary_terms(draft)}
    if not terms:
        return []
    text = draft.read_text(encoding="utf-8")
    seen: set = set()
    found = []
    for title, offset, body in _sections(text):
        if _APPARATUS.match(title) or structure.is_reference_title(title):
            continue
        new = [term for term, pattern in terms.items() if term not in seen and pattern.search(body)]
        seen.update(new)
        if new and not has_check_block(body):
            found.append(
                _elements.finding(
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
