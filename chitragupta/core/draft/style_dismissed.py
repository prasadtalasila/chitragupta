"""Style findings a person dismissed, kept in the dossier's `style-dismissed.md`, one row per
occurrence id.

An id hashes its sentence, so a dismissal follows the sentence through edits elsewhere and lapses
when the sentence changes; the row stays.
"""

import datetime
from collections.abc import Collection
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core.draft import _style_table
from chitragupta.core.draft.dossier import STYLE_DISMISSED_MD
from chitragupta.core.draft.style_occurrences import Occurrence
from chitragupta.core.refusals import UsageRefused

if TYPE_CHECKING:
    from chitragupta.core.draft.style_check import StyleFinding

_BEFORE_BY = ("id", "rule", "match", "sentence", "reason", "date")
_COLUMNS = (*_BEFORE_BY, "by")


class DismissedRow(TypedDict):
    id: str
    rule: str
    match: str
    sentence: str
    reason: str | None
    date: str
    by: Literal["person", "agent"]


def read_in(dossier: Path) -> dict[str, DismissedRow]:
    rows = _style_table.read_rows(dossier / STYLE_DISMISSED_MD, _COLUMNS, _BEFORE_BY)
    return {
        row["id"]: {  # type: ignore[typeddict-item]
            **row,
            "reason": row["reason"] or None,
            "by": _style_table.maker(row.get("by", "person")),
        }
        for row in rows
    }


def read(draft: Path) -> dict[str, DismissedRow]:
    path = _style_table.path_of(draft, STYLE_DISMISSED_MD)
    return {} if path is None else read_in(path.parent)


def _write(path: Path, rows: dict[str, DismissedRow]) -> None:
    """A release before `by` reads only a row of six cells and drops any other when it next writes,
    so a person's has six: it keeps them, and drops the agents', which count for nothing.
    """
    shaped = (
        {column: cell for column, cell in row.items() if (column, cell) != ("by", "person")}
        for row in rows.values()
    )
    _style_table.write_rows(path, "Dismissed style findings", _COLUMNS, shaped)


def _writable(draft: Path) -> Path:
    path = _style_table.path_of(draft, STYLE_DISMISSED_MD)
    if path is None or not path.parent.is_dir():
        raise UsageRefused(
            f"{draft} has no dossier to record a dismissal in. "
            f"Run `{prog_for('draft')} dossier init {draft}` first."
        )
    return path


def dismiss(
    draft: Path,
    finding: "StyleFinding",
    occurrence: Occurrence,
    sentence: str,
    reason: str | None,
) -> DismissedRow:
    path = _writable(draft)
    rows = read(draft)
    if occurrence["id"] in rows:
        raise UsageRefused(f"{occurrence['id']} is already dismissed.")
    row: DismissedRow = {
        "id": occurrence["id"],
        "rule": finding["rule"],
        "match": finding["match"],
        "sentence": _style_table.shortened(sentence),
        "reason": " ".join((reason or "").split()) or None,
        "date": datetime.date.today().isoformat(),
        "by": _style_table.made_by(),
    }
    _write(path, {**rows, row["id"]: row})
    return row


def restore(draft: Path, occurrence_id: str) -> DismissedRow:
    path = _writable(draft)
    rows = read(draft)
    if occurrence_id not in rows:
        raise UsageRefused(f"{occurrence_id} is not dismissed.")
    row = rows.pop(occurrence_id)
    _write(path, rows)
    return row


def find(findings: "list[StyleFinding]", occurrence_id: str) -> "tuple[StyleFinding, Occurrence]":
    """Refuses an unknown id and an id two occurrences share, never acting on the first."""
    found = [
        (finding, occurrence)
        for finding in findings
        for occurrence in finding["occurrences"]
        if occurrence["id"] == occurrence_id
    ]
    if not found:
        raise UsageRefused(f"No style finding has the id {occurrence_id}.")
    if len(found) > 1:
        lines = ", ".join(str(occurrence["line"]) for _, occurrence in found)
        raise UsageRefused(
            f"The id {occurrence_id} names {len(found)} occurrences (lines {lines}): "
            "an id collision. Change one of the sentences, or act on the others first."
        )
    return found[0]


def apply(findings: "list[StyleFinding]", rows: dict[str, DismissedRow]) -> "list[StyleFinding]":
    for finding in findings:
        for occurrence in finding["occurrences"]:
            row = rows.get(occurrence["id"])
            if row:
                occurrence["dismissed"] = {"reason": row["reason"], "date": row["date"]}
        finding["dismissed"] = sum("dismissed" in o for o in finding["occurrences"])
        finding["count"] = len(finding["occurrences"]) - finding["dismissed"]
    return findings


def lapsed(
    findings: "list[StyleFinding]", rows: dict[str, DismissedRow], not_run: Collection[str] = ()
) -> list[DismissedRow]:
    """`not_run`: rules this check left out, whose dismissals may still hold in another language."""
    live = {occurrence["id"] for finding in findings for occurrence in finding["occurrences"]}
    return [row for row in rows.values() if row["id"] not in live and row["rule"] not in not_run]
