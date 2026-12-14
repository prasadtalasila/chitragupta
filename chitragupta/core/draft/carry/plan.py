"""The read-only planner: every file a carry would write, composed in
memory and gated there, with what it read fingerprinted so an apply can
refuse when anything moved since."""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.carry import CarryRefused, Choice, assets, dossier_edits, refs
from chitragupta.core.draft.carry.assets import CarriedFile
from chitragupta.core.draft.carry.dossier_edits import CarriedKey, Reopened
from chitragupta.core.draft.carry.selection import (
    Selected,
    inserted,
    insertion,
    lines_of,
    removed,
    select,
)
from chitragupta.core.draft.dossier import EVIDENCE_MD, REVISIONS_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.spec import SPEC_MD
from chitragupta.core.draft.style_language import language_of
from chitragupta.core.refusals import NotFound

PROVENANCE_JSON = "provenance.json"


class CarrySelection(TypedDict):
    kind: Literal["section", "blocks"]
    value: str
    start: int
    end: int
    snapped: bool


class CarryPosition(TypedDict):
    kind: Literal["after", "before", "end"]
    heading: str | None
    line: int


@dataclass(frozen=True)
class Request:
    section: str | None = None
    blocks: str | None = None
    after: str | None = None
    before: str | None = None
    move: bool = False


@dataclass
class CarryPlan:
    source: Path
    target: Path
    move: bool
    selection: CarrySelection
    position: CarryPosition
    text: str
    writes: dict[Path, bytes] = field(default_factory=dict)
    created: set[Path] = field(default_factory=set)
    appends: dict[Path, str] = field(default_factory=dict)
    expect: dict[str, str] = field(default_factory=dict)
    keys: list[CarriedKey] = field(default_factory=list)
    reopened: list[Reopened] = field(default_factory=list)
    files: list[CarriedFile] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)
    citations: int = 0


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def _in_book(draft: Path) -> bool:
    root, folder = config.DRAFTS_DIR.resolve(), draft.resolve().parent
    while root in folder.parents:
        if (config.SPECS_DIR / folder.relative_to(root) / SPEC_MD).is_file():
            return True
        folder = folder.parent
    return False


def _checked(draft: Path) -> str:
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft}")
    if draft.suffix.lower() != ".md":
        raise CarryRefused(f"{draft.name} is not a Markdown draft; a carry moves Markdown only.")
    folder = dossier_dir(draft)
    if _in_book(draft):
        raise CarryRefused(f"{draft.name} is a unit of a book, which a carry does not change.")
    if not folder.is_dir():
        raise CarryRefused(
            f"{draft.name} has no dossier, which a carry writes and snapshots: run "
            f"`python -m chitragupta.draft dossier init {draft_relpath(draft)}` first."
        )
    return draft.read_bytes().decode("utf-8")


def _where(request: Request, line: int) -> CarryPosition:
    if request.after is not None:
        return CarryPosition(kind="after", heading=request.after, line=line)
    if request.before is not None:
        return CarryPosition(kind="before", heading=request.before, line=line)
    return CarryPosition(kind="end", heading=None, line=line)


def _gated(texts: list[tuple[Path, str]]) -> int:
    known, unparsed, problem = citation_gate.citable()
    total = 0
    for path, text in texts:
        result = citation_gate.check_text(path, text, known, unparsed)
        if not result.ok:
            unknown = ", ".join(sorted({key for _, key in result.unknown}))
            why = "" if known else f" {problem}"
            raise CarryRefused(f"{path.name} would fail the gate after the carry: {unknown}.{why}")
        total += result.total_citations
    return total


def _unlinked(path: Path) -> Path:
    if path.is_symlink():
        raise CarryRefused(
            f"{path} is a symlink, which a snapshot cannot hold; nothing was written."
        )
    return path


def _write(plan: CarryPlan, path: Path, text: str | bytes) -> None:
    _unlinked(path)
    plan.writes[path] = text if isinstance(text, bytes) else text.encode("utf-8")
    if not path.exists():
        plan.created.add(path)


def _draft_side(
    plan: CarryPlan, draft: Path, old: str, new: str, edits: dossier_edits.Edits
) -> None:
    for path, text in edits.files.items():
        _write(plan, path, text)
    path, sections = dossier_edits.sections_file(draft, old, new, plan.warnings)
    _write(plan, path, sections)
    _write(plan, draft, new)


