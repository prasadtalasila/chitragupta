"""Every kept/rejected judgement and every in-draft citation across all
dossiers: the data `draft dossier discover` ranks, read-only."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core import config
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import (
    _corpus_rows,
    all_dossiers,
    find_draft,
    known_citekeys,
)
from chitragupta.core.draft.dossier._citekeys import (
    declared_citekeys,
    evidence_block_spans,
    evidence_blocks,
    rejected_row_lines,
)
from chitragupta.core.draft.dossier._evidence_check import fields
from chitragupta.core.draft.dossier._sections import _KEY, sections

TEXT_LIMIT = 240

_BARE_KEY = re.compile(_KEY)


def clip(text: str) -> str:
    return text if len(text) <= TEXT_LIMIT else text[: TEXT_LIMIT - 1] + "…"


@dataclass(frozen=True)
class Judgement:
    draft: str
    citekey: str
    verdict: Literal["kept", "rejected"]
    relevance: str
    claim: str
    query: str
    reason: str
    in_ledger: bool | None
    line: int


@dataclass(frozen=True)
class Citation:
    draft: str
    citekey: str
    section: str
    line: int
    text: str


@dataclass(frozen=True)
class Gap:
    draft: str
    file: str
    line: int
    why: str


@dataclass(frozen=True)
class Collected:
    judgements: list[Judgement]
    citations: list[Citation]
    gaps: list[Gap]
    drafts: list[str]
    paths: dict[str, str | None]


def titles() -> dict[str, str]:
    rows = _corpus_rows()
    return {} if rows is None else {r["citekey"]: r["title"] for r in rows if r["title"]}


def _name(dossier: Path) -> str:
    try:
        return dossier.resolve().relative_to(config.DOSSIERS_DIR.resolve()).as_posix()
    except ValueError:
        return dossier.name


def _project_path(draft: Path | None) -> str | None:
    if draft is None:
        return None
    try:
        return draft.resolve().relative_to(config.PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return None


def _judgements(
    dossier: Path, name: str, known: set[str] | None
) -> tuple[list[Judgement], list[Gap]]:
    def listed(key: str) -> bool | None:
        return None if known is None else key in known

    found: list[Judgement] = []
    gaps: list[Gap] = []
    spans = evidence_block_spans(dossier)
    declared = declared_citekeys(dossier)
    for key, block in evidence_blocks(dossier).items():
        if key not in declared and not _BARE_KEY.fullmatch(key) and not listed(key):
            gaps.append(
                Gap(
                    name,
                    "evidence.md",
                    spans[key][0] + 1,
                    "heading names no citekey; block not read",
                )
            )
            continue
        values = fields(block)
        claim = values.get("claim", "")
        if not claim:
            gaps.append(Gap(name, "evidence.md", spans[key][0] + 1, f"{key} has no claim"))
        found.append(
            Judgement(
                name,
                key,
                "kept",
                values.get("relevance", ""),
                claim,
                "",
                "",
                listed(key),
                spans[key][0] + 1,
            )
        )
    found.extend(
        Judgement(name, key, "rejected", "", "", query, reason, listed(key), line)
        for line, key, query, reason in rejected_row_lines(dossier, known)
    )
    return found, gaps


def _paragraph(lines: list[str], line: int, lo: int, hi: int) -> tuple[int, str]:
    start = line
    while start > lo and lines[start - 2].strip():
        start -= 1
    end = line
    while end < hi and lines[end].strip():
        end += 1
    text = " ".join(part.strip() for part in lines[start - 1 : end])
    return start, text[:TEXT_LIMIT]


def _citations(draft: Path, name: str) -> list[Citation]:
    text = draft.read_text(encoding="utf-8")
    lines = text.splitlines()
    outline = sections(text)
    found: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    for line, key in citation_gate.extract_citekeys_for(draft, text):
        section = next((s for s in outline if s.start <= line <= s.end), None)
        lo, hi = (section.start + 1, section.end) if section else (1, len(lines))
        start, paragraph = _paragraph(lines, line, lo, hi)
        if (key, start) in seen:
            continue
        seen.add((key, start))
        found.append(Citation(name, key, section.title if section else "", start, paragraph))
    return found


def collect(dossiers: list[Path] | None = None) -> Collected:
    targets = all_dossiers() if dossiers is None else dossiers
    known = known_citekeys()
    judgements: list[Judgement] = []
    citations: list[Citation] = []
    gaps: list[Gap] = []
    names: list[str] = []
    paths: dict[str, str | None] = {}
    for dossier in targets:
        name = _name(dossier)
        names.append(name)
        found, missing = _judgements(dossier, name, known)
        judgements += found
        gaps += missing
        draft = find_draft(dossier)
        paths[name] = _project_path(draft)
        if draft is None:
            gaps.append(Gap(name, "draft", 0, "no draft file for this dossier"))
            continue
        citations += _citations(draft, name)
    return Collected(judgements, citations, gaps, names, paths)
