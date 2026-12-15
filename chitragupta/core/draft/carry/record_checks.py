"""What Undo checks a carry record and its effects against: the shape a
carry writes its record in, the dossier files a carry may name, and the
figure files another draft beside the target still uses."""

from collections.abc import Callable
from pathlib import Path

from chitragupta.core.draft.carry import math_rows, refs
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    OUTLINE_MD,
    REJECTED_MD,
    SCOPE_MD,
    SECTIONS_MD,
    draft_relpath,
)

# The dossier files a carry writes or creates; `revisions.md` is only
# appended to, so a record naming it, or any other file, is refused.
CARRIED_DOSSIER = frozenset(
    {EVIDENCE_MD, REJECTED_MD, SCOPE_MD, OUTLINE_MD, SECTIONS_MD, math_rows.MAPPING_FILENAME}
)


def _strings(held: object) -> bool:
    return isinstance(held, list) and all(isinstance(item, str) for item in held)


def _fields(held: object, kinds: dict[str, type | tuple[type, ...]]) -> bool:
    return isinstance(held, dict) and all(isinstance(held.get(k), t) for k, t in kinds.items())


def _each(kinds: dict[str, type | tuple[type, ...]]) -> Callable[[object], bool]:
    return lambda held: isinstance(held, list) and all(_fields(item, kinds) for item in held)


CHOICE = {"choice": str, "subject": str, "taken": str, "default": bool, "flag": str, "others": list}
SHAPE: dict[str, Callable[[object], bool]] = {
    "at": lambda held: isinstance(held, str),
    "source": lambda held: isinstance(held, str),
    "selection": lambda held: _fields(
        held, {"kind": str, "value": str, "start": int, "end": int, "snapped": bool}
    ),
    "position": lambda held: _fields(
        held, {"kind": str, "heading": (str, type(None)), "line": int}
    ),
    "snapshots": _strings,
    "written": _each({"path": str, "sha256": str}),
    "created": _each({"path": str, "sha256": str}),
    "removed_rejected_rows": _strings,
    "choices": _each(CHOICE),
    "citekeys": _strings,
    "glossary": _strings,
    "figures": _strings,
}


def misshapen(record: dict) -> str | None:
    """The first field of `record` that is missing or of the wrong shape."""
    return next((name for name, shaped in SHAPE.items() if not shaped(record.get(name))), None)


def used_elsewhere(created: list[Path], drafts: list[Path]) -> list[str]:
    """A figure or image file Undo deletes that another draft beside it names."""
    found = []
    folder = drafts[0].parent
    for path in created:
        if not path.is_relative_to(folder):
            continue
        spelled = path.relative_to(folder).as_posix()
        for other in sorted(set(folder.glob("*.md")) - set(drafts)):
            text = other.read_bytes().decode("utf-8", errors="replace")
            named = {refs.image_path(ref) for ref in refs.images(text)}
            named |= {f"{ref}{path.suffix}" for ref in refs.figure_markers(text)}
            if spelled in named:
                found.append(f"{draft_relpath(path)} was deleted, and {other.name} uses it.")
    return found
