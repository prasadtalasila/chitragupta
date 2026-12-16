"""Writing a planned carry: refuse if anything it read has moved, snapshot
each draft it writes, then write every file in one redo-journal transaction
(`core/_journal.py`): the plan's files in its order (the target's files and
draft, then a move's source draft and its dossier), the carry record, then
each `revisions.md` whole with its entry. A failure or interrupt before the
commit writes nothing and leaves no record; the snapshots stay. After it the
carry stands, and a file not yet placed is named in `unplaced` for the next
carry or Undo on these drafts, or the next webapp start, to place. A file
the plan creates that exists by the commit is refused, never overwritten.
`Held` and `append` are Undo's put-back, until Undo writes through the
journal too."""

import hashlib
import json
import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core._journal import Step, Unplaced, Write, run
from chitragupta.core.draft.carry import CARRIES_DIR, dossier_edits
from chitragupta.core.draft.carry.assets import inside
from chitragupta.core.draft.carry.fingerprints import digest
from chitragupta.core.draft.carry.plan import CarryPlan
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import MANUAL, take
from chitragupta.core.refusals import Conflict

SNAPSHOT_PREFIX = "carry-before-"


class Applied(TypedDict):
    carry: str
    record: str
    snapshots: list[str]
    overwritten: list[str]
    unplaced: list[Unplaced]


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


def _refuse_stale(plan: CarryPlan) -> None:
    stale = _stale(plan)
    if stale:
        raise Conflict(
            f"{', '.join(stale)} changed since the carry was planned; nothing was written. "
            "Plan it again."
        )


def _unmoved(plan: CarryPlan) -> None:
    for path in sorted(plan.created):
        if path.exists() or path.is_symlink():
            raise Conflict(
                f"{draft_relpath(path)} was created since the carry was planned; nothing was "
                "written. Plan it again."
            )
    _refuse_stale(plan)


def _anchored(path: Path) -> Path:
    # As the journal spells a path when it places it, so its guard matches the roots.
    return config.PROJECT_ROOT / os.path.relpath(path, config.PROJECT_ROOT)


def _steps(plan: CarryPlan, record: Path, body: str) -> list[Step]:
    steps: list[Step] = [Write(_anchored(path), raw) for path, raw in plan.writes.items()]
    steps.append(Write(_anchored(record), body.encode("utf-8")))
    return steps + [
        Write(
            _anchored(path),
            dossier_edits.appended(dossier_edits.read(path), text).encode("utf-8"),
        )
        for path, text in plan.appends.items()
    ]


def apply_carry(plan: CarryPlan) -> Applied:
    _refuse_stale(plan)
    roots = carry_roots([_anchored(plan.target), _anchored(plan.source)])
    for path in [*plan.writes, *plan.appends]:
        inside(_anchored(path), roots)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    drafts = [plan.target, plan.source] if plan.move else [plan.target]
    snapshots = [snapshot(draft, stamp) for draft in drafts]
    carry = f"{stamp}-{secrets.token_hex(2)}"
    record = dossier_dir(plan.target) / CARRIES_DIR / f"{carry}.json"
    body = json.dumps(_record(plan, carry, snapshots), indent=2, ensure_ascii=False) + "\n"
    done = run(
        carry,
        "The carry",
        _steps(plan, record, body),
        guard=lambda path: inside(path, roots),
        before_commit=lambda: _unmoved(plan),
    )
    return Applied(
        carry=carry,
        record=draft_relpath(record),
        snapshots=snapshots,
        overwritten=done.overwritten,
        unplaced=done.unplaced,
    )


class PutBackFailed(OSError):
    """A failed Undo whose put-back left some files as they now are."""


def _named(path: Path) -> str:
    # As spelled, never resolved: a symlink must not rename what is reported.
    return Path(os.path.relpath(path, config.PROJECT_ROOT)).as_posix()


class Held:
    def __init__(self, roots: list[Path]) -> None:
        self.roots = roots
        self.files: dict[Path, bytes | None] = {}

    def hold(self, path: Path) -> None:
        """Keep `path`'s bytes, or that it is absent, before its first write."""
        self.files.setdefault(path, path.read_bytes() if path.is_file() else None)

    def put_back(self, what: str, snapshots: list[str], error: BaseException) -> None:
        failed = []
        for path, raw in reversed(self.files.items()):
            try:
                inside(path, self.roots)
                if raw is None:
                    path.unlink(missing_ok=True)
                else:
                    write_atomically(path, raw)
            except Exception:  # noqa: BLE001 - every other path is still put back
                failed.append(_named(path))
        if failed:
            raise PutBackFailed(
                f"{what} failed, and {', '.join(failed)} could not be put back. "
                f"Recover them from the snapshots {', '.join(snapshots)}."
            ) from error
