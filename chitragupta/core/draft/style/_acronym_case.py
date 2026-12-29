"""The `draft style` finding for an acronym's expansion written in a different case from the
vocabulary, whose case is authoritative: capitalised means a proper name. Advisory, since whether
the vocabulary or the draft is wrong is a person's call.
"""

import re
from pathlib import Path

from chitragupta.core import acronyms
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.style import _elements, quotes as style_quotes
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.markup import structure

RULES = {"acronym-case": "chitragupta.AcronymCase"}

_LINE_START_RE = re.compile(r"(?:^|\n)[ \t]*(?:(?:[-*+>]|\d+[.)])[ \t]+)*\Z")
_SENTENCE_START_RE = re.compile(r"[.!?]\s+\Z")


def _pattern(expansion: str, acronym: str) -> re.Pattern:
    """Fully escaped: a user's expansion may carry anything."""
    words = r"\s+".join(re.escape(word) for word in expansion.split())
    return re.compile(rf"(?<!\w)({words})\s*\({re.escape(acronym)}\)", re.IGNORECASE)


def _tolerated(text: str, match: re.Match, expansion: str, headings: list[int]) -> bool:
    """Only the first letter differs, capitalised, at a sentence or heading start. The reverse flip
    is a real case error.
    """
    written = " ".join(match.group(1).split())
    wanted = " ".join(expansion.split())
    if written[1:] != wanted[1:] or not (written[0].isupper() and wanted[0].islower()):
        return False
    before = text[: match.start()]
    line_start = text.rfind("\n", 0, match.start()) + 1
    return bool(
        _LINE_START_RE.search(before) or _SENTENCE_START_RE.search(before) or line_start in headings
    )


def _prose(draft: Path) -> str:
    """Offsets are kept."""
    text = draft.read_text(encoding="utf-8")
    if citation_gate.is_latex(draft):
        return citation_gate._blank_code(text, latex=True)
    return structure.code_blanked(text)[: structure.reference_span(text)[0]]


def _heading_lines(text: str, latex: bool) -> list[int]:
    """Where each heading's line starts. An underlined one is read as prose, and so is a
    `\\paragraph`, whose words a sentence may follow.
    """
    return [
        text.rfind("\n", 0, each.at) + 1
        for each in structure.read(text, latex=latex)
        if each.kind != "underlined" and each.command != "paragraph"
    ]


def findings(draft: Path) -> list[dict]:
    """One per distinct (acronym, phrase), at its first line; a quotation keeps its source's
    case.
    """
    source, latex = draft.read_text(encoding="utf-8"), citation_gate.is_latex(draft)
    text = _prose(draft)
    quotes = style_quotes.spans(text, latex=latex)
    headings = _heading_lines(source, latex)
    found: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for acronym, expansion in acronyms.load_vocabulary().items():
        for match in _pattern(expansion, acronym).finditer(text):
            written = " ".join(match.group(1).split())
            if written == " ".join(expansion.split()) or (acronym, written) in seen:
                continue
            if style_quotes.inside(match.start(), quotes) or _tolerated(
                text, match, expansion, headings
            ):
                continue
            seen.add((acronym, written))
            message = (
                f"'{written}' is written before ({acronym}), but the vocabulary spells "
                f"it '{expansion}'; case is authoritative: capitalised is a proper "
                "name, lower case a common noun (WRITING-STANDARDS.md §9)."
            )
            found.append(
                _elements.finding(
                    RULES, "acronym-case", written, line_of(text, match.start()), message, "review"
                )
            )
    return sorted(found, key=lambda f: f["line"])
