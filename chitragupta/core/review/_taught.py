"""What a book's earlier chapters taught: the glossary rows of every unit before the draft in the
outline, in book order, whether or not the unit was accepted. No model is used.
"""

import hashlib
import json
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.dossier import _glossary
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


def _empty(book: str | None = None, notes: list[str] | None = None) -> Taught:
    return {"terms": [], "no_glossary": [], "drafts": [], "book": book, "notes": notes or []}


def _units(book: Path) -> "list[dict] | str | None":
    try:
        if not spec.spec_path(book).is_file():
            return None
        return unit.acceptance_units(book)
    except spec.SpecError:
        return None
    except unit.UnitError as exc:
        return str(exc)


def _read(book: Path, earlier: list[dict], found: Taught) -> None:
    for entry in earlier:
        path = unit.draft_path(book, entry["id"])
        if not path.is_file():
            continue
        found["drafts"].append(str(path))
        rows = _glossary.glossary_entries(path)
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
    units = _units(book)
    if units is None or isinstance(units, str):
        return _empty(notes=[] if units is None else [units])
    ids = [entry["id"] for entry in units]
    if Path(draft).stem not in ids:
        return _empty()
    found = _empty(str(book))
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
