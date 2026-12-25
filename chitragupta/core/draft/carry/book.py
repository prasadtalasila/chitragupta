"""A carry's drafts as chapters of a book: where each stands, what the carry does to that, and what
is left for the author.
"""

from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import config
from chitragupta.core.draft import unit
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.spec import SPEC_MD, SpecError

STALE = "stale: draft changed since accepted"
ACCEPTED = "accepted"

Stage = Literal["outline", "chapters", "assemble"]


class BookChapter(TypedDict):
    draft: str
    book: str
    unit: str | None
    role: Literal["target", "source"]
    state: str | None
    state_after: str | None


class BookLeft(TypedDict):
    text: str
    stage: Stage
    unit: str | None


class BookAlign(TypedDict):
    unit: str
    finding: str


class BookPanel(TypedDict):
    book: str
    chapters: list[BookChapter]
    registry: list[list[str]]
    align: list[BookAlign]
    spec: list[str]
    spec_added: bool
    left: list[BookLeft]


def book_of(draft: Path) -> Path | None:
    root, folder = config.DRAFTS_DIR.resolve(), draft.resolve().parent
    while root in folder.parents:
        if (config.SPECS_DIR / folder.relative_to(root) / SPEC_MD).is_file():
            return config.DRAFTS_DIR / folder.relative_to(root)
        folder = folder.parent
    return None


def unit_of(book: Path, draft: Path) -> str | None:
    return next(
        (
            entry["id"]
            for entry in unit.acceptance_units(book)
            if unit.draft_path(book, entry["id"]).resolve() == draft.resolve()
        ),
        None,
    )


def refusal(draft: Path) -> str | None:
    """A draft of a book whose outline cannot be read is no end of a carry."""
    book = book_of(draft)
    if book is None:
        return None
    try:
        unit_of(book, draft)
    except (unit.UnitError, SpecError):
        return (
            f"{draft.name} belongs to a book whose outline does not parse: "
            f"`{prog_for('draft')} spec show {draft_relpath(book)}` lists the problems."
        )
    return None


def standing(draft: Path) -> tuple[Path, str | None, str | None] | None:
    """`(book, unit id, state)`, or None for a draft of no book."""
    book = book_of(draft)
    if book is None:
        return None
    found = unit_of(book, draft)
    return book, found, None if found is None else unit.state(book, found)


def after(state: str | None) -> str | None:
    return STALE if state == ACCEPTED else state
