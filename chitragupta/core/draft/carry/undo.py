"""Undoing one carry from its record. Never `rollback()`, which writes back
every file a snapshot holds: Undo touches only the files the carry wrote
or created, and only while each still has the digest the carry left.
Every path is checked, as at the carry, to land inside one of the two
drafts' directories with no symlink on the way, at each write and delete.
The record is trusted no further than a command could have written it:
its id, target and source must be the ones asked for, and each path it
names must be one that kind of carry writes. Each draft Undo writes is
snapshotted first, so an Undo can itself be undone. Undo is one redo-journal
transaction (`core/_journal.py`), as the carry is: before its commit nothing
is undone and the carry stays undoable; after it a file not yet placed is
named in `unplaced`. An abandoned journal on the target is finished first."""

import secrets
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config
from chitragupta.core._journal import Delete, Step, Unplaced, Write, recover, run
from chitragupta.core._journal_steps import _not_written
from chitragupta.core.draft.authorship import person_step
from chitragupta.core.draft.carry import (
    CARRIES_DIR,
    CarryRefused,
    Choice,
    dossier_edits,
    record_checks,
)
from chitragupta.core.draft.carry.apply import carry_roots, snapshot
from chitragupta.core.draft.carry.assets import anchored, inside
from chitragupta.core.draft.carry.fingerprints import digest, digest_of
from chitragupta.core.draft.carry.plan import CarryPosition, CarrySelection, why_not
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._rollback import snapshot_files
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.refusals import Conflict, Refusal

UNDO_PREFIX = "undo-carry-before-"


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
    overwritten: list[str]
    unplaced: list[Unplaced]


def _live(path: str) -> Path:
    return anchored(config.PROJECT_ROOT / path)


def _changed(record: dict) -> str | None:
    held = [record["spec"]] if record.get("spec") else []
    for entry in record["written"] + record["created"] + held:
        if digest(_live(entry["path"])) != entry["sha256"]:
            return entry["path"]
    return None


def _refuse_if_changed(record: dict, logs: dict[Path, str]) -> None:
    changed = _changed(record)
    if changed is not None:
        raise Conflict(
            f"{changed} changed after the carry; Undo would overwrite that edit, "
            "so nothing was undone."
        )
    for log, held in logs.items():
        if digest(log) != held:
            raise Conflict(f"{draft_relpath(log)} changed during the Undo; nothing was undone.")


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
        return path.name in record_checks.CARRIED_DOSSIER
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


def _planned(
    target: Path, record: dict
) -> tuple[list[Path], dict[Path, Path], list[Path], tuple[Path, str] | None]:
    """The drafts, each changed file with its snapshot copy, and each
    created file; refuses, touching nothing, when Undo cannot be whole."""
    drafts = _drafts(target, record)
    _listed_paths(record, drafts)
    outline = record_checks.outline(target, record)
    _refuse_if_changed(record, {})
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
    restore = {inside(_live(e["path"]), roots): held[e["path"]] for e in written}
    created = [inside(_live(entry["path"]), roots) for entry in record["created"]]
    return drafts, restore, created, outline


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
    for path in (path for path in named if record_checks.RECORD_ID.match(path.stem)):
        try:
            found.append(_listed(target, record_checks.load(target, path.stem)[1]))
        except Refusal as exc:
            found.append(_unreadable(target, path.stem, str(exc)))
    return sorted(found, key=lambda record: record["id"], reverse=True)


def _logs(drafts: list[Path], record: dict, done: tuple[list[str], list[str]]) -> dict[Write, str]:
    """Each draft's `revisions.md` write, with the digest of the bytes it
    was built from, so an append made since is caught before the commit."""
    what = f"{record['selection']['kind']} {record['selection']['value']!r}"
    restored, deleted = done
    lines = [f"Restored: {', '.join(restored) or 'none'}.", f"Deleted: {', '.join(deleted)}."]
    sides = [f"from {record['source']}", f"to {record['target']}"]
    steps = {}
    for draft, side in zip(drafts, sides):
        title = f"undid carry {record['id']} ({record['kind']}) {side}: {what}"
        log, text = dossier_edits.logged(draft, title, lines)
        raw = log.read_bytes() if log.is_file() else None
        whole = dossier_edits.appended("" if raw is None else raw.decode("utf-8"), text)
        held = "" if raw is None else digest_of(raw)
        steps[Write(anchored(log), whole.encode("utf-8"))] = held
    return steps


def undo_drafts(target: Path, carry: str) -> list[str]:
    """The drafts Undo of `carry` would write: the target, and a move's source."""
    target = _live(draft_relpath(target))
    return [draft_relpath(draft) for draft in _drafts(target, record_checks.load(target, carry)[1])]


def undo_carry(target: Path, carry: str) -> Undone:
    """Puts back what carry `carry` into `target` changed and deletes what
    it created, its record last; refuses, writing nothing, if any of
    those files changed since."""
    target = _live(draft_relpath(target))
    try:
        recover([target, dossier_dir(target) / CARRIES_DIR / f"{carry}.json"])
    except OSError as exc:
        raise _not_written("The Undo", exc) from exc
    path, record = record_checks.load(target, carry)
    drafts, restore, created, outline = _planned(target, record)
    roots = carry_roots(drafts, outline[0] if outline else None)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snapshots = [snapshot(draft, stamp, UNDO_PREFIX) for draft in drafts]
    restored = [draft_relpath(live) for live in [*restore, *([outline[0]] if outline else [])]]
    deleted = [draft_relpath(live) for live in [*created, path]]
    warnings = record_checks.used_elsewhere(created, drafts)
    steps: list[Step] = [Write(anchored(outline[0]), outline[1].encode("utf-8"))] if outline else []
    steps += [Write(live, copy.read_bytes()) for live, copy in restore.items()]
    steps += [Delete(anchored(live)) for live in [*created, path]]
    logs = _logs(drafts, record, (restored, deleted))
    held = {step.path: found for step, found in logs.items()}
    done = run(
        f"{stamp}-{secrets.token_hex(2)}",
        "The Undo",
        [*steps, *logs],
        guard=lambda found: inside(found, roots),
        before_commit=lambda: _refuse_if_changed(record, held),
    )
    person_step(*drafts)
    return Undone(
        carry=carry,
        kind=record["kind"],
        source=record["source"],
        target=record["target"],
        restored=restored,
        deleted=deleted,
        snapshots=snapshots,
        warnings=warnings,
        overwritten=done.overwritten,
        unplaced=done.unplaced,
    )
