"""`dossier brief`: the kept evidence for one section, read by a subagent itself so a dispatch
prompt need not re-emit it.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core.draft.dossier._citekeys import (
    citekeys_by_section,
    evidence_blocks,
    section_rows,
)
from chitragupta.core.draft.dossier_files import (
    EVIDENCE_MD,
    SECTIONS_MD,
    _resolve_dossier,
    dossier_name,
    draft_relpath,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, UsageRefused


@dataclass
class Brief:
    """`missing` is what the dossier could not supply."""

    dossier: Path
    section: str | None = None  # set only when asked by section
    blocks: list[tuple[str, str]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    known_sections: list[str] = field(default_factory=list)


class RecordedSection(TypedDict):
    title: str
    # What `brief --section` cannot give of it; null when it gives all.
    note: str | None


def _normalised(title: str) -> str:
    return " ".join(title.split()).casefold()


def recorded_sections(dossier: Path) -> list[RecordedSection]:
    """Each section `_match_section` can find, once."""
    rows: dict[str, list[str]] = {}
    for title, _ in section_rows(dossier):
        if title:
            rows.setdefault(_normalised(title), []).append(title)
    return [
        RecordedSection(
            title=titles[0],
            note=None
            if len(titles) == 1
            else f"sections.md has {len(titles)} rows for this section, and the papers of only "
            "one of them are read. Merge them.",
        )
        for titles in rows.values()
    ]


def _match_section(wanted: str, known: dict[str, list[str]]) -> str | None:
    """Exact first (case and whitespace aside), then a unique substring. An ambiguous name matches
    *nothing*: a guess hands a writer another section's evidence, which returns as a correctly cited
    section about the wrong thing.
    """
    target = _normalised(wanted)
    for title in known:
        if _normalised(title) == target:
            return title
    partial = [
        title for title in known if target in _normalised(title) or _normalised(title) in target
    ]
    return partial[0] if len(partial) == 1 else None


def brief(
    dossier: Path,
    citekeys: "list[str] | tuple[str, ...]" = (),
    section: str | None = None,
) -> Brief:
    """Reports rather than raises. `missing` is load-bearing: a kept but never transcribed citekey
    is otherwise lost silently once the run ends.
    """
    known = citekeys_by_section(dossier)
    matched = _match_section(section, known) if section else None
    report = Brief(dossier=dossier, section=matched, known_sections=list(known))
    if section and matched is None:
        return report

    asked: list[str] = []
    for citekey in list(known.get(matched, [])) + list(citekeys):
        if citekey not in asked:
            asked.append(citekey)

    blocks = evidence_blocks(dossier)
    for citekey in asked:
        if citekey in blocks:
            report.blocks.append((citekey, blocks[citekey]))
        else:
            report.missing.append(citekey)
    return report


class BlockEntry(TypedDict):
    citekey: str
    block: str


class DossierBriefPayload(Envelope, results.Noted):
    dossier: str
    section: str | None
    evidence: str
    check: bool
    blocks: list[BlockEntry]
    missing: list[str]


BRIEF = Invocation(
    "draft dossier brief",
    Positional("draft", kind="path"),
    Positional("citekeys"),
    Option("section", "--section"),
    Flag("check", "--check"),
)


@results.command(BRIEF)
def build_dossier_brief(
    draft: str,
    citekeys: "list[str] | tuple[str, ...]" = (),
    *,
    section: str | None = None,
    check: bool = False,
) -> DossierBriefPayload:
    """A result of nothing must be a refusal or a verdict (`dossier_brief_verdict`), or a subagent
    writes ungrounded prose.
    """
    if not citekeys and not section:
        raise UsageRefused(
            "Name at least one citekey, or a section with --section. "
            "`brief` selects rows; it deliberately won't dump the whole "
            "of evidence.md into a reader's context.",
            exit_code=1,
        )
    target = _resolve_dossier(Path(draft))
    if not target.is_dir():
        raise NotFound(
            f"No dossier at {draft_relpath(target)}. Create one with "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre>`."
        )
    report = brief(target, citekeys, section)
    if section and report.section is None:
        raise NotFound(_unknown_section(section, target, report))
    return DossierBriefPayload(
        dossier=dossier_name(target),
        section=report.section,
        evidence=draft_relpath(target / EVIDENCE_MD),
        check=check,
        blocks=[BlockEntry(citekey=key, block=block) for key, block in report.blocks],
        missing=list(report.missing),
    )


def dossier_brief_verdict(payload: DossierBriefPayload) -> int:
    return 0 if payload["blocks"] else 1


def _unknown_section(section: str, target: Path, report: Brief) -> str:
    lines = [f"No section matching {section!r} in {draft_relpath(target / SECTIONS_MD)}."]
    if report.known_sections:
        lines.append("  Sections it does hold:")
        lines.extend(f"    {title}" for title in report.known_sections)
    else:
        lines.append(
            "  sections.md holds no rows yet -- the run that dispatches by "
            "section writes the section -> citekey plan there first."
        )
    return "\n".join(lines)
