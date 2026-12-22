"""Writing a planned carry: refuse if anything it read has moved, snapshot
each draft it writes, then write every file in one redo-journal transaction
(`core/_journal.py`): the plan's files in its order (the target's files and
draft, then a move's source draft and its dossier), the carry record, then
each `revisions.md` whole with its entry. A failure or interrupt before the
commit writes nothing and leaves no record; the snapshots stay. After it the
carry stands, and a file not yet placed is named in `unplaced` for the next
carry or Undo on these drafts, or the next webapp start, to place. A file
the plan creates that exists by the commit is refused, never overwritten."""

import hashlib
import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config
from chitragupta.core._journal import Outcome, Step, Unplaced, Write, recover, run, told
from chitragupta.core._journal_steps import _not_written
from chitragupta.core.draft.authorship import Carried, carrying
from chitragupta.core.draft.authorship._files import journal_path
from chitragupta.core.draft.carry import CARRIES_DIR, dossier_edits
from chitragupta.core.draft.carry.assets import anchored, inside
from chitragupta.core.draft.carry.fingerprints import digest, digest_of
from chitragupta.core.draft.carry.plan import CarryPlan
from chitragupta.core.draft.carry.selection import lf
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
    taken = take(draft, trigger=MANUAL, label=label, with_dossier=True, ends_run=False)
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
        "spec": _outline(plan),
        "citekeys": [key["citekey"] for key in plan.keys],
        "glossary": plan.glossary,
        "figures": [found["target"] for found in plan.files if found["action"] != "dropped"],
    }


def _outline(plan: CarryPlan) -> dict | None:
    if plan.spec_edit is None:
        return None
    path, before, after = plan.spec_edit
    return {
        "path": draft_relpath(path),
        "sha256": digest_of(after.encode("utf-8")),
        "before": before,
    }


def carry_roots(drafts: list[Path], outline: Path | None = None) -> list[Path]:
    """The only directories a carry, or its Undo, writes in."""
    found = [*(dossier_dir(draft) for draft in drafts), *(draft.parent for draft in drafts)]
    return found + ([outline.parent] if outline else [])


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


def _steps(plan: CarryPlan, record: Path, body: str) -> list[Step]:
    steps: list[Step] = [Write(anchored(path), raw) for path, raw in plan.writes.items()]
    if plan.spec_edit is not None:
        steps.append(Write(anchored(plan.spec_edit[0]), plan.spec_edit[2].encode("utf-8")))
    steps.append(Write(anchored(record), body.encode("utf-8")))
    return steps + [
        Write(
            anchored(path),
            dossier_edits.appended(dossier_edits.read(path), text).encode("utf-8"),
        )
        for path, text in plan.appends.items()
    ]


def _authored(plan: CarryPlan) -> Carried:
    return Carried(
        source=plan.source,
        target=plan.target,
        after=lf(plan.writes[plan.target].decode("utf-8")),
        span=plan.placed,
        pieces=plan.pieces,
        chosen=plan.chosen,
        left=lf(plan.writes[plan.source].decode("utf-8")) if plan.move else None,
        figures={found["ref"]: found["target"] for found in plan.files},
    )


def _run(plan: CarryPlan, carry: str, record: Path, body: str, roots: list[Path]) -> Outcome:
    with carrying(_authored(plan)) as authorship:
        labels = [Write(anchored(path), raw) for path, raw in authorship.items()]
        return run(
            carry,
            "The carry",
            [*_steps(plan, record, body), *labels],
            guard=lambda path: inside(path, roots),
            before_commit=lambda: _unmoved(plan),
        )


def apply_carry(plan: CarryPlan) -> Applied:
    # First: an older carry's authorship files must be in place before this one's are worked out.
    held = [*plan.writes, *plan.appends, *map(journal_path, (plan.source, plan.target))]
    try:
        found = recover([anchored(path) for path in held])
    except OSError as exc:
        raise _not_written("The carry", exc) from exc
    with told(found):
        return _applied(plan)


def _applied(plan: CarryPlan) -> Applied:
    _refuse_stale(plan)
    outline = plan.spec_edit[0] if plan.spec_edit else None
    roots = carry_roots([anchored(plan.target), anchored(plan.source)], outline)
    for path in [*plan.writes, *plan.appends, *([outline] if outline else [])]:
        inside(anchored(path), roots)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    drafts = [plan.target, plan.source] if plan.move else [plan.target]
    snapshots = [snapshot(draft, stamp) for draft in drafts]
    carry = f"{stamp}-{secrets.token_hex(2)}"
    record = dossier_dir(plan.target) / CARRIES_DIR / f"{carry}.json"
    body = json.dumps(_record(plan, carry, snapshots), indent=2, ensure_ascii=False) + "\n"
    done = _run(plan, carry, record, body, roots)
    return Applied(
        carry=carry,
        record=draft_relpath(record),
        snapshots=snapshots,
        overwritten=done.overwritten,
        unplaced=done.unplaced,
    )
