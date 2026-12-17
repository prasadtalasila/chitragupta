"""In-text labels (`{#id}`, `\\label{id}`) a carried text defines that its
target, or the target's book, already defines: each is renamed `-2`, `-3`, ...
and the references inside the carried text follow. The source keeps its own."""

import re
from collections.abc import Callable
from pathlib import Path

from chitragupta.core.draft import registry, unit
from chitragupta.core.draft.carry import book
from chitragupta.core.draft.carry.refs import _swap

_DEFINES = (registry._MD_LABEL, registry._TEX_LABEL)
_MD_REFERENCE = registry._MD_REFERENCE
_TEX_REFERENCE = registry._TEX_REFERENCE


def taken(target: Path, text: str) -> set[str]:
    found = set(registry.labels(text))
    where = book.book_of(target)
    if where is None:
        return found
    found |= {entry["id"] for entry in unit.outline(where)}
    for entry in unit.acceptance_units(where):
        path = unit.draft_path(where, entry["id"])
        if path.is_file() and path.resolve() != target.resolve():
            found |= registry.labels(path.read_text(encoding="utf-8"))
    return found


def _ids(pattern: re.Pattern[str], text: str) -> list[str]:
    return [found for match in pattern.finditer(text) for found in match.group(1).split(",")]


def _in_lists(old: str, new: str) -> Callable[[str], str]:
    def replace(match: re.Match[str]) -> str:
        ids = [new if found.strip() == old else found for found in match.group(1).split(",")]
        return match.group(0)[: match.start(1) - match.start(0)] + ",".join(ids) + "}"

    return lambda text: _TEX_REFERENCE.sub(replace, text)


def _renamed(text: str, old: str, new: str) -> str:
    for pattern in (*_DEFINES, _MD_REFERENCE):
        text = _swap(pattern, 1, old, new)(text)
    return _in_lists(old, new)(text)


def unique(text: str, held: set[str]) -> tuple[str, list[str]]:
    """`text` with each label it defines that `held` has, renamed to the first
    free `-N`, and the references inside it following."""
    mine = [found for pattern in _DEFINES for found in _ids(pattern, text)]
    seen = set(mine)
    notes = []
    for old in dict.fromkeys(mine):
        if old not in held:
            continue
        number = 2
        while f"{old}-{number}" in held or f"{old}-{number}" in seen:
            number += 1
        new = f"{old}-{number}"
        text = _renamed(text, old, new)
        seen.add(new)
        notes.append(f"The carried label `{old}` is `{new}`: `{old}` is defined already.")
    return text, notes
