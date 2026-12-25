"""Rejecting a coverage candidate: one marked row in the dossier's `rejected.md`, removing or
amending only rows written this way. An append keeps the file's own line ending and never fuses with
a last row that lacks a newline; a rewrite goes through a temp file. No lock: dossier appends are
lock-free, so a write refuses when the file changed since it was read. That narrows the window to
the re-read and the replace; nothing a person's editor honours can close it.
"""

from datetime import date
from pathlib import Path

from chitragupta.core._journal_steps import write_draft_file
from chitragupta.core.draft.dossier import (
    REJECTED_MD,
    _ROW_SPLIT,
    dossier_dir,
    known_citekeys,
    require_own_dossier,
)
from chitragupta.core.draft.dossier._citekeys import MARK, rejected_cell_citekeys
from chitragupta.core.draft.dossier._create import _REJECTED_TEMPLATE
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from chitragupta.core.review import _filed_reports
from chitragupta.core.review._coverage_findings import UNCITED_CANDIDATES, cited_citekeys

DEFAULT_REASON = "rejected from coverage card, no reason given"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|").replace("<!--", "<!-")


def _marked(line: str) -> bool:
    cells = _ROW_SPLIT.split(line.strip().strip("|"))
    return len(cells) == 3 and MARK.search(cells[2]) is not None


def _held(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _replace(path: Path, held: bytes | None, data: bytes) -> None:
    if _held(path) != held:
        raise Conflict(
            f"{path} changed while this command ran, so nothing was written. Run the command again."
        )
    write_draft_file(f"Writing {path.name}", path, data)


def _rows(draft: Path, citekey: str) -> tuple[Path, list[str], list[int], list[int], bytes | None]:
    """The file, its lines, the indexes of the card's rows and the hand-written rows that name
    `citekey`, and the bytes read, which a write compares before replacing them.
    """
    require_own_dossier(draft)
    path = dossier_dir(draft) / REJECTED_MD
    held = _held(path)
    lines = [] if held is None else held.decode("utf-8").splitlines(keepends=True)
    known = (known_citekeys() or set()) | {citekey}
    mine, theirs = [], []
    for index, line in enumerate(lines):
        cells = _ROW_SPLIT.split(line.strip().strip("|"))
        if not line.lstrip().startswith("|") or len(cells) != 3:
            continue
        if citekey in rejected_cell_citekeys(cells[0], known):
            (mine if _marked(line) else theirs).append(index)
    return path, lines, mine, theirs, held


def current_report(draft: Path) -> dict:
    """Refuses when there is no report or it was filed before findings kept their queries."""
    filed = _filed_reports.filed(draft, "coverage")
    findings = [] if filed is None else filed.get("findings", [])
    uncited = [f for f in findings if f.get("status") == UNCITED_CANDIDATES]
    if filed is None or any("queries" not in f for f in uncited):
        raise NotFound(
            f"No current coverage report for {draft.name}: run "
            f"`review coverage {draft} --write` first."
        )
    return filed


def _best_query(draft: Path, citekey: str) -> str:
    uncited = [
        f for f in current_report(draft)["findings"] if f.get("status") == UNCITED_CANDIDATES
    ]
    if citekey in cited_citekeys(draft):
        raise UsageRefused(f"{draft.name} cites {citekey}; there is nothing to reject.")
    found = next((f for f in uncited if f["citekey"] == citekey and f["queries"]), None)
    if found is None:
        raise UsageRefused(f"{citekey} is not a coverage candidate of {draft.name}.")
    return min(found["queries"], key=lambda hit: hit["rank"])["query"]


_TABLE = [line for line in _REJECTED_TEMPLATE.splitlines() if line.startswith("|")]


def _three_cells(line: str) -> bool:
    return line.lstrip().startswith("|") and len(_ROW_SPLIT.split(line.strip().strip("|"))) == 3


def _table_end(lines: list[str]) -> int | None:
    """The `| citekey | ... |` table, else the last run of three-cell rows; None when there is
    neither.
    """
    for index, line in enumerate(lines):
        if line.strip().lower().startswith("| citekey |"):
            end = index + 1
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            return end
    rows = [index for index, line in enumerate(lines) if _three_cells(line)]
    return rows[-1] + 1 if rows else None


def reject(draft: Path, citekey: str, reason: str | None, *, today: date) -> str:
    query = _best_query(draft, citekey)
    known = known_citekeys()
    if known is not None and citekey not in known:
        raise UsageRefused(f"{citekey} is not in the corpus any more; there is nothing to reject.")
    path, lines, mine, theirs, held = _rows(draft, citekey)
    if mine or theirs:
        raise UsageRefused(f"{citekey} is already rejected in {path.name}.")
    row = (
        f"| `{citekey}` | {_cell(query)} | {_cell(reason or '') or DEFAULT_REASON} "
        f"<!-- coverage-card {today.isoformat()} --> |"
    )
    ending = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    if not lines:
        path.parent.mkdir(parents=True, exist_ok=True)
        _replace(path, held, (_REJECTED_TEMPLATE + row + "\n").encode("utf-8"))
        return row
    if not lines[-1].endswith(("\n", "\r")):
        lines[-1] += ending
    end = _table_end(lines)
    if end is None:
        lines += [ending, *(line + ending for line in _TABLE), row + ending]
    else:
        lines.insert(end, row + ending)
    _replace(path, held, "".join(lines).encode("utf-8"))
    return row


def reject_or_amend(
    draft: Path, citekey: str, reason: str | None, *, today: date
) -> tuple[str, str]:
    """`("reasoned", row)` when a reason is given for a key only this card has rejected."""
    reason = reason if reason and _cell(reason) else None
    _, _, mine, theirs, _ = _rows(draft, citekey)
    if reason and mine and not theirs:
        return "reasoned", amend(draft, citekey, reason)
    return "rejected", reject(draft, citekey, reason, today=today)


def amend(draft: Path, citekey: str, reason: str) -> str:
    if not _cell(reason):
        raise UsageRefused("A blank reason cannot replace a row's reason.")
    path, lines, mine, _, held = _rows(draft, citekey)
    if not mine:
        raise UsageRefused(f"{path.name} has no row this card wrote for {citekey}.")
    line = lines[mine[0]]
    body = line.rstrip("\r\n")
    cells = _ROW_SPLIT.split(body.strip().strip("|"))
    stamp = MARK.search(cells[2])
    marker = (
        f"<!-- coverage-card {stamp.group(1)} -->" if stamp.group(1) else "<!-- coverage-card -->"
    )
    row = f"| {cells[0].strip()} | {cells[1].strip()} | {_cell(reason)} {marker} |"
    lines[mine[0]] = row + line[len(body) :]
    _replace(path, held, "".join(lines).encode("utf-8"))
    return row


def unreject(draft: Path, citekey: str) -> list[str]:
    path, lines, mine, theirs, held = _rows(draft, citekey)
    if not mine:
        why = "written by hand" if theirs else "not rejected"
        raise UsageRefused(f"{citekey}'s rejection in {path.name} is {why}; leave it to a person.")
    removed = [lines[index].rstrip("\r\n") for index in mine]
    kept = [line for index, line in enumerate(lines) if index not in set(mine)]
    _replace(path, held, "".join(kept).encode("utf-8"))
    return removed
