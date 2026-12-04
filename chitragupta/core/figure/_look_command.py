"""`figure look`'s builder: one figure's look, or with `--draft`, the draft
rendered to pdf as `draft render` renders it and the page the figure
printed on (#1052).

The render's refusal line and `wrote <pdf>` leave as events before the look
is built, since building it can still refuse.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from chitragupta.core import events, results
from chitragupta.core.config_path import OutsideContentDir
from chitragupta.core.figure._commands import (
    DOCTOR,
    FigureHomeless,
    FigureToolMissing,
    LookUnwritable,
    require_readable,
)
from chitragupta.core.figure._look import LookFiles, NoHome, look, look_entry, require_home
from chitragupta.core.figure._look_draft import (
    PageEntry,
    Refresh,
    look_dir,
    notes,
    page_entry,
    refresh,
)
from chitragupta.core.draft.render import REFUSED, render_draft
from chitragupta.core.draft.render_output._errors import MissingBinary, _require
from chitragupta.core.draft.render_output._figures import _require_tikz
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import ToolMissing

RENDERING = "figure_look_rendering"
RENDER_REFUSED = "figure_look_render_refused"
RENDERED = "figure_look_rendered"


class RenderingEvent(TypedDict):
    kind: Literal["figure_look_rendering"]
    draft: str
    output_dir: str | None


class RenderRefusedEvent(TypedDict):
    kind: Literal["figure_look_render_refused"]
    message: str
    tool_missing: bool


class RenderedEvent(TypedDict):
    kind: Literal["figure_look_rendered"]
    pdf: str


class FigureLookPayload(Envelope, results.Noted):
    figure: str
    draft: str | None
    pdf: str | None
    figure_look_lines: list[Annotated[str, results.PRE_RENDERED]]  # the `[figure-look]` lines
    look: LookFiles | None
    page: PageEntry | None
    note: str | None
    render_refused: str | None  # what `draft render` refused with, as the text mode prints it


@dataclass(frozen=True)
class RenderAsked:
    input: str
    output_format: str = "pdf"
    output_dir: str | None = None


def _rendered(asked: RenderAsked) -> Path:
    return render_draft(asked.input, asked.output_format, output_dir=asked.output_dir)


def _payload(figure: Path, draft: Path | None = None, **fields) -> FigureLookPayload:
    return FigureLookPayload(
        figure=str(figure),
        draft=None if draft is None else str(draft),
        pdf=fields.get("pdf"),
        figure_look_lines=fields.get("figure_look_lines", []),
        look=fields.get("look"),
        page=fields.get("page"),
        note=fields.get("note"),
        render_refused=fields.get("render_refused"),
    )


def _mine(
    figure: Path, draft: Path, rendered: Path, refreshed: Refresh, **fields
) -> FigureLookPayload:
    item = next(item for item in refreshed.figures if item.figure.resolve() == figure.resolve())
    return _payload(
        figure,
        draft,
        **fields,
        look=look_entry(item.look) if item.look else None,
        page=page_entry(item.page, rendered) if item.page else None,
        note=(item.note or refreshed.skipped) if item.note or not item.page else None,
    )


def _in_draft(figure: Path, draft: Path, output_dir: Path | None) -> FigureLookPayload:
    elsewhere = None if output_dir is None else str(output_dir)
    events.emit(RenderingEvent(kind=RENDERING, draft=str(draft), output_dir=elsewhere))
    own = look_dir(draft, figure, output_dir)
    try:
        pdf = _rendered(RenderAsked(str(draft), "pdf", elsewhere))
    except REFUSED as exc:
        events.emit(
            RenderRefusedEvent(
                kind=RENDER_REFUSED, message=str(exc), tool_missing=isinstance(exc, ToolMissing)
            )
        )
        # The figure's own look still stands.
        refused = str(exc)
        return _payload(figure, draft, look=look_entry(look(figure, own)), render_refused=refused)
    refreshed = refresh(draft, pdf, output_dir)
    said = notes(refreshed)
    for line in said:
        events.note(line)
    events.emit(RenderedEvent(kind=RENDERED, pdf=str(pdf)))
    fields = {"pdf": str(pdf), "figure_look_lines": said}
    if any(item.figure.resolve() == figure.resolve() for item in refreshed.figures):
        return _mine(figure, draft, pdf, refreshed, **fields)
    return _payload(
        figure,
        draft,
        **fields,
        look=look_entry(look(figure, own)),
        note=f"no figure marker in {draft} names it, so no page PNG",
    )


LOOK = Invocation(
    "figure look",
    Positional("figure", kind="path"),
    Option("draft", "--draft", kind="path"),
    Option("output_dir", "--output-dir", kind="path"),
)


@results.command(LOOK)
def build_figure_look(
    figure: Path, *, draft: Path | None = None, output_dir: Path | None = None
) -> FigureLookPayload:
    """Raises `FigureUnreadable`, `FigureHomeless`, `FigureToolMissing` and
    `LookUnwritable`. A failed compile or draft render is a result, not one."""
    require_readable(figure)
    try:
        require_home(figure, output_dir)
    except (NoHome, OutsideContentDir) as exc:
        raise FigureHomeless(f"{exc} Nothing was written.") from exc
    try:
        _require("lualatex")
        _require_tikz()  # pragma: no cover-windows
        _require("pdftoppm")  # pragma: no cover-windows
        if draft:  # pragma: no cover-windows
            _require("pandoc")
    except MissingBinary as exc:
        raise FigureToolMissing(f"{exc} Nothing was written. {DOCTOR}") from exc
    try:  # pragma: no cover-windows
        if draft:
            return _in_draft(figure, draft, output_dir)
        return _payload(figure, look=look_entry(look(figure, output_dir)))
    except (OutsideContentDir, OSError) as exc:  # pragma: no cover-windows
        # Nowhere to write the look is the host's problem, not the figure's.
        raise LookUnwritable(str(exc)) from exc
