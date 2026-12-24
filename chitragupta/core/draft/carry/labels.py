"""In-text labels a carried text defines that its target, or the target's book, already defines:
each is renamed `-2`, `-3`, ... and the references inside the carried text follow. The source keeps
its own.
"""

import re
from collections.abc import Callable
from pathlib import Path

from chitragupta.core.draft import citation_gate, registry, unit
from chitragupta.core.draft.carry import book
from chitragupta.core.draft.carry.refs import _swap, outside_code

_DEFINES = (registry._MD_LABEL, registry._TEX_LABEL)
_MD_REFERENCE = registry._MD_REFERENCE
_TEX_REFERENCE = registry._TEX_REFERENCE


def _defined(text: str, latex: bool = False) -> set[str]:
    return registry.labels(citation_gate._blank_code(text, latex=latex))


def taken(target: Path, text: str) -> set[str]:
    found = _defined(text, citation_gate.is_latex(target))
    where = book.book_of(target)
    if where is None:
        return found
    found |= {entry["id"] for entry in unit.outline(where)}
    for entry in unit.acceptance_units(where):
        path = unit.draft_path(where, entry["id"])
        if path.is_file() and path.resolve() != target.resolve():
            found |= _defined(path.read_text(encoding="utf-8"), citation_gate.is_latex(path))
    return found


def _ids(pattern: re.Pattern[str], text: str) -> list[str]:
    return [found for match in pattern.finditer(text) for found in match.group(1).split(",")]


def _in_lists(old: str, new: str) -> Callable[[str], str]:
    def replace(match: re.Match[str]) -> str:
        ids = [new if found.strip() == old else found for found in match.group(1).split(",")]
        return match.group(0)[: match.start(1) - match.start(0)] + ",".join(ids) + "}"

    return lambda text: _TEX_REFERENCE.sub(replace, text)


def _renamed(text: str, old: str, new: str, latex: bool) -> str:
    def change(part: str) -> str:
        for pattern in (*_DEFINES, _MD_REFERENCE):
            part = _swap(pattern, 1, old, new)(part)
        return _in_lists(old, new)(part)

    return outside_code(change, latex=latex)(text)


def unique(text: str, held: set[str], *, latex: bool = False) -> tuple[str, list[str]]:
    """Code is left as it is: a label it shows is defined by nothing."""
    blanked = citation_gate._blank_code(text, latex=latex)
    mine = [found for pattern in _DEFINES for found in _ids(pattern, blanked)]
    seen = set(mine)
    notes = []
    for old in dict.fromkeys(mine):
        if old not in held:
            continue
        number = 2
        while f"{old}-{number}" in held or f"{old}-{number}" in seen:
            number += 1
        new = f"{old}-{number}"
        text = _renamed(text, old, new, latex)
        seen.add(new)
        notes.append(f"The carried label `{old}` is `{new}`: `{old}` is defined already.")
    return text, notes
