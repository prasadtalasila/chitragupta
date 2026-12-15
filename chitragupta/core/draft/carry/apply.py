"""Writing a planned carry: refuse if anything it read has moved, snapshot
each draft it writes, write every file through `write_atomically` in the
plan's order (the target's files and draft, then a move's source draft
and its dossier), then the carry record and the `revisions.md` entries.
A failure at any write or append, an interrupt too, puts back every file
already written from the bytes held before it, deletes every file created
and removes every directory made (`put_back`), so a failed carry leaves
the drafts as they were and no record; the snapshots stay. A file the plan
creates that exists by the write is refused, never overwritten."""

import hashlib
import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.carry import CARRIES_DIR, CarryRefused, dossier_edits
from chitragupta.core.draft.carry.assets import confined
from chitragupta.core.draft.carry.fingerprints import digest
from chitragupta.core.draft.carry.plan import CarryPlan
from chitragupta.core.draft.carry.put_back import Held
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import MANUAL, take
from chitragupta.core.refusals import Conflict

SNAPSHOT_PREFIX = "carry-before-"


class Applied(TypedDict):
    carry: str
    record: str
    snapshots: list[str]


class _Digested(TypedDict):
    path: str
    sha256: str


def _stale(plan: CarryPlan) -> list[str]:
    return [
        path for path, held in plan.expect.items() if digest(config.PROJECT_ROOT / path) != held
    ]


def snapshot(draft: Path, stamp: str, prefix: str = SNAPSHOT_PREFIX) -> str:
    """The unconditional snapshot of `draft`, its figures and its dossier,
    labelled alike whichever front end carries."""
    label = f"{prefix}{stamp}-{secrets.token_hex(2)}"
    taken = take(draft, trigger=MANUAL, label=label, with_dossier=True)
    return taken.path.name  # type: ignore[union-attr]


def _digested(paths: list[Path], plan: CarryPlan) -> list[_Digested]:
    return [
        _Digested(path=draft_relpath(path), sha256=hashlib.sha256(plan.writes[path]).hexdigest())
        for path in paths
    ]


def _record(plan: CarryPlan, carry: str, snapshots: list[str]) -> dict:
    written = [path for path in plan.writes if path not in plan.created]
    return {
        "id": carry,
        "at": datetime.now().isoformat(timespec="seconds"),
        "kind": "move" if plan.move else "copy",
        "source": draft_relpath(plan.source),
        "target": draft_relpath(plan.target),
        "selection": plan.selection,
        "position": plan.position,
        "snapshots": snapshots,
        "written": _digested(written, plan),
        "created": _digested([path for path in plan.writes if path in plan.created], plan),
        "removed_rejected_rows": [row for paper in plan.reopened for row in paper["rows"]],
        "choices": plan.choices,
        "citekeys": [key["citekey"] for key in plan.keys],
        "glossary": plan.glossary,
        "figures": [found["target"] for found in plan.files if found["action"] != "dropped"],
    }


def append(path: Path, text: str) -> None:
    held = dossier_edits.read(path)
    with path.open("a", encoding="utf-8", newline="") as handle:
        handle.write(dossier_edits.appended(held, text)[len(held) :])


def carry_roots(drafts: list[Path]) -> list[Path]:
    """The only directories a carry, or its Undo, writes in."""
    return [*(dossier_dir(draft) for draft in drafts), *(draft.parent for draft in drafts)]


def _confined(path: Path, roots: list[Path]) -> None:
    # Checked again at the write, since a symlink can appear after the plan.
    held = [root for root in roots if path.is_relative_to(root)]
    if not held:
        raise CarryRefused(
            f"{path} lies outside the directories a carry writes in; nothing was written."
        )
    confined(path, max(held, key=lambda found: len(found.parts)))


def _absent(path: Path) -> None:
    if path.exists() or path.is_symlink():
        raise Conflict(
            f"{draft_relpath(path)} was created since the carry was planned; nothing was "
            "written. Plan it again."
        )


def _write(plan: CarryPlan, writes: dict[Path, bytes], roots: list[Path], held: Held) -> None:
    for path, raw in writes.items():
        _confined(path, roots)
        if path in plan.created:
            _absent(path)
        held.hold(path)
        held.make_parent(path)
        write_atomically(path, raw)
    for path, text in plan.appends.items():
        held.hold(path)
        append(path, text)


def apply_carry(plan: CarryPlan) -> Applied:
    stale = _stale(plan)
    if stale:
        raise Conflict(
            f"{', '.join(stale)} changed since the carry was planned; nothing was written. "
            "Plan it again."
        )
    roots = carry_roots([plan.target, plan.source])
    for path in [*plan.writes, *plan.appends]:
        _confined(path, roots)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    drafts = [plan.target, plan.source] if plan.move else [plan.target]
    snapshots = [snapshot(draft, stamp) for draft in drafts]
    carry = f"{stamp}-{secrets.token_hex(2)}"
    record = dossier_dir(plan.target) / CARRIES_DIR / f"{carry}.json"
    body = json.dumps(_record(plan, carry, snapshots), indent=2, ensure_ascii=False) + "\n"
    held = Held()
    try:
        _write(plan, {**plan.writes, record: body.encode("utf-8")}, roots, held)
    except BaseException as error:
        held.put_back("The carry", snapshots, error)
        raise
    return Applied(carry=carry, record=draft_relpath(record), snapshots=snapshots)
