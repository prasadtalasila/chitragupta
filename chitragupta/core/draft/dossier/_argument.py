"""The five argument fields in `scope.md`'s header block. Written only by the author: no skill fills
them, and an empty or absent field means the checks that read it are skipped.
"""

from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft.dossier_files import DossierError, dossier_dir
from chitragupta.core.draft.scope_md import fields, text_of

_ARROW = " -> "


class Objection(NamedTuple):
    text: str
    section: str


class ArgumentFields(NamedTuple):
    condition: "str | None"
    consequence: "str | None"
    question: "str | None"
    key_terms: "tuple[str, ...]"
    objections: "tuple[Objection, ...]"


def _items(value: str, sub: "list[str]") -> "list[str]":
    parts = sub or value.split(",")
    return [part.strip() for part in parts if part.strip()]


def _objection(item: str) -> Objection:
    text, arrow, section = item.partition(_ARROW)
    return Objection(text.strip(), section.strip() if arrow else "")


def argument_fields(draft: Path) -> ArgumentFields:
    """Every one empty for no dossier, no `scope.md` or an unfilled bullet. Never raises on a
    malformed value.
    """
    try:
        found = fields(text_of(dossier_dir(draft)))
    except DossierError:
        return ArgumentFields(None, None, None, (), ())

    def single(key: str) -> "str | None":
        return found.get(key, ("", []))[0] or None

    def many(key: str) -> "list[str]":
        value, sub = found.get(key, ("", []))
        return _items(value, sub)

    return ArgumentFields(
        single("problem.condition"),
        single("problem.consequence"),
        single("question"),
        tuple(many("key_terms")),
        tuple(_objection(item) for item in many("objections") if item),
    )
