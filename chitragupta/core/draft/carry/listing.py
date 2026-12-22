"""The carries into a draft, each with whether its Undo would hold. Reads only."""

from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.draft.carry import CARRIES_DIR, Choice, record_checks
from chitragupta.core.draft.carry.plan import CarryPosition, CarrySelection
from chitragupta.core.draft.carry.undo import changed_since, live_path, planned
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.refusals import Refusal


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


def _listed(target: Path, record: dict) -> CarryListed:
    try:
        planned(target, record)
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
        changed=changed_since(record),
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
    target = live_path(draft_relpath(target))
    folder = dossier_dir(target) / CARRIES_DIR
    found = []
    named = sorted(folder.glob("*.json")) if folder.is_dir() else []
    for path in (path for path in named if record_checks.RECORD_ID.match(path.stem)):
        try:
            found.append(_listed(target, record_checks.load(target, path.stem)[1]))
        except Refusal as exc:
            found.append(_unreadable(target, path.stem, str(exc)))
    return sorted(found, key=lambda record: record["id"], reverse=True)
