"""Glossary terms a carry copies: each source term the carried text uses,
by whole word or bracketed abbreviation, or that a carried `## Symbols` row
links, appended to the target's `## Glossary` byte for byte. A term the
target has stays as the target wrote it; the source is never pruned."""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft import apparatus, citation_gate
from chitragupta.core.draft.carry.selection import inserted, lf, lines_of, newline
from chitragupta.core.draft.dossier import SCOPE_MD, dossier_dir
from chitragupta.core.draft.dossier._glossary import _bullets, glossary_entries
from chitragupta.core.draft.style_check_blocks import _pattern

_HEADING = "## Glossary"


@dataclass
class GlossaryEdit:
    files: dict[Path, str] = field(default_factory=dict)
    terms: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8") if path.is_file() else ""


def _words(definition: str) -> str:
    return " ".join(definition.split())


def used_terms(draft: Path, text: str, linked: list[str]) -> list[str]:
    scannable = citation_gate._blank_code(lf(text), latex=False)
    wanted = {term.casefold() for term in linked}
    return [
        entry.term
        for entry in glossary_entries(draft)
        if _pattern(entry.term).search(scannable) or entry.term.casefold() in wanted
    ]


def _raw_bullets(draft: Path, terms: list[str]) -> list[str]:
    lines = lines_of(_read(dossier_dir(draft) / SCOPE_MD))
    starts = {entry.line: entry.term for entry in glossary_entries(draft)}
    found = []
    for bullet in _bullets(draft):
        if starts.get(bullet.line) in terms:
            count = len(bullet.text.splitlines())
            found += lines[bullet.line - 1 : bullet.line - 1 + count]
    return [line.rstrip("\r\n") for line in found]


def _with_bullets(draft: Path, text: str, bare: list[str]) -> str:
    """`text` with the `bare` bullet lines appended, each ending as the
    file's lines do, or as the draft's for a file with none."""
    lines = lines_of(text)
    ending = newline(text, newline(_read(draft)))
    raw = [line + ending for line in bare]
    held = _bullets(draft)
    if held:
        at = held[-1].line - 1 + len(held[-1].text.splitlines())
        lines[at - 1] = (
            lines[at - 1] if lines[at - 1].endswith(("\n", "\r")) else lines[at - 1] + ending
        )
        return "".join(lines[:at] + raw + lines[at:])
    heading = next((i for i, line in enumerate(lines) if line.rstrip() == _HEADING), None)
    if heading is None:
        return "".join(inserted(lines, len(lines), [_HEADING + ending, ending, *raw]))
    return "".join(inserted(lines, heading + 1, raw))


def target_edit(text: str, drafts: tuple[Path, Path], linked: list[str]) -> GlossaryEdit:
    source, target = drafts
    edit = GlossaryEdit()
    theirs = {entry.term.casefold(): entry for entry in glossary_entries(target)}
    ours = {entry.term: entry for entry in glossary_entries(source)}
    for term in used_terms(source, text, linked):
        held = theirs.get(term.casefold())
        if held is None:
            edit.terms.append(term)
        elif _words(held.definition) != _words(ours[term].definition):
            edit.warnings.append(
                f"The target keeps its own glossary definition of {held.term}; "
                "the source's differs."
            )
    if not edit.terms:
        return edit
    path = dossier_dir(target) / SCOPE_MD
    edit.files[path] = _with_bullets(target, _read(path), _raw_bullets(source, edit.terms))
    if apparatus.is_textbook(target):
        edit.checklist.append(
            "The target is a textbook chapter: a section the carried text now introduces "
            f"{', '.join(edit.terms)} in may need a Check yourself block (SectionNoCheck)."
        )
    return edit


def left_in_source(draft: Path, carried: list[str], new_source: str) -> list[str]:
    still = set(used_terms(draft, new_source, []))
    return [
        f"Glossary term {term} is no longer used in the source; its glossary keeps it."
        for term in carried
        if term not in still
    ]