def _summary(plan: CarryPlan) -> list[str]:
    keys = ", ".join(f"`{key['citekey']}`" for key in plan.keys) or "none"
    lines = [f"Citekeys: {keys}."]
    figures = [f["target"] for f in plan.files if f["action"] != "dropped"]
    if figures:
        lines.append(f"Figures and images: {', '.join(figures)}.")
    for paper in plan.reopened:
        still = (
            f" Still rejected in an edited row: {', '.join(paper['still_rejected'])}."
            if paper["still_rejected"]
            else ""
        )
        reasons = "; ".join(paper["reasons"])
        lines.append(f"Reopened `{paper['citekey']}`, rejected earlier because: {reasons}.{still}")
    lines.append(
        "retrieval.md is not carried: re-grounding works from the carried evidence blocks only."
    )
    return lines


def _logged(plan: CarryPlan, pruned: list[str]) -> None:
    what = f"{plan.selection['kind']} {plan.selection['value']!r}"
    kind = "move" if plan.move else "copy"
    plan.appends[_unlinked(dossier_dir(plan.target) / REVISIONS_MD)] = dossier_edits.entry(
        f"carried in ({kind}) from {draft_relpath(plan.source)}: {what}", _summary(plan)
    )
    if plan.move:
        gone = ", ".join(f"`{key}`" for key in pruned) or "none"
        plan.appends[_unlinked(dossier_dir(plan.source) / REVISIONS_MD)] = dossier_edits.entry(
            f"carried out (move) to {draft_relpath(plan.target)}: {what}",
            [f"Evidence blocks pruned: {gone}."],
        )


def _notes(plan: CarryPlan, chunk: str, new_source: str) -> None:
    if language_of(plan.source) != language_of(plan.target):
        plan.warnings.append("The two drafts declare different languages; nothing is converted.")
    if plan.selection["snapped"]:
        plan.warnings.append("The range began or ended inside a block; whole blocks are carried.")
    for found in refs.left_behind(chunk):
        plan.checklist.append(
            f"{found} is carried without its definition, which stays in the source."
        )
    if (dossier_dir(plan.target) / PROVENANCE_JSON).is_file():
        plan.checklist.append("The target's provenance.json is out of date: regenerate it.")
    if plan.move:
        for ref in sorted(set(refs.figure_markers(chunk)) - set(refs.figure_markers(new_source))):
            plan.checklist.append(f"{ref} is no longer used by the source; its files are kept.")


def _fingerprinted(plan: CarryPlan, read: list[Path]) -> None:
    seen = [plan.source, plan.target, dossier_dir(plan.source) / EVIDENCE_MD, *read]
    for path in [*seen, *plan.writes, *plan.appends]:
        plan.expect[draft_relpath(path)] = digest(path)


def _started(
    source: Path, target: Path, request: Request, chosen: Selected, at: int, found: assets.Assets
) -> CarryPlan:
    value = request.blocks if request.section is None else request.section
    selection = CarrySelection(
        kind="blocks" if request.section is None else "section",
        value=value or "",
        start=chosen.span.start,
        end=chosen.span.end,
        snapped=chosen.snapped,
    )
    return CarryPlan(
        source,
        target,
        request.move,
        selection,
        _where(request, at + 1),
        found.text,
        files=found.carried,
        choices=found.choices,
        warnings=found.warnings,
    )


def _dossiers(
    plan: CarryPlan, found: assets.Assets, old: tuple[str, str], new: tuple[str, str]
) -> None:
    (old_source, old_target), (new_source, new_target) = old, new
    keys = refs.citekeys(plan.target, found.text)
    edits = dossier_edits.target_edits(keys, plan.source, plan.target)
    plan.keys, plan.reopened = edits.keys, edits.reopened
    plan.warnings += edits.warnings
    gated = [(plan.target, new_target)] + ([(plan.source, new_source)] if plan.move else [])
    plan.citations = _gated(gated)
    for path, raw in found.files.items():
        _write(plan, path, raw)
    _draft_side(plan, plan.target, old_target, new_target, edits)
    pruned: list[str] = []
    if plan.move:
        moved = dossier_edits.source_edits(keys, plan.source, new_source)
        plan.warnings += moved.warnings
        pruned = moved.pruned
        _draft_side(plan, plan.source, old_source, new_source, moved)
    _logged(plan, pruned)


def plan_carry(source: Path, target: Path, request: Request) -> CarryPlan:
    old_source, old_target = _checked(source), _checked(target)
    if source.resolve() == target.resolve():
        raise CarryRefused("The source and the target are the same draft.")
    chosen = select(old_source, source.name, request.section, request.blocks)
    at = insertion(old_target, target.name, request.after, request.before)
    found = assets.plan_assets("".join(chosen.chunk), source, target, old_target)
    plan = _started(source, target, request, chosen, at, found)
    new_target = "".join(inserted(lines_of(old_target), at, lines_of(found.text)))
    new_source = "".join(removed(lines_of(old_source), chosen.span)) if plan.move else old_source
    _dossiers(plan, found, (old_source, old_target), (new_source, new_target))
    _notes(plan, found.text, new_source)
    _fingerprinted(plan, found.read)
    return plan
