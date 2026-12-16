"""Rejecting a coverage candidate: one marked row in the dossier's
`rejected.md`, where the next revision reads it, and removing or amending
only rows written this way.

An append keeps the file's own line ending and never fuses with a last
row that lacks a newline; a rewrite goes through a temp file. No lock:
dossier appends are lock-free (`_retrieval.log_retrieval` says why).
"""

from datetime import date
from pathlib import Path

from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier import (
    REJECTED_MD,
    _ROW_SPLIT,
    dossier_dir,
    known_citekeys,
)
from chitragupta.core.draft.dossier._citekeys import MARK, rejected_cell_citekeys
from chitragupta.core.draft.dossier._create import _REJECTED_TEMPLATE
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review import _sources_cards
from chitragupta.core.review._coverage_findings import UNCITED_CANDIDATES, cited_citekeys

DEFAULT_REASON = "rejected from coverage card, no reason given"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|").replace("<!--", "<!-")


def _marked(line: str) -> bool:
    cells = _ROW_SPLIT.split(line.strip().strip("|"))
    return len(cells) == 3 and MARK.search(cells[2]) is not None


def _rows(draft: Path, citekey: str) -> tuple[Path, list[str], list[int], list[int]]:
    """The file, its lines, and the indexes of the card's rows and the
    hand-written rows that name `citekey`."""
    path = dossier_dir(draft) / REJECTED_MD
    lines: list[str] = []
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as handle:
            lines = handle.read().splitlines(keepends=True)
    known = (known_citekeys() or set()) | {citekey}
    mine, theirs = [], []
    for index, line in enumerate(lines):
        cells = _ROW_SPLIT.split(line.strip().strip("|"))
        if not line.lstrip().startswith("|") or len(cells) != 3:
            continue
        if citekey in rejected_cell_citekeys(cells[0], known):
            (mine if _marked(line) else theirs).append(index)
    return path, lines, mine, theirs


def current_report(draft: Path) -> dict:
    """The filed coverage report, refusing when there is none or it was
    filed before findings kept their queries."""
    filed = _sources_cards.filed(draft, "coverage")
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


def reject(draft: Path, citekey: str, reason: str | None, *, today: date) -> str:
    query = _best_query(draft, citekey)
    path, lines, mine, theirs = _rows(draft, citekey)
    if mine or theirs:
        raise UsageRefused(f"{citekey} is already rejected in {path.name}.")
    row = (
        f"| `{citekey}` | {_cell(query)} | {_cell(reason or DEFAULT_REASON)} "
        f"<!-- coverage-card {today.isoformat()} --> |"
    )
    ending = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="") as handle:
        if not lines:
            handle.write(_REJECTED_TEMPLATE)
        elif not lines[-1].endswith(("\n", "\r")):
            handle.write(ending)
        handle.write(row + ending)
    return row


def reject_or_amend(
    draft: Path, citekey: str, reason: str | None, *, today: date
) -> tuple[str, str]:
    """`("rejected", row)`, or `("reasoned", row)` when a reason is given for
    a key only this card has rejected: the toast's Add reason."""
    _, _, mine, theirs = _rows(draft, citekey)
    if reason and mine and not theirs:
        return "reasoned", amend(draft, citekey, reason)
    return "rejected", reject(draft, citekey, reason, today=today)


def amend(draft: Path, citekey: str, reason: str) -> str:
    path, lines, mine, _ = _rows(draft, citekey)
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
    write_atomically(path, "".join(lines).encode("utf-8"))
    return row


def unreject(draft: Path, citekey: str) -> list[str]:
    path, lines, mine, theirs = _rows(draft, citekey)
    if not mine:
        why = "written by hand" if theirs else "not rejected"
        raise UsageRefused(f"{citekey}'s rejection in {path.name} is {why}; leave it to a person.")
    removed = [lines[index].rstrip("\r\n") for index in mine]
    kept = [line for index, line in enumerate(lines) if index not in set(mine)]
    write_atomically(path, "".join(kept).encode("utf-8"))
    return removed
