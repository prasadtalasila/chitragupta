"""The `python -m chitragupta.draft style` findings about how prose
argues that a line pattern cannot see: a research narrative across two
sentences, citations as the subject counted per paragraph, and a weak
ending looked for in the last section only (WRITING-STANDARDS.md §4,
§7, §11). Every finding is for a person: each repair rewrites the
argument.

Quoted text is exempt, as for Vale (`vale.ini`'s `BlockIgnores` and
`style_quotes`): block quotations, inline double quotes, code and the
references section are blanked or skipped before matching.
"""

import re
from pathlib import Path

from chitragupta.core import quote_spans, references_section
from chitragupta.core.draft import citation_gate, dossier, style_elements
from chitragupta.core.draft.render_output._tables import line_of

RULES = {
    "research-narrative": "chitragupta.ResearchNarrative",
    "citation-as-subject": "chitragupta.CitationAsSubject",
    "weak-ending": "chitragupta.WeakEnding",
}

# Tutorials narrate steps the reader follows, which is their structure.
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

_MARKDOWN_SECTION_RE = re.compile(r"^##(?!#)[ \t]")
_LATEX_SECTION_RE = re.compile(r"^\\section\*?\{")
_BLOCKQUOTE_RE = re.compile(r"(?m)^[ \t]*>.*$")


def _blank(text: str, start: int, end: int) -> str:
    return text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]


def _prose(draft: Path, text: str) -> str:
    """`text` with code, block quotations, inline quotations and the
    references section blanked, every offset unchanged."""
    latex = citation_gate.is_latex(draft)
    prose = citation_gate._blank_code(text, latex=latex)
    for match in _BLOCKQUOTE_RE.finditer(prose):
        prose = _blank(prose, match.start(), match.end())
    for start, end in quote_spans.double_quoted(prose):
        prose = _blank(prose, start, end)
    lines = prose.splitlines(keepends=True)
    first = references_section.section_start(lines)
    if first is not None:
        last = references_section.section_end(lines, first)
        start = sum(len(line) for line in lines[:first])
        prose = _blank(prose, start, start + sum(len(line) for line in lines[first:last]))
    return prose


def _finding(rule: str, match: str, line: int, message: str) -> dict:
    return style_elements.finding(RULES, rule, match, line, message, repair="review")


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


def _last_section_start(draft: Path, lines: "list[str]") -> int:
    pattern = _LATEX_SECTION_RE if citation_gate.is_latex(draft) else _MARKDOWN_SECTION_RE
    starts = [i for i, line in enumerate(lines) if pattern.match(line)]
    return starts[-1] if starts else 0


def _weak_ending(draft: Path, text: str, prose: str) -> "list[dict]":
    lines = prose.splitlines(keepends=True)
    first = _last_section_start(draft, [line.strip() for line in lines])
    offset = sum(len(line) for line in lines[:first])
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
    """Every argument-structure finding for `draft`, ordered by line."""
    text = draft.read_text(encoding="utf-8")
    prose = _prose(draft, text)
    found = (
        _research_narrative(draft, text, prose)
        + _citation_as_subject(text, prose)
        + _weak_ending(draft, text, prose)
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
