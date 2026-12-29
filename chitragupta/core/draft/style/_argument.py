"""The `draft style` findings about how prose argues that a line pattern cannot see. Every finding
is for a person: each repair rewrites the argument. Quoted text is exempt, as for Vale.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate, dossier
from chitragupta.core.draft.style import _elements, quotes as style_quotes
from chitragupta.core.draft.render_output._tables import line_of
from chitragupta.core.markup import structure
from chitragupta.core.markup.structure import blank_span

RULES = {
    "research-narrative": "chitragupta.ResearchNarrative",
    "citation-as-subject": "chitragupta.CitationAsSubject",
    "weak-ending": "chitragupta.WeakEnding",
}

# Tutorials narrate steps the reader follows.
_NARRATIVE_EXEMPT_GENRES = ("tutorial",)

_NARRATIVE_RE = re.compile(
    r"\bFirst,?\s+(?:I|we)\s+(?:searched|read|looked\s+at|consulted|collected)\b"
    r"[^.!?]*[.!?]\s+Then,?\s+(?:I|we)\b"
)

_CITATION_OPENER_RE = re.compile(
    r"(?:\A|(?<=[.!?])\s+|(?<=[.!?][\"'”)\]])\s+)"
    r"(?P<cite>\\citet\*?(?:\[[^\]]*\])*\{"
    r"|@[A-Za-z0-9_][\w:-]*"
    r"|[A-Z][\w'-]+\s+et\s+al\.,?\s+\(\d{4}[a-z]?\))"
)

_PARAGRAPH_RE = re.compile(r"(?m)^(?![ \t]*$).*(?:\n(?![ \t]*$).*)*")

_WEAK_ENDING_RE = re.compile(
    r"\b(?:(?:more|further)\s+research\s+is\s+needed"
    r"|may\s+provide\s+new\s+insights"
    r"|deserves?\s+further\s+study)\b",
    re.IGNORECASE,
)


def _prose(draft: Path, text: str) -> str:
    """Every offset is unchanged."""
    latex = citation_gate.is_latex(draft)
    prose = citation_gate._blank_code(text, latex=True) if latex else structure.code_blanked(text)
    for start, end in style_quotes.spans(prose, latex=latex):
        prose = blank_span(prose, start, end)
    return prose if latex else blank_span(prose, *structure.reference_span(text))


def _finding(rule: str, match: str, line: int, message: str) -> dict:
    return _elements.finding(RULES, rule, match, line, message, repair="review")


def _genre(draft: Path) -> "str | None":
    try:
        return dossier.recorded_genre(dossier.dossier_dir(draft))
    except dossier.DossierError:
        return None


def _research_narrative(draft: Path, text: str, prose: str) -> "list[dict]":
    if _genre(draft) in _NARRATIVE_EXEMPT_GENRES:
        return []
    return [
        _finding(
            "research-narrative",
            match.group(0).split(".")[0],
            line_of(text, match.start()),
            "the paragraph tells the order the work was done in. Order it by "
            "what the reader needs to follow the argument instead "
            "(WRITING-STANDARDS.md §4).",
        )
        for match in _NARRATIVE_RE.finditer(prose)
    ]


def _citation_as_subject(text: str, prose: str) -> "list[dict]":
    found = []
    for paragraph in _PARAGRAPH_RE.finditer(prose):
        openers = list(_CITATION_OPENER_RE.finditer(paragraph.group(0)))
        if len(openers) < 2:
            continue
        found.append(
            _finding(
                "citation-as-subject",
                openers[0].group("cite"),
                line_of(text, paragraph.start() + openers[0].start("cite")),
                f"{len(openers)} sentences in this paragraph open with a citation "
                "as their subject, so it reads as a list of papers. Lead with the "
                "idea and cite at the end, unless the contrast between the authors "
                "is the point (WRITING-STANDARDS.md §11).",
            )
        )
    return found


def _last_section_start(draft: Path, text: str, prose: str) -> int:
    """Its offset: a `\\section`, or a `##` that is not underlined, outside what `prose` blanks."""
    if citation_gate.is_latex(draft):
        starts = [e.at for e in structure.read(text, latex=True) if e.command == "section"]
    else:
        headings = [each for each in structure.read(text) if each.kind == "hash"]
        headings = [each for each in headings if prose[each.start : each.end].strip()]
        starts = [each.at for each in headings if each.level == 2]
    return next((at for at in reversed(starts) if not prose[at].isspace()), 0)


def _weak_ending(draft: Path, text: str, prose: str) -> "list[dict]":
    offset = _last_section_start(draft, text, prose)
    return [
        _finding(
            "weak-ending",
            match.group(0),
            line_of(text, match.start()),
            f"'{match.group(0)}' closes the draft on a gesture. Name the "
            "concrete next question instead (WRITING-STANDARDS.md §7).",
        )
        for match in _WEAK_ENDING_RE.finditer(prose, offset)
    ]


def findings(draft: Path) -> "list[dict]":
    text = draft.read_text(encoding="utf-8")
    prose = _prose(draft, text)
    found = (
        _research_narrative(draft, text, prose)
        + _citation_as_subject(text, prose)
        + _weak_ending(draft, text, prose)
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
