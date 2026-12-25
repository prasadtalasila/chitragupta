"""The Markdown tables a dossier keeps a person's and an agent's style choices in."""

import os
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Literal

from chitragupta.core._journal_steps import write_draft_file
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.policy import scope
from chitragupta.core.tokens import _session

_AGENTS = ("CLAUDECODE", scope.VARIABLE)

_CELL = re.compile(r"(?:\\.|[^|\\])*")


def path_of(draft: Path, name: str) -> Path | None:
    try:
        return dossier_dir(draft) / name
    except DossierError:
        return None


def made_by() -> Literal["person", "agent"]:
    """A server an agent started inherits its session, so a click is asked about first. An agent
    whose session cannot be found is still one.
    """
    if scope.clicked():
        return "person"
    started = _session.harness(os.environ) or any(name in os.environ for name in _AGENTS)
    return "agent" if started else "person"


def maker(cell: str) -> Literal["person", "agent"]:
    """An unreadable maker is never credited to the person."""
    return "person" if cell == "person" else "agent"


def shortened(sentence: str) -> str:
    return " ".join(sentence.split())[:80].rstrip()


def _escape(text: str) -> str:
    return " ".join(text.split()).replace("\\", "\\\\").replace("|", "\\|")


def _line(cells: Iterable[str]) -> str:
    return f"| {' | '.join(cells)} |\n"


def _cells(line: str) -> list[str]:
    body = line.strip()[1:]
    cells, position = [], 0
    while position < len(body):
        cell = _CELL.match(body, position)
        cells.append(re.sub(r"\\(.)", r"\1", cell.group().strip()))
        position = cell.end() + 1
    return cells


def read_rows(
    path: Path, columns: tuple[str, ...], older: tuple[str, ...] = ()
) -> list[dict[str, str]]:
    """A row with the `older` columns has only those keys; one of any other length is left out."""
    if not path.is_file():
        return []
    shapes = {len(names): names for names in (older, columns)}
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = _cells(line) if line.startswith("|") else []
        if cells and len(cells) in shapes and cells[0] not in (columns[0], "---"):
            rows.append(dict(zip(shapes[len(cells)], cells)))
    return rows


def write_rows(
    path: Path, title: str, columns: tuple[str, ...], rows: Iterable[Mapping[str, Any]]
) -> None:
    """A row with no value for a column has no cell there, so only its last columns may lack one."""
    head = f"# {title}\n\n{_line(columns)}{_line('---' for _ in columns)}"
    body = (
        _line(_escape(row[column] or "") for column in columns if column in row) for row in rows
    )
    write_draft_file(f"The record in {path.name}", path, head + "".join(body))
