"""The five argument fields in `scope.md`'s header block.

Written only by the author: `init` ships them empty, no skill fills
them, and an empty or absent field means the checks that read it are
skipped (docs/DOSSIER.md).
"""

import re
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.draft.dossier import SCOPE_MD, DossierError, dossier_dir

_FIELD = re.compile(r"^-[ \t]+(?P<key>[a-z_.]+):[ \t]*(?P<value>.*?)[ \t]*$")
_ITEM = re.compile(r"^[ \t]+[-*+][ \t]+(?P<item>.*?)[ \t]*$")
_ARROW = " -> "
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


class Objection(NamedTuple):
    text: str
    section: str


class ArgumentFields(NamedTuple):
    condition: "str | None"
    consequence: "str | None"
    question: "str | None"
    key_terms: "tuple[str, ...]"
    objections: "tuple[Objection, ...]"


def _header(text: str) -> "list[str]":
    lines = []
    for line in _HTML_COMMENT.sub("", text).splitlines():
        if line.startswith("## "):
            break
        lines.append(line)
    return lines


def _fields(lines: "list[str]") -> "dict[str, tuple[str, list[str]]]":
    found: "dict[str, tuple[str, list[str]]]" = {}
    current: "list[str] | None" = None
    for line in lines:
        field = _FIELD.match(line)
        if field:
            current = []
            found[field.group("key")] = (field.group("value"), current)
            continue
        item = _ITEM.match(line)
        if item and current is not None:
            current.append(item.group("item"))
        elif line.strip():
            current = None
    return found


def _items(value: str, sub: "list[str]") -> "list[str]":
    parts = sub or value.split(",")
    return [part.strip() for part in parts if part.strip()]


def _objection(item: str) -> Objection:
    text, arrow, section = item.partition(_ARROW)
    return Objection(text.strip(), section.strip() if arrow else "")


def argument_fields(draft: Path) -> ArgumentFields:
    """The draft's argument fields; every one empty for no dossier, no
    `scope.md` or an unfilled bullet. Never raises on a malformed value."""
    try:
        scope = dossier_dir(draft) / SCOPE_MD
    except DossierError:
        return ArgumentFields(None, None, None, (), ())
    if not scope.is_file():
        return ArgumentFields(None, None, None, (), ())
    found = _fields(_header(scope.read_text(encoding="utf-8")))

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
