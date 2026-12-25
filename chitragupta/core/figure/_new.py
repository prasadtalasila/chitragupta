"""Start a figure from a scaffold, never overwriting one. A layout id is a scaffold stem whose own
`% cg-layout:` line names it, so `cg-figstyle.tex` is not one.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._journal_steps import refuse_in_flight
from chitragupta.core.figure._block import House
from chitragupta.core.figure._layout import declared_layout
from chitragupta.core.figure._sync import Outcome, sync_file
from chitragupta.core.refusals import Refusal

SCAFFOLD_DIR: Path = config.shipped("assets", "tikz")

# No separator, so the figure cannot land outside the directory, and no dot, so `flow.tex` is not
# taken as a stem.
_NAME_RE = re.compile(r"[\w-]+")


class Refused(Refusal, ValueError):
    """Nothing was written."""

    exit_code = 2


@dataclass(frozen=True)
class Created:
    """`twin` is `None` where the layout ships none; `sync` is what `figure sync` did to the new
    file.
    """

    figure: Path
    twin: Path | None
    sync: Outcome


def layouts() -> dict[str, Path]:
    return {
        path.stem: path
        for path in sorted(SCAFFOLD_DIR.glob("*.tex"))
        if declared_layout(path.read_text(encoding="utf-8")) == path.stem
    }


def _check(figures_dir: Path, name: str, layout: str, available: dict[str, Path]) -> None:
    if not _NAME_RE.fullmatch(name):
        raise Refused(f"{name!r} is not a bare file name: no path, no suffix, no spaces")
    # `figure sync` and the render's markers find figures only in a directory of exactly this name.
    if figures_dir.name != "figures":
        raise Refused(f"{figures_dir} is not a directory named `figures`")
    if not figures_dir.parent.is_dir():
        raise Refused(f"{figures_dir.parent} does not exist")
    if not available:
        raise Refused("no layouts are installed; `chitragupta doctor` checks the install")
    if layout not in available:
        raise Refused(f"no layout {layout!r}; the layouts are: {', '.join(available)}")
    for target in (figures_dir / f"{name}.tex", figures_dir / f"{name}.txt"):
        # `exists()` follows a symlink, so a dangling one would pass it.
        if target.exists() or target.is_symlink():
            raise Refused(f"{target} already exists; figure new never overwrites")


def _copy(source: Path, target: Path) -> None:
    """Exclusive creation, so a file or symlink appearing between check and write is refused rather
    than replaced or written through.
    """
    data = source.read_bytes()
    try:
        with target.open("xb") as handle:
            handle.write(data)
    except FileExistsError as exc:
        raise Refused(f"{target} already exists; figure new never overwrites") from exc


def new_figure(figures_dir: Path, name: str, layout: str, house: House) -> Created:
    available = layouts()
    _check(figures_dir, name, layout, available)
    figure_path = figures_dir / f"{name}.tex"
    refuse_in_flight("The new figure", [figure_path, figure_path.with_suffix(".txt")])
    figures_dir.mkdir(exist_ok=True)
    twin_source = available[layout].with_suffix(".txt")
    _copy(available[layout], figure_path)
    twin = None
    if twin_source.is_file():
        twin = figures_dir / f"{name}.txt"
        _copy(twin_source, twin)
    return Created(figure_path, twin, sync_file(figure_path, house, check=False))
