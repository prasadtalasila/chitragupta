"""Undoing one carry from its record. Never `rollback()`, which writes back
every file a snapshot holds: Undo touches only the files the carry wrote
or created, and only while each still has the digest the carry left.
Every path is checked, as at the carry, to land inside one of the two
drafts' directories with no symlink on the way, at each write and delete.
The record is trusted no further than a command could have written it:
its id, target and source must be the ones asked for, and each path it
names must be one that kind of carry writes. Each draft Undo writes is
snapshotted first, so an Undo can itself be undone. `revisions.md` is
only ever appended to."""

import json
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.carry import (
    CARRIES_DIR,
    CarryRefused,
    Choice,
    dossier_edits,
    math_rows,
    refs,
)
from chitragupta.core.draft.carry.apply import append, carry_roots, snapshot
from chitragupta.core.draft.carry.assets import confined
from chitragupta.core.draft.carry.plan import CarryPosition, CarrySelection, digest, why_not
from chitragupta.core.draft.dossier import (
    EVIDENCE_MD,
    OUTLINE_MD,
    REJECTED_MD,
    REVISIONS_MD,
    SCOPE_MD,
    SECTIONS_MD,
    dossier_dir,
    draft_relpath,
)
from chitragupta.core.draft.dossier._rollback import snapshot_files
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.refusals import Conflict, NotFound, Refusal

RECORD_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")
UNDO_PREFIX = "undo-carry-before-"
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
    "position": lambda held: _fields(held, {"kind": str, "heading": (str, type(None)), "line": int}),
    "snapshots": _strings,
    "written": _each({"path": str, "sha256": str}),
    "created": _each({"path": str, "sha256": str}),
    "removed_rejected_rows": _strings,
    "choices": _each(CHOICE),
    "citekeys": _strings,
    "glossary": _strings,
    "figures": _strings,
}


class CarryListed(TypedDict):
    id: str
    at: str
    kind: Literal["copy", "move"]
    source: str
    target: str
    selection: CarrySelection
    position: CarryPosition
    citekeys: list[str]
    glossary: list[str]
    figures: list[str]
    snapshots: list[str]
    written: list[str]
    created: list[str]
    choices: list[Choice]
    removed_rejected_rows: list[str]
    undoable: bool
    changed: str | None
    reason: str | None
    readable: bool


class Undone(TypedDict):
    carry: str
    kind: Literal["copy", "move"]
    source: str
    target: str
    restored: list[str]
    deleted: list[str]
    snapshots: list[str]
    warnings: list[str]


def _record_path(target: Path, carry: str) -> Path:
    path = dossier_dir(target) / CARRIES_DIR / f"{carry}.json"
    if not RECORD_ID.match(carry) or not path.is_file() or path.is_symlink():
        raise NotFound(f"{draft_relpath(target)} has no carry {carry!r} to undo.")
    return path


def _load(target: Path, carry: str) -> tuple[Path, dict]:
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
    bad = next((name for name, shaped in SHAPE.items() if not shaped(record.get(name))), None)
    if bad is not None:
        raise CarryRefused(
            f"{path.name} is not a whole carry record: its {bad} is missing or malformed; "
            "nothing was undone."
        )
    return path, record


def _live(path: str) -> Path:
    return config.PROJECT_ROOT / path


def _changed(record: dict) -> str | None:
    for entry in record["written"] + record["created"]:
        if digest(_live(entry["path"])) != entry["sha256"]:
            return entry["path"]
    return None


def _drafts(target: Path, record: dict) -> list[Path]:
    if record["kind"] != "move":
        return [target]
    source = record["source"]
    found = None if draft_problem(source) else _live(source)
    if found is None or found == target or not found.is_file() or why_not(found):
        raise CarryRefused(
            f"The record names {source!r} as the source of a move, which is not another "
            "draft a carry could write; nothing was undone."
        )
    return [target, found]


def _allowed(path: Path, drafts: list[Path], created: bool) -> bool:
    if path in drafts:
        return not created
    if any(path.parent == dossier_dir(draft) for draft in drafts):
        return path.name in CARRIED_DOSSIER
    beside = path.is_relative_to(drafts[0].parent) and bool(draft_problem(draft_relpath(path)))
    return created and beside


def _listed_paths(record: dict, drafts: list[Path]) -> None:
    for key in ("written", "created"):
        for entry in record[key]:
            if not _allowed(_live(entry["path"]), drafts, key == "created"):
                raise CarryRefused(
                    f"The record names {entry['path']}, which no {record['kind']} writes; "
                    "nothing was undone."
                )


def _inside(path: Path, roots: list[Path]) -> Path:
    # `_allowed` has already kept `path` under one of `roots`.
    held = [root for root in roots if path.is_relative_to(root)]
    return confined(path, max(held, key=lambda root: len(root.parts)))


