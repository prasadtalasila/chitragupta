import re
import types
from pathlib import Path

from chitragupta.core import acronyms
from chitragupta.core.draft import apparatus, dossier, draft_title, references_section, registry
from chitragupta.core.draft.style import (
    _acronym_case as style_acronym_case,
    _argument,
    _elements as style_elements,
    _headings,
    _key_terms,
    _typeset,
    check_blocks as style_check_blocks,
    profile as style_profile,
)
from chitragupta.core.draft.authorship._units import CODE, units
from chitragupta.core.draft.carry import selection
from chitragupta.core.draft.dossier._points_text import Lines, normal
from chitragupta.core.draft.dossier._skeleton import skeleton_text
from chitragupta.core.draft.dossier._steps_facts import references_state
from chitragupta.core.draft.draft_diff._compare import _code_lines
from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.draft.render_output._chapter_number import unnumbered
from chitragupta.core.draft.render_output._citeproc import drop_manual_refs
from chitragupta.core.markup.structure import without_references
from chitragupta.core.review import _claims, _units
from chitragupta.core.review.citation_coverage import _place
from chitragupta.core.review.verbatim_check import _masking

TITLE = "Zeta"


class Draft:
    def __init__(self, path: Path, text: str) -> None:
        path.write_bytes(text.encode("utf-8"))
        self.path, self.latex = path, path.suffix == ".tex"
        self.text = path.read_text(encoding="utf-8")
        self.lines = self.text.splitlines()

    def titled(self, title: str) -> "Draft":
        return Draft(self.path, self.text.replace(TITLE, title))

    def as_chapter(self) -> "Draft":
        text = re.sub(r"#{2,7}(?=\s*\S*Zeta)", "#", self.text)
        text = re.sub(r"\\(?:sub)*(?:section|paragraph)", lambda _: "\\chapter", text)
        return Draft(self.path, text.replace(TITLE, f"Chapter 7: {TITLE}"))


def patched(monkeypatch) -> None:
    monkeypatch.setattr(style_check_blocks.apparatus, "is_textbook", lambda _: True)
    monkeypatch.setattr(style_check_blocks.dossier, "glossary_terms", lambda _: {"body": "b"})
    fields = types.SimpleNamespace(key_terms=("qqqq",))
    monkeypatch.setattr(_key_terms, "argument_fields", lambda _: fields)
    monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {"DT": "digital twin"})


def _any(titles) -> bool:
    return any(TITLE in title for title in titles)


def _sections(draft):
    return dossier.sections(draft.text, latex=draft.latex)


def _matches(findings):
    return _any(finding["match"] for finding in findings)


def _elements(draft):
    starts = style_elements.section_starts(draft.text)
    return _any(draft.lines[number - 1] for number in starts)


def _weak_ending(draft):
    prose = _argument._prose(draft.path, draft.text)
    line = (
        prose[_argument._last_section_start(draft.path, draft.text, prose) :].split("\n")[0].strip()
    )
    return TITLE in line and line.startswith(("##", "\\section"))


def _acronym_case(draft):
    return not style_acronym_case.findings(draft.titled("On Digital twin (DT)").path)


def _chapter_number(draft):
    chapter = draft.as_chapter()
    return "Chapter 7" not in unnumbered(chapter.text, chapter.latex)


def _unit_sections(draft):
    found = _units.units(draft.text, "section", latex=draft.latex)
    return any(TITLE in draft.lines[unit.line - 1] and unit.line > 1 for unit in found)


def _claimed(draft):
    blocks = _claims.claim_blocks(draft.text, latex=draft.latex)
    return _any(block for _, _, block in blocks)


