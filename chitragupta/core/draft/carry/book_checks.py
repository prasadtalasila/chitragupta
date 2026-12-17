"""What a planned carry does to the books its drafts belong to: the chapters'
states, the `registry check` and `spec align` findings it adds, the outline
sections it could declare, and what is left for the author. Read-only: the
checks run on the plan's files through `core/overlay.py`."""

from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

from chitragupta.core import overlay
from chitragupta.core.draft import registry
from chitragupta.core.draft.carry import book as books
from chitragupta.core.draft.carry import spec_edit
from chitragupta.core.draft.carry.book import BookAlign, BookChapter, BookLeft, BookPanel
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.spec import spec_path
from chitragupta.core.draft.spec._align import align_chapter, chapter_draft, chapters
from chitragupta.core.draft.spec._read import read_parsed

if TYPE_CHECKING:
    from chitragupta.core.draft.carry.plan import CarryPlan

Member = tuple[Path, str, str | None, str]


def _texts(plan: "CarryPlan") -> dict[Path, str]:
    return {path: raw.decode("utf-8") for path, raw in plan.writes.items() if path.suffix == ".md"}


def _fresh(before: list, after: list) -> list:
    unseen = Counter(after) - Counter(before)
    found = []
    for item in after:
        if unseen[item] > 0:
            unseen[item] -= 1
            found.append(item)
    return found


def _registry(book: Path, touched: frozenset[str], texts: dict[Path, str]) -> list[list[str]]:
    before = registry.findings(registry.build(book, touched))
    with overlay.over(texts):
        after = registry.findings(registry.build(book, touched))
    return [list(found) for found in _fresh(before, after)]


def _lines(report: dict) -> list[str]:
    if not report.get("written"):
        return []
    return (
        [
            f"`{title}` is declared in the outline and not written"
            for title in report["not_authored"]
        ]
        + [
            f"`{title}` is written and not declared in the outline"
            for title in report["not_declared"]
        ]
        + [f"`{old}` is written as `{new}`" for old, new in report["renamed"]]
        + (["the sections are not in the outline's order"] if report["out_of_order"] else [])
    )


def _aligned(book: Path, drafts: list[Path]) -> dict[str, dict]:
    _, parsed = read_parsed(book)
    wanted = [draft.resolve() for draft in drafts]
    return {
        chapter["id"]: align
        for chapter, declared in chapters(parsed)
        if chapter_draft(book, chapter["id"]).resolve() in wanted
        for align in [dict(align_chapter(book, chapter, declared))]
    }


def _members(plan: "CarryPlan") -> dict[Path, list[Member]]:
    ends = [(plan.target, "target")] + ([(plan.source, "source")] if plan.move else [])
    found: dict[Path, list[Member]] = {}
    for draft, role in ends:
        stood = books.standing(draft)
        if stood is not None and stood[1] is not None:
            found.setdefault(stood[0], []).append((draft, role, stood[2], stood[1]))
    return found


def _left(book: Path, chapters_: list[BookChapter], spec_added: bool) -> list[BookLeft]:
    left = [
        BookLeft(
            text=f"Accept {c['unit']} again: the carry changed its text.",
            stage="chapters",
            unit=c["unit"],
        )
        for c in chapters_
        if c["state"] == books.ACCEPTED
    ]
    if left and registry.registry_dir(book).is_dir():
        left.append(
            BookLeft(
                text="Build the registries again: they were built before the carry.",
                stage="assemble",
                unit=None,
            )
        )
    if left:
        left.append(BookLeft(text="Assemble the book again.", stage="assemble", unit=None))
    if spec_added:
        left.append(
            BookLeft(
                text="Approve the outline again: the carry declared sections in it.",
                stage="outline",
                unit=None,
            )
        )
    return left


def _panel(plan: "CarryPlan", book: Path, members: list[Member], add: bool) -> BookPanel:
    drafts = [draft for draft, *_ in members]
    touched = frozenset(unit for *_, unit in members)
    texts = _texts(plan)
    chapters_ = [
        BookChapter(
            draft=draft_relpath(draft),
            book=draft_relpath(book),
            unit=unit,
            role=role,  # type: ignore[typeddict-item]
            state=state,
            state_after=books.after(state),
        )
        for draft, role, state, unit in members
    ]
    before = _aligned(book, drafts)
    with overlay.over(texts):
        now = _aligned(book, drafts)
    offered = _offered(plan, members, before, now)
    edit = _outline(plan, book, members, offered) if add else None
    if edit is not None:
        plan.spec_edit = edit
        texts = {**texts, edit[0]: edit[2]}
        with overlay.over(texts):
            now = _aligned(book, drafts)
    findings = [
        BookAlign(unit=unit, finding=line)
        for unit, report in now.items()
        for line in _fresh(_lines(before[unit]), _lines(report))
    ]
    return BookPanel(
        book=draft_relpath(book),
        chapters=chapters_,
        registry=_registry(book, touched, texts),
        align=findings,
        spec=offered,
        spec_added=edit is not None,
        left=_left(book, chapters_, edit is not None),
    )


def _offered(plan: "CarryPlan", members: list[Member], before: dict, now: dict) -> list[str]:
    target = next((unit for draft, role, _, unit in members if role == "target"), None)
    if target is None or target not in now or not now[target].get("written"):
        return []
    already = set(before[target].get("not_declared", []))
    return [title for title in now[target]["not_declared"] if title not in already]


def _outline(
    plan: "CarryPlan", book: Path, members: list[Member], offered: list[str]
) -> tuple[Path, str, str] | None:
    chapter = next(unit for _, role, _, unit in members if role == "target")
    path = spec_path(book)
    old = path.read_text(encoding="utf-8")
    new = spec_edit.declared(old, chapter, offered, draft_relpath(plan.source))
    return (path, old, new) if new != old else None


def panels(plan: "CarryPlan", add: bool) -> list[BookPanel]:
    return [_panel(plan, book, members, add) for book, members in _members(plan).items()]