def _planned(target: Path, record: dict) -> tuple[list[Path], dict[Path, Path], list[Path]]:
    """The drafts, each changed file with its snapshot copy, and each
    created file; refuses, touching nothing, when Undo cannot be whole."""
    drafts = _drafts(target, record)
    _listed_paths(record, drafts)
    changed = _changed(record)
    if changed is not None:
        raise Conflict(
            f"{changed} changed after the carry; Undo would overwrite that edit, "
            "so nothing was undone."
        )
    held: dict[str, Path] = {}
    for draft, name in zip(drafts, record["snapshots"]):
        held.update(
            {draft_relpath(live): copy for live, copy in snapshot_files(draft, name).items()}
        )
    missing = [entry["path"] for entry in record["written"] if entry["path"] not in held]
    if missing:
        raise CarryRefused(f"The snapshot holds no copy of {missing[0]}; nothing was undone.")
    roots = carry_roots(drafts)
    # The carry's own order reversed: a move's source side first, each
    # draft's dossier around its draft so no draft cites a missing block.
    written = reversed(record["written"])
    restore = {_inside(_live(e["path"]), roots): held[e["path"]] for e in written}
    created = [_inside(_live(entry["path"]), roots) for entry in record["created"]]
    return drafts, restore, created


def _listed(target: Path, record: dict) -> CarryListed:
    try:
        _planned(target, record)
        reason = None
    except Refusal as exc:
        reason = str(exc)
    fields = ("id", "at", "kind", "source", "target", "selection", "position", "citekeys")
    held = ("glossary", "figures", "snapshots", "choices", "removed_rejected_rows")
    return CarryListed(  # type: ignore[typeddict-item]
        **{name: record[name] for name in fields + held},
        written=[entry["path"] for entry in record["written"]],
        created=[entry["path"] for entry in record["created"]],
        undoable=reason is None,
        changed=_changed(record),
        reason=reason,
        readable=True,
    )


def _unreadable(target: Path, carry: str, reason: str) -> CarryListed:
    """A record Undo cannot read, listed by its file name so it is seen."""
    day, time = carry[:8], carry[9:15]
    at = f"{day[:4]}-{day[4:6]}-{day[6:]}T{time[:2]}:{time[2:4]}:{time[4:]}"
    nothing = CarryPosition(kind="end", heading=None, line=0)
    return CarryListed(
        id=carry,
        at=at,
        kind="copy",
        source="",
        target=draft_relpath(target),
        selection=CarrySelection(kind="blocks", value="", start=0, end=0, snapped=False),
        position=nothing,
        citekeys=[],
        glossary=[],
        figures=[],
        snapshots=[],
        written=[],
        created=[],
        choices=[],
        removed_rejected_rows=[],
        undoable=False,
        changed=None,
        reason=reason,
        readable=False,
    )


def carry_records(target: Path) -> list[CarryListed]:
    """The carries into `target`, newest first, each with whether Undo holds."""
    target = _live(draft_relpath(target))
    folder = dossier_dir(target) / CARRIES_DIR
    found = []
    named = sorted(folder.glob("*.json")) if folder.is_dir() else []
    for path in (path for path in named if RECORD_ID.match(path.stem)):
        try:
            found.append(_listed(target, _load(target, path.stem)[1]))
        except Refusal as exc:
            found.append(_unreadable(target, path.stem, str(exc)))
    return sorted(found, key=lambda record: record["id"], reverse=True)


def _logged(drafts: list[Path], record: dict, restored: list[str], deleted: list[str]) -> None:
    what = f"{record['selection']['kind']} {record['selection']['value']!r}"
    lines = [f"Restored: {', '.join(restored) or 'none'}.", f"Deleted: {', '.join(deleted)}."]
    sides = [f"from {record['source']}", f"to {record['target']}"]
    for draft, side in zip(drafts, sides):
        title = f"undid carry {record['id']} ({record['kind']}) {side}: {what}"
        append(
            dossier_edits.unlinked(dossier_dir(draft) / REVISIONS_MD),
            dossier_edits.entry(title, lines),
        )


def _used_elsewhere(created: list[Path], drafts: list[Path]) -> list[str]:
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


def undo_drafts(target: Path, carry: str) -> list[str]:
    """The drafts Undo of `carry` would write: the target, and a move's source."""
    target = _live(draft_relpath(target))
    return [draft_relpath(draft) for draft in _drafts(target, _load(target, carry)[1])]


def undo_carry(target: Path, carry: str) -> Undone:
    """Puts back what carry `carry` into `target` changed and deletes what
    it created, its record last; refuses, writing nothing, if any of
    those files changed since."""
    target = _live(draft_relpath(target))
    path, record = _load(target, carry)
    drafts, restore, created = _planned(target, record)
    roots = carry_roots(drafts)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snapshots = [snapshot(draft, stamp, UNDO_PREFIX) for draft in drafts]
    for live, copy in restore.items():
        write_atomically(_inside(live, roots), copy.read_bytes())
    warnings = _used_elsewhere(created, drafts)
    for live in [*created, path]:
        _inside(live, roots).unlink(missing_ok=True)
    restored = [draft_relpath(live) for live in restore]
    deleted = [draft_relpath(live) for live in [*created, path]]
    _logged(drafts, record, restored, deleted)
    return Undone(
        carry=carry,
        kind=record["kind"],
        source=record["source"],
        target=record["target"],
        restored=restored,
        deleted=deleted,
        snapshots=snapshots,
        warnings=warnings,
    )
