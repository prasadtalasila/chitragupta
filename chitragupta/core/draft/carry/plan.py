"""The read-only planner: every file a carry would write, composed in
memory and gated there, with what it read fingerprinted so an apply can
refuse when anything moved since."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Literal, TypedDict

from chitragupta.core import config
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.carry import (
    Answers,
    CarryRefused,
    Choice,
    acronym_use,
    assets,
    closure,
    dossier_edits,
    glossary,
    markers,
    math_edits,
    math_rows,
    outline,
    refs,
    report,
)
from chitragupta.core.draft.carry.assets import CarriedFile
from chitragupta.core.draft.carry.dossier_edits import CarriedKey, Reopened, unlinked
from chitragupta.core.draft.carry.markers import Ref
from chitragupta.core.draft.carry.selection import Selected, inserted, insertion, lines_of, select
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    OUTLINE_MD,
    REJECTED_MD,
    SCOPE_MD,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.draft.spec import SPEC_MD
from chitragupta.core.refusals import NotFound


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
    answers: Answers = field(default_factory=Answers)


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
    brought: list[Ref] = field(default_factory=list)
    glossary: list[str] = field(default_factory=list)
    math: list[str] = field(default_factory=list)
    outline: list[str] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)
    citations: int = 0


def digest_of(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest(path: Path) -> str:
    return digest_of(path.read_bytes()) if path.is_file() else ""


def _in_book(draft: Path) -> bool:
    root, folder = config.DRAFTS_DIR.resolve(), draft.resolve().parent
    while root in folder.parents:
        if (config.SPECS_DIR / folder.relative_to(root) / SPEC_MD).is_file():
            return True
        folder = folder.parent
    return False


def why_not(draft: Path) -> str | None:
    """Why `draft` can be neither end of a carry, or None."""
    if draft.suffix.lower() != ".md":
        return f"{draft.name} is not a Markdown draft; a carry moves Markdown only."
    folder = dossier_dir(draft)
    if _in_book(draft):
        return f"{draft.name} is a unit of a book, which a carry does not change."
    if not folder.is_dir():
        return (
            f"{draft.name} has no dossier, which a carry writes and snapshots: run "
            f"`python -m chitragupta.draft dossier init {draft_relpath(draft)}` first."
        )
    return None


def _checked(draft: Path) -> str:
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft}")
    why = why_not(draft)
    if why is not None:
        raise CarryRefused(why)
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


def _write(plan: CarryPlan, path: Path, text: str | bytes) -> None:
    unlinked(path)
    plan.writes[path] = text if isinstance(text, bytes) else text.encode("utf-8")
    if not path.exists():
        plan.created.add(path)


def _draft_side(plan: CarryPlan, draft: Path, texts: tuple[str, str], files: dict) -> None:
    # The target's dossier is written before its draft, a move's source after
    # its draft, so a failed write never leaves a draft citing a pruned block.
    path, sections = dossier_edits.sections_file(draft, texts[0], texts[1], plan.warnings)
    dossier = {**files, path: sections}
    if draft == plan.source:
        _write(plan, draft, texts[1])
    for path, text in dossier.items():
        _write(plan, path, text)
    if draft == plan.target:
        _write(plan, draft, texts[1])


def _fingerprinted(plan: CarryPlan, read: list[Path]) -> None:
    folders = [dossier_dir(plan.source), dossier_dir(plan.target)]
    named = [EVIDENCE_MD, SCOPE_MD, OUTLINE_MD, math_rows.MAPPING_FILENAME]
    judged = [folders[1] / REJECTED_MD, folders[1] / report.PROVENANCE_JSON]
    seen = [plan.source, plan.target, *(f / name for f in folders for name in named), *judged]
    for path in [*seen, *read, *plan.writes, *plan.appends]:
        plan.expect[draft_relpath(path)] = digest(path)


def plan_digest(plan: CarryPlan) -> str:
    """One digest of everything the plan would do, so an apply can refuse
    a plan that is not the one the person was shown."""
    held = {
        "text": plan.text,
        "writes": {draft_relpath(p): digest_of(raw) for p, raw in plan.writes.items()},
        "created": sorted(draft_relpath(path) for path in plan.created),
        "appends": {draft_relpath(path): text for path, text in plan.appends.items()},
        "choices": plan.choices,
    }
    return hashlib.sha256(json.dumps(held, sort_keys=True).encode("utf-8")).hexdigest()


def _target_files(plan: CarryPlan, old_target: str) -> dict[Path, str]:
    drafts = (plan.source, plan.target)
    edits = dossier_edits.target_edits(refs.citekeys(plan.target, plan.text), *drafts)
    plan.keys, plan.reopened = edits.keys, edits.reopened
    maths = math_edits.target_edit(plan.text, drafts, old_target)
    terms = glossary.target_edit(plan.text, drafts, maths.links)
    outlined = outline.target_edit(plan.text, *drafts)
    plan.math, plan.glossary, plan.outline = maths.rows, terms.terms, outlined.entries
    plan.warnings += edits.warnings + maths.warnings + terms.warnings + outlined.warnings
    plan.checklist += maths.checklist + terms.checklist
    return {**edits.files, **terms.files, **maths.files, **outlined.files}


def _source_files(plan: CarryPlan, new_source: str) -> tuple[dict[Path, str], list[str], list[str]]:
    keys = [key["citekey"] for key in plan.keys]
    moved = dossier_edits.source_edits(keys, plan.source, new_source)
    maths = math_edits.source_edit(plan.text, plan.source, new_source)
    outlined = outline.source_edit(plan.text, plan.source, new_source)
    used = glossary.used_terms(plan.source, plan.text, [])
    plan.warnings += moved.warnings
    plan.checklist += glossary.left_in_source(plan.source, used, new_source)
    return {**moved.files, **maths.files, **outlined.files}, moved.pruned, maths.rows


def _dossiers(plan: CarryPlan, old: tuple[str, str], new: tuple[str, str]) -> None:
    (old_source, old_target), (new_source, new_target) = old, new
    files = _target_files(plan, old_target)
    gated = [(plan.target, new_target)] + ([(plan.source, new_source)] if plan.move else [])
    plan.citations = _gated(gated)
    _draft_side(plan, plan.target, (old_target, new_target), files)
    pruned: list[str] = []
    math_gone: list[str] = []
    if plan.move:
        files, pruned, math_gone = _source_files(plan, new_source)
        _draft_side(plan, plan.source, (old_source, new_source), files)
    report.logged(plan, pruned, math_gone)


def _started(source: Path, target: Path, request: Request, chosen: Selected, at: int) -> CarryPlan:
    value = request.blocks if request.section is None else request.section
    selection = CarrySelection(
        kind="blocks" if request.section is None else "section",
        value=value or "",
        start=chosen.span.start,
        end=chosen.span.end,
        snapped=chosen.snapped,
    )
    return CarryPlan(source, target, request.move, selection, _where(request, at + 1), "")


def _composed(
    plan: CarryPlan, old: tuple[str, str], chosen: Selected, answers: Answers
) -> tuple[assets.Assets, Callable[[str], bool]]:
    """The carried text: the selection, the blocks it cites brought along,
    math conflicts skipped if asked, files placed, table and equation ids
    made unique in the target; and what a move may not take with it."""
    carried = closure.carried(old[0], chosen, answers, old[1])
    text, math_choices, skipped = math_rows.skipped(
        carried.text, (plan.source, plan.target), answers
    )
    found = assets.plan_assets(text, plan.source, plan.target, old[1], answers)
    plan.text, renames = markers.unique(found.text, old[1])
    for path, raw in found.files.items():
        _write(plan, path, raw)
    plan.files, plan.brought = found.carried, carried.brought
    plan.choices = carried.choices + math_choices + found.choices
    plan.warnings = carried.warnings + found.warnings + renames
    plan.checklist = list(carried.checklist)
    dropped = [f["ref"] for f in plan.files if f["action"] == "dropped"]
    if plan.move:
        plan.checklist += [
            f"Figure {ref} stays in the source: the target already shows it." for ref in dropped
        ]
    omitted = {
        ("figure", PurePosixPath(f["ref"]).name)
        for f in plan.files
        if f["action"] in ("omitted", "dropped")
    }
    table = math_rows.of(plan.source)

    def held(block: str) -> bool:
        return bool(omitted & set(markers.declared(block))) or bool(
            skipped & set(math_rows.used(block, table))
        )

    return found, held


def plan_carry(source: Path, target: Path, request: Request) -> CarryPlan:
    old_source, old_target = _checked(source), _checked(target)
    if source.resolve() == target.resolve():
        raise CarryRefused("The source and the target are the same draft.")
    chosen = select(old_source, source.name, request.section, request.blocks)
    at = insertion(old_target, target.name, request.after, request.before)
    plan = _started(source, target, request, chosen, at)
    found, held = _composed(plan, (old_source, old_target), chosen, request.answers)
    new_target = "".join(inserted(lines_of(old_target), at, lines_of(plan.text)))
    new_source = old_source
    if plan.move:
        answer = request.answers.on_left_ref
        new_source = closure.source_after_move(old_source, chosen.span, answer, plan.choices, held)
    _dossiers(plan, (old_source, old_target), (new_source, new_target))
    report.notes(plan, plan.text, new_source)
    span = acronym_use.carried_span(old_target, at, plan.text, new_target)
    undefined = acronym_use.warnings((source, target), old_source, new_target, span)
    plan.warnings += undefined
    plan.checklist += undefined
    _fingerprinted(plan, found.read)
    return plan
