"""What a book's earlier chapters taught: the glossary rows of every unit before the draft in the
outline, in book order, whether or not the unit was accepted. No model is used. The outline is read
at each call, so a chapter that is moved teaches from its new place.
"""

import hashlib
import json
from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.dossier import DossierError, _glossary
from chitragupta.core.draft.registry.terms import term_key


class TaughtTerm(TypedDict):
    term: str
    definition: str
    unit: str
    title: str


class Taught(TypedDict):
    terms: list[TaughtTerm]
    no_glossary: list[str]
    drafts: list[str]
    book: str | None
    notes: list[str]


class Chapter(NamedTuple):
    unit: str
    title: str
    path: Path


class Before(NamedTuple):
    """The chapters before a draft, each a file that is there; `book` is None in no book."""

    book: Path | None
    # The draft's own title in the outline.
    title: str | None
    chapters: list[Chapter]
    notes: list[str]


def nothing_taught(book: str | None = None, notes: list[str] | None = None) -> Taught:
    return {"terms": [], "no_glossary": [], "drafts": [], "book": book, "notes": notes or []}


UNREADABLE = (DossierError, unit.UnitError, OSError, UnicodeDecodeError)


def _units(book: Path) -> tuple[list[dict], list[str]] | None:
    try:
        if not spec.spec_path(book).is_file():
            return None
        return unit.acceptance_units(book), []
    except spec.SpecError:
        return None
    except (unit.UnitError, OSError, UnicodeDecodeError) as exc:
        return [], [f"The outline of {book} cannot be read: {exc}"]


def passed_over(title: str, why: Exception) -> str:
    return f"{title} is passed over: {why}"


def before(draft: Path) -> Before:
    book = Path(draft).parent
    outline = _units(book)
    if outline is None or outline[1]:
        return Before(None, None, [], [] if outline is None else outline[1])
    titles = {entry["id"]: entry["title"] for entry in outline[0]}
    if Path(draft).stem not in titles:
        return Before(None, None, [], [])
    found = Before(book, titles[Path(draft).stem], [], [])
    for name in list(titles)[: list(titles).index(Path(draft).stem)]:
        try:
            path = unit.draft_path(book, name)
        except UNREADABLE as exc:
            found.notes.append(passed_over(titles[name], exc))
            continue
        if path.is_file():
            found.chapters.append(Chapter(name, titles[name], path))
    return found


def taught_by(earlier: Before) -> Taught:
    found = nothing_taught(earlier.book and str(earlier.book), [*earlier.notes])
    for chapter in earlier.chapters:
        found["drafts"].append(str(chapter.path))
        try:
            rows = _glossary.glossary_entries(chapter.path)
        except UNREADABLE as exc:
            found["notes"].append(passed_over(chapter.title, exc))
            continue
        if not rows:
            found["no_glossary"].append(chapter.title)
        found["terms"] += [
            {
                "term": row.term,
                "definition": " ".join(row.definition.split()),
                "unit": chapter.unit,
                "title": chapter.title,
            }
            for row in rows
        ]
    return found


def taught(draft: Path) -> Taught:
    return taught_by(before(draft))


def fingerprints(found: Taught) -> dict[str, str]:
    rows: dict[str, list[list[str]]] = {}
    for row in found["terms"]:
        rows.setdefault(term_key(row["term"]), []).append([row["unit"], row["definition"]])
    return {
        key: hashlib.sha256(json.dumps(held).encode()).hexdigest() for key, held in rows.items()
    }


def moved(was: dict[str, str], now: dict[str, str]) -> bool:
    return any(now.get(key) != digest for key, digest in was.items())