HEADINGS = {
    "sections": lambda d: _any(section.title for section in _sections(d)),
    "diff": lambda d: _any(cut.title for cut in cuts(d.text, d.path.suffix)),
    "draft_title": lambda d: (
        TITLE in draft_title.draft_title((d if d.latex else d.as_chapter()).path)
    ),
    "key_terms": lambda d: _matches(_key_terms.findings(d.path)),
    "profile": lambda d: _any(
        block.text for block in style_profile.draft_blocks(d.path) if block.kind == "heading"
    ),
    "weak_ending": _weak_ending,
    "acronym_case": _acronym_case,
    "chapter_number": _chapter_number,
    "units": _unit_sections,
    "claimed as prose": _claimed,
    "coverage": lambda d: _any(
        heading.title for heading, _ in _place.draft_headings(d.text, None, latex=d.latex)
    ),
}
MARKDOWN_HEADINGS = {
    "heading_rows": lambda d: _any(
        d.lines[row] for row in references_section.heading_rows(d.text.splitlines(keepends=True))
    ),
    "apparatus": lambda d: "summary" in apparatus.pieces(d.titled("Summary").text),
    "check_blocks": lambda d: _matches(style_check_blocks.findings(d.path)),
    "elements": _elements,
}
LATEX_HEADINGS = {"self_numbered": lambda d: bool(_headings.findings(d.as_chapter().path))}

LISTED = "listed entry"
LIST_TITLE = re.compile("references|bibliography|works cited|reading", re.IGNORECASE)


def _coverage_titles(draft):
    found = _place.draft_headings(draft.text, None, latex=draft.latex)
    return [heading.title for heading, _ in found]


def _start(draft):
    return references_section.section_start(draft.text.splitlines(keepends=True))


REFERENCES = {
    "verbatim": lambda d: LISTED not in _masking._mask_for_scan(d.text, latex=d.latex),
    "argument": lambda d: LISTED not in _argument._prose(d.path, d.text),
    "bare_citekeys": lambda d: LISTED not in without_references(d.text),
    "claims": lambda d: (
        not any(LISTED in b for _, _, b in _claims.claim_blocks(d.text, latex=d.latex))
    ),
    "steps": lambda d: references_state(_sections(d))[0] == "done",
    "profile": lambda d: not any(LISTED in b.text for b in style_profile.draft_blocks(d.path)),
    "acronym_suggest": lambda d: (
        not any("ZZZ" in key for key in acronyms.body_candidates(d.text, latex=d.latex))
    ),
    "acronym_case": lambda d: LISTED not in style_acronym_case._prose(d.path),
    "registry": lambda d: LISTED not in registry._prose(d.text, latex=d.latex),
}
MARKDOWN_REFERENCES = {
    "section_start": lambda d: _start(d) is not None,
    "fragment": lambda d: LISTED not in drop_manual_refs(d.text),
    "bare_url": lambda d: not _typeset.findings(d.path),
    "outline": lambda d: not LIST_TITLE.search(skeleton_text(d.path)),
    "coverage": lambda d: _coverage_titles(d) == ["One", "Appendix"],
}

CODE_LINE = "zcode"


def _carried_whole(draft):
    lines = selection.lines_of(draft.text)
    at = next(number for number, line in enumerate(lines, 1) if CODE_LINE in line)
    span = next(span for span in selection.blocks(lines) if span.start <= at <= span.end)
    return any(not line.strip() for line in lines[span.start - 1 : span.end])


def _point_code(draft):
    text = normal(draft.text)
    at = next(number for number, line in enumerate(text.split("\n"), 1) if CODE_LINE in line)
    return bool(Lines(text, False).inert.get(at))


FENCES = {
    "wide_code": lambda d: bool(
        [f for f in _typeset.findings(d.path) if f["rule"].endswith("WideCodeLine")]
    ),
    "diff": lambda d: any(CODE_LINE in line for line in _code_lines(d.text)),
    "profile": lambda d: not any(CODE_LINE in b.text for b in style_profile.draft_blocks(d.path)),
    "authorship": lambda d: any(
        unit.kind == CODE and CODE_LINE in unit.text for unit in units(d.text, False)
    ),
    "points": _point_code,
    "carry": _carried_whole,
}


def readers(group: str, latex: bool) -> dict:
    if group == "headings":
        return HEADINGS | (LATEX_HEADINGS if latex else MARKDOWN_HEADINGS)
    if group == "references":
        return REFERENCES if latex else REFERENCES | MARKDOWN_REFERENCES
    return FENCES


def read_by(readers: dict, draft: Draft) -> "list[str]":
    text = draft.text
    found = []
    for name, reads in readers.items():
        if reads(Draft(draft.path, text)):
            found.append(name)
    return sorted(found)
