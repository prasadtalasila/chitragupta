"""Which layout a figure is drawn in, and what a typical figure of that layout measures.

The layout is the figure's own `% cg-layout: <name>` line, never inferred: a guess would compare
against the wrong reference. A range describes the exemplars and is never a cap.
"""

import re
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import config

# `.claude/` ships in the wheel, so this resolves in an install too.
LAYOUT_DIR: Path = config.shipped(".claude", "skills", "figure-drawer", "references", "layouts")

_LAYOUT_RE = re.compile(r"^[ \t]*%+[ \t]*cg-layout:[ \t]*(?P<name>\S*)", re.MULTILINE)

_RANGE_ROW_RE = re.compile(
    r"^\| `(?P<source>assets/tikz/[\w/-]+\.tex)` \| (?P<nodes>\d+) \| (?P<edges>\d+) \| "
    r"(?P<width>[\d.]+) \| (?P<height>[\d.]+) \| (?P<slack>[\d.]+) \|$",
    re.MULTILINE,
)


class RangeRow(NamedTuple):
    source: str
    nodes: int
    edges: int
    width: float
    height: float
    slack: float


def declared_layout(source: str) -> str:
    match = _LAYOUT_RE.search(source)
    return match["name"] if match else ""


def layout_names() -> list[str]:
    return sorted(path.stem for path in LAYOUT_DIR.glob("*.md"))


def range_rows(text: str) -> list[RangeRow]:
    return [
        RangeRow(
            m["source"],
            int(m["nodes"]),
            int(m["edges"]),
            float(m["width"]),
            float(m["height"]),
            float(m["slack"]),
        )
        for m in _RANGE_ROW_RE.finditer(text)
    ]


def reference(layout: str) -> list[RangeRow] | None:
    """Matched against present files, not joined into a path, so a figure's name cannot reach
    outside the directory.
    """
    if layout not in layout_names():
        return None
    return range_rows((LAYOUT_DIR / f"{layout}.md").read_text(encoding="utf-8"))


def span(rows: list[RangeRow], column: str) -> tuple[float, float]:
    values = [getattr(row, column) for row in rows]
    return min(values), max(values)
