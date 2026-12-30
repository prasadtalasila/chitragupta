"""Glossary terms a carry copies, appended to the target's `## Glossary` byte for byte. A term the
target has stays as the target wrote it; the source is never pruned.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft import apparatus, citation_gate
from chitragupta.core.draft.carry.dossier_edits import read
from chitragupta.core.draft.carry.selection import inserted, lf, lines_of, newline
from chitragupta.core.draft.dossier import SCOPE_MD, dossier_dir
from chitragupta.core.draft.dossier._glossary import _bullets, glossary_entries
from chitragupta.core.draft.style.check_blocks import _pattern
from chitragupta.core.markup.structure import COMMENT
from chitragupta.core.wording import one_line

_HEADING = "## Glossary"


@dataclass
class GlossaryEdit:
    files: dict[Path, str] = field(default_factory=dict)
    terms: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)


def used_terms(draft: Path, text: str, linked: list[str]) -> list[str]:
    scannable = citation_gate.blank_code(lf(text), latex=False)
    wanted = {term.casefold() for term in linked}
    return [
        entry.term
        for entry in glossary_entries(draft)
        if _pattern(entry.term).search(scannable) or entry.term.casefold() in wanted
    ]


def _past_comment(lines: list[str], at: int) -> int:
    """`at`, or below the comment a line put there would fall inside."""
    text = "".join(lines)
    for comment in COMMENT.finditer(text):
        if comment.start() < len("".join(lines[:at])) < comment.end():
            at = len(lines_of(text[: comment.end()]))
    return at


def _heading_at(text: str) -> int | None:
    """The index of the first heading line outside comments."""
    blanked = COMMENT.sub(lambda found: re.sub(r"\S", " ", found[0]), text)
    lines = enumerate(lines_of(blanked))
    return next((index for index, line in lines if line.rstrip() == _HEADING), None)


def _raw_bullets(draft: Path, terms: list[str]) -> list[str]:
    lines = lines_of(read(dossier_dir(draft) / SCOPE_MD))
    starts = {entry.line: entry.term for entry in glossary_entries(draft)}
    found = []
    for bullet in _bullets(draft):
        if starts.get(bullet.line) in terms:
            end = bullet.line - 1 + len(bullet.text.splitlines())
            found += lines[bullet.line - 1 : _past_comment(lines, end)]
    return [line.rstrip("\r\n") for line in found]


def _with_bullets(draft: Path, text: str, bare: list[str]) -> str:
    """Each ends as the file's lines do, or as the draft's for a file with none."""
    lines = lines_of(text)
    ending = newline(text, newline(read(draft)))
    raw = [line + ending for line in bare]
    held = _bullets(draft)
    if held:
        at = _past_comment(lines, held[-1].line - 1 + len(held[-1].text.splitlines()))
        lines[at - 1] = (
            lines[at - 1] if lines[at - 1].endswith(("\n", "\r")) else lines[at - 1] + ending
        )
        return "".join(lines[:at] + raw + lines[at:])
    heading = _heading_at(text)
    if heading is None:
        return "".join(inserted(lines, len(lines), [_HEADING + ending, ending, *raw]))
    return "".join(inserted(lines, _past_comment(lines, heading + 1), raw))


def target_edit(text: str, drafts: tuple[Path, Path], linked: list[str]) -> GlossaryEdit:
    source, target = drafts
    edit = GlossaryEdit()
    theirs = {entry.term.casefold(): entry for entry in glossary_entries(target)}
    ours = {entry.term: entry for entry in glossary_entries(source)}
    for term in used_terms(source, text, linked):
        held = theirs.get(term.casefold())
        if held is None:
            edit.terms.append(term)
        elif one_line(held.definition) != one_line(ours[term].definition):
            edit.warnings.append(
                f"The target keeps its own glossary definition of {held.term}; "
                "the source's differs."
            )
    if not edit.terms:
        return edit
    path = dossier_dir(target) / SCOPE_MD
    edit.files[path] = _with_bullets(target, read(path), _raw_bullets(source, edit.terms))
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
