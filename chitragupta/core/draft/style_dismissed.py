"""Style findings a person dismissed, kept in the dossier's
`style-dismissed.md` as a Markdown table, one row per occurrence id
(#1479).

An id hashes its sentence, so a dismissal follows the sentence through
edits elsewhere and lapses when the sentence changes; the row stays.
"""

import datetime
import re
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict

from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier import STYLE_DISMISSED_MD, DossierError, dossier_dir
from chitragupta.core.draft.style_occurrences import Occurrence
from chitragupta.core.refusals import UsageRefused

if TYPE_CHECKING:
    from chitragupta.core.draft.style_check import StyleFinding

_COLUMNS = ("id", "rule", "match", "sentence", "reason", "date")
_HEADER = (
    "# Dismissed style findings\n\n"
    f"| {' | '.join(_COLUMNS)} |\n| {' | '.join('---' for _ in _COLUMNS)} |\n"
)
_CELL = re.compile(r"(?:\\.|[^|\\])*")


class DismissedRow(TypedDict):
    id: str
    rule: str
    match: str
    sentence: str
    reason: str | None
    date: str


def _path(draft: Path) -> Path | None:
    try:
        return dossier_dir(draft) / STYLE_DISMISSED_MD
    except DossierError:
        return None


def _escape(text: str) -> str:
    return " ".join(text.split()).replace("\\", "\\\\").replace("|", "\\|")


def _cells(line: str) -> list[str]:
    body = line.strip()[1:]
    cells, position = [], 0
    while position < len(body):
        cell = _CELL.match(body, position)
        cells.append(re.sub(r"\\(.)", r"\1", cell.group().strip()))
        position = cell.end() + 1
    return cells


def read(draft: Path) -> dict[str, DismissedRow]:
    path = _path(draft)
    if path is None or not path.is_file():
        return {}
    rows: dict[str, DismissedRow] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = _cells(line) if line.startswith("|") else []
        if len(cells) != len(_COLUMNS) or cells[0] in ("id", "---"):
            continue
        rows[cells[0]] = {  # type: ignore[typeddict-item]
            **dict(zip(_COLUMNS, cells)),
            "reason": cells[4] or None,
        }
    return rows


def _write(path: Path, rows: dict[str, DismissedRow]) -> None:
    lines = [
        "| " + " | ".join(_escape(row[column] or "") for column in _COLUMNS) + " |"
        for row in rows.values()
    ]
    write_atomically(path, _HEADER + "\n".join(lines) + ("\n" if lines else ""))


def _writable(draft: Path) -> Path:
    path = _path(draft)
    if path is None or not path.parent.is_dir():
        raise UsageRefused(
            f"{draft} has no dossier to record a dismissal in. "
            f"Run `python -m chitragupta.draft dossier init {draft}` first."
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
        "sentence": " ".join(sentence.split())[:80].rstrip(),
        "reason": " ".join((reason or "").split()) or None,
        "date": datetime.date.today().isoformat(),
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
    """The one occurrence `occurrence_id` names; refuses an unknown id and
    an id two occurrences share, never acting on the first."""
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


def lapsed(findings: "list[StyleFinding]", rows: dict[str, DismissedRow]) -> list[DismissedRow]:
    live = {occurrence["id"] for finding in findings for occurrence in finding["occurrences"]}
    return [row for row in rows.values() if row["id"] not in live]
