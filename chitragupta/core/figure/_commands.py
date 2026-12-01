"""`figure sync`, `new` and `check`'s builders, and the refusals every
figure verb raises: each exits 2, since nothing useful was done."""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.envelope import Envelope
from chitragupta.core.figure._block import House, load_house
from chitragupta.core.figure._check import check
from chitragupta.core.figure._check_report import CheckedPage, CheckReport, page_entry, payload
from chitragupta.core.figure._new import new_figure
from chitragupta.core.figure._sync import Outcome, run
from chitragupta.core.page import PAGES, page_for
from chitragupta.core.draft.render_output._errors import MissingBinary, _require
from chitragupta.core.draft.render_output._figures import _require_tikz
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, OutsideProject, Refusal, ToolMissing

DOCTOR = "`chitragupta doctor` checks the install."


class FigureUnreadable(NotFound):
    exit_code = 2


class FigureHomeless(OutsideProject):
    exit_code = 2


class FigureToolMissing(ToolMissing):
    exit_code = 2


class BrokenInstall(Refusal):
    exit_code = 2


class LookUnwritable(Refusal):
    exit_code = 2


def require_readable(figure: Path) -> None:
    try:
        figure.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise FigureUnreadable(f"{figure} is not a readable UTF-8 file: {exc}") from exc


def _house() -> House:
    try:
        return load_house()
    except (OSError, ValueError) as exc:
        raise BrokenInstall(f"cannot read the house block: {exc}. {DOCTOR}") from exc


class SyncOutcome(TypedDict):
    path: str
    action: str
    detail: str


class FigureSyncPayload(Envelope, results.Noted):
    check: bool
    outcomes: list[SyncOutcome]


def outcome_entry(outcome: Outcome) -> SyncOutcome:
    return SyncOutcome(path=str(outcome.path), action=outcome.action, detail=outcome.detail)


SYNC = Invocation("figure sync", Positional("paths", kind="path"), Flag("check", "--check"))


@results.command(SYNC)
def build_figure_sync(paths: list[Path], *, check: bool = False) -> FigureSyncPayload:
    """Raises `BrokenInstall` when the house block cannot be read."""
    outcomes = run(paths, _house(), check=check)
    return FigureSyncPayload(check=check, outcomes=[outcome_entry(o) for o in outcomes])


def figure_sync_verdict(payload: FigureSyncPayload) -> int:
    """`--check` fails on any file that is not current, for `git-hooks/pre-commit`."""
    stale = any(outcome["action"] != "current" for outcome in payload["outcomes"])
    return 1 if payload["check"] and stale else 0


class FigureNewPayload(Envelope, results.Noted):
    layout: str
    figure: str
    twin: str
    twin_written: bool
    sync: SyncOutcome


NEW = Invocation(
    "figure new",
    Positional("figures_dir", kind="path"),
    Positional("name"),
    Option("layout", "--layout"),
)


@results.command(NEW)
def build_figure_new(figures_dir: Path, name: str, layout: str) -> FigureNewPayload:
    """Raises `_new.Refused` and `BrokenInstall`; writes nothing on either."""
    house = _house()
    try:
        created = new_figure(figures_dir, name, layout, house)
    except (OSError, UnicodeDecodeError) as exc:
        raise BrokenInstall(f"{exc}. {DOCTOR}") from exc
    return FigureNewPayload(
        layout=layout,
        figure=str(created.figure),
        twin=str(created.twin or created.figure.with_suffix(".txt")),
        twin_written=created.twin is not None,
        sync=outcome_entry(created.sync),
    )


class FigureCheckPayload(Envelope, CheckReport, results.Noted):
    page: CheckedPage


CHECK = Invocation(
    "figure check",
    Positional("figure", kind="path"),
    Option("page", "--page"),
    Option("width", "--width", kind="float"),
    Option("layout", "--layout", default=""),
)


@results.command(CHECK)
def build_figure_check(
    figure: Path, *, page: str | None = None, width: float | None = None, layout: str = ""
) -> FigureCheckPayload:
    """Raises `FigureUnreadable` and `FigureToolMissing`; checks nothing on either."""
    require_readable(figure)
    try:
        _require("lualatex")
        _require_tikz()
    except MissingBinary as exc:
        raise FigureToolMissing(f"{exc} Nothing was checked. {DOCTOR}") from exc
    on, why = (PAGES[page], "--page") if page else page_for(figure)
    target = on.text_width_pt if width is None else width
    if width is not None:
        why += ", width from --width"
    result = check(figure, target, layout, on.text_height_pt)
    return FigureCheckPayload(**payload(result), page=page_entry(on, why))
