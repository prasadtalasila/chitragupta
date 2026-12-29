"""What a book's earlier chapters taught: the glossary rows of every unit before the draft in the
outline, in book order, whether or not the unit was accepted. No model is used.
"""

import hashlib
import json
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.dossier import DossierError, _glossary
from chitragupta.core.draft.registry._terms import term_key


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


def nothing_taught(book: str | None = None, notes: list[str] | None = None) -> Taught:
    return {"terms": [], "no_glossary": [], "drafts": [], "book": book, "notes": notes or []}


_UNREADABLE = (DossierError, unit.UnitError, OSError, UnicodeDecodeError)


def _units(book: Path) -> tuple[list[dict], list[str]] | None:
    try:
        if not spec.spec_path(book).is_file():
            return None
        return unit.acceptance_units(book), []
    except spec.SpecError:
        return None
    except (unit.UnitError, OSError, UnicodeDecodeError) as exc:
        return [], [f"The outline of {book} cannot be read: {exc}"]


def _read(book: Path, earlier: list[dict], found: Taught) -> None:
    for entry in earlier:
        try:
            path = unit.draft_path(book, entry["id"])
            if not path.is_file():
                continue
            found["drafts"].append(str(path))
            rows = _glossary.glossary_entries(path)
        except _UNREADABLE as exc:
            found["notes"].append(f"{entry['title']} is passed over: {exc}")
            continue
        if not rows:
            found["no_glossary"].append(entry["title"])
        found["terms"] += [
            {
                "term": row.term,
                "definition": " ".join(row.definition.split()),
                "unit": entry["id"],
                "title": entry["title"],
            }
            for row in rows
        ]


def taught(draft: Path) -> Taught:
    book = Path(draft).parent
    outline = _units(book)
    if outline is None or outline[1]:
        return nothing_taught(notes=[] if outline is None else outline[1])
    units = outline[0]
    ids = [entry["id"] for entry in units]
    if Path(draft).stem not in ids:
        return nothing_taught()
    found = nothing_taught(str(book))
    _read(book, units[: ids.index(Path(draft).stem)], found)
    return found


def fingerprints(found: Taught) -> dict[str, str]:
    rows: dict[str, list[list[str]]] = {}
    for row in found["terms"]:
        rows.setdefault(term_key(row["term"]), []).append([row["unit"], row["definition"]])
    return {
        key: hashlib.sha256(json.dumps(held).encode()).hexdigest() for key, held in rows.items()
    }


def moved(was: dict[str, str], now: dict[str, str]) -> bool:
    return any(now.get(key) != digest for key, digest in was.items())
