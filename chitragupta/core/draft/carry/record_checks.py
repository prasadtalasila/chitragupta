"""What Undo checks a carry record and its effects against: the record's
id, target and kind, the shape a carry writes its record in, the dossier
files a carry may name, and the figure files another draft beside the
target still uses."""

import json
import re
from collections.abc import Callable
from pathlib import Path

from chitragupta.core.draft.carry import CARRIES_DIR, CarryRefused, book, math_rows, refs
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    OUTLINE_MD,
    REJECTED_MD,
    SCOPE_MD,
    SECTIONS_MD,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.draft.spec import spec_path
from chitragupta.core.refusals import NotFound

RECORD_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")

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
    "spec": lambda held: held is None or _fields(held, {"path": str, "sha256": str, "before": str}),
    "citekeys": _strings,
    "glossary": _strings,
    "figures": _strings,
}


def misshapen(record: dict) -> str | None:
    """The first field of `record` that is missing or of the wrong shape."""
    return next((name for name, shaped in SHAPE.items() if not shaped(record.get(name))), None)


def outline(target: Path, record: dict) -> tuple[Path, str] | None:
    """The outline a carry declared sections in, and its text before; refused
    unless it is the outline of the book `target` is in."""
    held = record.get("spec")
    if held is None:
        return None
    where = book.book_of(target)
    path = spec_path(where) if where else None
    if path is None or held["path"] != draft_relpath(path):
        raise CarryRefused(
            f"The record names {held['path']} as an outline it changed, which is not the "
            "outline of the book the target is in; nothing was undone."
        )
    return path, held["before"]


def _record_path(target: Path, carry: str) -> Path:
    path = dossier_dir(target) / CARRIES_DIR / f"{carry}.json"
    if not RECORD_ID.match(carry) or not path.is_file() or path.is_symlink():
        raise NotFound(f"{draft_relpath(target)} has no carry {carry!r} to undo.")
    return path


def load(target: Path, carry: str) -> tuple[Path, dict]:
    """The record of carry `carry` into `target`, refused unless it is one a
    carry into `target` with that id could have written."""
    path = _record_path(target, carry)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        record = None
    if not isinstance(record, dict):
        raise CarryRefused(f"{path.name} is not a carry record; nothing was undone.")
    named = (record.get("id"), record.get("target"), record.get("kind"))
    if named[:2] != (carry, draft_relpath(target)) or named[2] not in ("copy", "move"):
        raise CarryRefused(
            f"{path.name} is not the record of a carry {carry} into {draft_relpath(target)}; "
            "nothing was undone."
        )
    bad = misshapen(record)
    if bad is not None:
        raise CarryRefused(
            f"{path.name} is not a whole carry record: its {bad} is missing or malformed; "
            "nothing was undone."
        )
    return path, record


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
