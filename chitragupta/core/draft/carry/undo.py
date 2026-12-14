"""Undoing one carry from its record. Never `rollback()`, which writes back
every file a snapshot holds: Undo touches only the files the carry wrote
or created, and only while each still has the digest the carry left.
Every path is checked, as at the carry, to land inside one of the two
drafts' directories with no symlink on the way, at each write and delete.
`revisions.md` is only ever appended to."""

import json
import re
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.carry import CARRIES_DIR, CarryRefused, dossier_edits
from chitragupta.core.draft.carry.apply import append, carry_roots
from chitragupta.core.draft.carry.assets import confined
from chitragupta.core.draft.carry.plan import CarrySelection, digest
from chitragupta.core.draft.dossier import REVISIONS_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._rollback import snapshot_files
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.refusals import Conflict, NotFound, Refusal

RECORD_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")


class CarryListed(TypedDict):
    id: str
    at: str
    kind: Literal["copy", "move"]
    source: str
    target: str
    selection: CarrySelection
    citekeys: list[str]
    glossary: list[str]
    figures: list[str]
    snapshots: list[str]
    undoable: bool
    changed: str | None
    reason: str | None


class Undone(TypedDict):
    carry: str
    kind: Literal["copy", "move"]
    source: str
    target: str
    restored: list[str]
    deleted: list[str]


def _record_path(target: Path, carry: str) -> Path:
    path = dossier_dir(target) / CARRIES_DIR / f"{carry}.json"
    if not RECORD_ID.match(carry) or not path.is_file() or path.is_symlink():
        raise NotFound(f"{draft_relpath(target)} has no carry {carry!r} to undo.")
    return path


def _load(path: Path) -> dict:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        record = None
    if not isinstance(record, dict):
        raise CarryRefused(f"{path.name} is not a carry record; nothing was undone.")
    return record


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
    if draft_problem(record["source"]):
        raise CarryRefused(f"The record names {record['source']!r} as its source, not a draft.")
    return [target, _live(record["source"])]


def _inside(path: Path, roots: list[Path]) -> Path:
    held = [root for root in roots if path.is_relative_to(root)]
    if not held:
        raise CarryRefused(f"{path} lies outside both drafts' directories; nothing was undone.")
    return confined(path, max(held, key=lambda root: len(root.parts)))


def _planned(target: Path, record: dict) -> tuple[list[Path], dict[Path, Path], list[Path]]:
    """The drafts, each changed file with its snapshot copy, and each
    created file; refuses, touching nothing, when Undo cannot be whole."""
    drafts = _drafts(target, record)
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
    restore = {_inside(_live(e["path"]), roots): held[e["path"]] for e in record["written"]}
    created = [_inside(_live(entry["path"]), roots) for entry in record["created"]]
    return drafts, restore, created


def _listed(target: Path, record: dict) -> CarryListed:
    try:
        _planned(target, record)
        reason = None
    except Refusal as exc:
        reason = str(exc)
    fields = ("id", "at", "kind", "source", "target", "selection", "citekeys", "glossary")
    return CarryListed(  # type: ignore[typeddict-item]
        **{name: record[name] for name in fields},
        figures=record["figures"],
        snapshots=record["snapshots"],
        undoable=reason is None,
        changed=_changed(record),
        reason=reason,
    )


def carry_records(target: Path) -> list[CarryListed]:
    """The carries into `target`, newest first, each with whether Undo holds."""
    target = _live(draft_relpath(target))
    folder = dossier_dir(target) / CARRIES_DIR
    found = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            found.append(_listed(target, _load(_record_path(target, path.stem))))
        except Refusal:
            continue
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


def undo_drafts(target: Path, carry: str) -> list[str]:
    """The drafts Undo of `carry` would write: the target, and a move's source."""
    target = _live(draft_relpath(target))
    return [draft_relpath(draft) for draft in _drafts(target, _load(_record_path(target, carry)))]


def undo_carry(target: Path, carry: str) -> Undone:
    """Puts back what carry `carry` into `target` changed and deletes what
    it created, its record last; refuses, writing nothing, if any of
    those files changed since."""
    target = _live(draft_relpath(target))
    path = _record_path(target, carry)
    record = _load(path)
    drafts, restore, created = _planned(target, record)
    roots = carry_roots(drafts)
    for live, copy in restore.items():
        write_atomically(_inside(live, roots), copy.read_bytes())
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
    )
