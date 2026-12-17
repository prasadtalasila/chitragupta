"""The drafts a carry from one draft could go into: each eligible one with
what the position picker offers, and each other draft with why not."""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core.draft.carry import book as books
from chitragupta.core.draft.carry.plan import why_not
from chitragupta.core.draft.dossier import OUTLINE_MD, dossier_dir, draft_relpath, recorded_genre
from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.draft.dossier._sections import sections
from chitragupta.core.draft.style_language import language_of
from chitragupta.core.policy.scope import DRAFT_SUFFIXES, draft_problem
from chitragupta.core.refusals import NotFound


class CarryUnwritten(TypedDict):
    heading: str
    # The first written heading the outline declares after it; None: the end.
    before: str | None


class CarryTarget(TypedDict):
    draft: str
    genre: str | None
    language: str | None
    book: str | None
    unit: str | None
    state: str | None
    headings: list[str]
    # Sections the target's outline.md declares that its text has not written.
    unwritten: list[CarryUnwritten]


class CarryIneligible(TypedDict):
    draft: str
    reason: str


class CarryTargets(TypedDict):
    source: str
    eligible: bool
    reason: str | None
    targets: list[CarryTarget]
    ineligible: list[CarryIneligible]


def _unwritten(declared: list[str], headings: list[str]) -> list[CarryUnwritten]:
    found = []
    for at, heading in enumerate(declared):
        if heading not in headings:
            later = [name for name in declared[at + 1 :] if name in headings]
            found.append(CarryUnwritten(heading=heading, before=later[0] if later else None))
    return found


def _target(draft: Path) -> CarryTarget:
    headings = [section.title for section in sections(draft.read_text(encoding="utf-8"))]
    stood = books.standing(draft)
    outline = dossier_dir(draft) / OUTLINE_MD
    declared = parse(outline.read_text(encoding="utf-8")).sections if outline.is_file() else {}
    return CarryTarget(
        draft=draft_relpath(draft),
        genre=recorded_genre(dossier_dir(draft)),
        language=language_of(draft),
        book=draft_relpath(stood[0]) if stood else None,
        unit=stood[1] if stood else None,
        state=stood[2] if stood else None,
        headings=headings,
        unwritten=_unwritten(list(declared), headings),
    )


def _drafts() -> list[Path]:
    found = sorted(p for p in config.DRAFTS_DIR.rglob("*") if p.suffix in DRAFT_SUFFIXES)
    return [p for p in found if p.is_file() and not draft_problem(draft_relpath(p))]


def carry_targets(source: Path) -> CarryTargets:
    if not source.is_file():
        raise NotFound(f"No such draft: {source}")
    reason = why_not(source)
    answer = CarryTargets(
        source=draft_relpath(source),
        eligible=reason is None,
        reason=reason,
        targets=[],
        ineligible=[],
    )
    for draft in _drafts():
        if draft.resolve() == source.resolve():
            continue
        why = why_not(draft)
        if why is None:
            answer["targets"].append(_target(draft))
        else:
            answer["ineligible"].append(CarryIneligible(draft=draft_relpath(draft), reason=why))
    return answer
