"""`figure list`: a draft's TikZ figures, in its own order, each with the state of its house style
and its picture. It compiles nothing.
"""

import re
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core import results
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._figure_conventions import FigureConventions, conventions_of
from chitragupta.core.draft.render_output import _markers
from chitragupta.core.draft.render_output._figures import (
    _FIGURE_MARKER_MD_RE,
    _FIGURE_MARKER_TEX_RE,
    _LATEX_INCLUDE_RE,
    _resolve_sibling,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.figure._block import House
from chitragupta.core.figure._commands import _house
from chitragupta.core.figure._layout import layout_names
from chitragupta.core.figure._look import picture_of
from chitragupta.core.figure._sync import Outcome, sync_file
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound

_FOLDER = "figures"
NO_FILE = "The draft names this figure, and it has no file."
_SAID = {
    "current": "The house style is up to date.",
    "missing": "The house style is not in this figure yet.",
    "stale": "The house style in this figure is an older one.",
    "modified": "Someone edited the house style in this figure, so an update leaves it as it is.",
    "malformed": "The house style's marker lines in this figure are damaged, so an update leaves "
    "it as it is.",
    "no-picture": "This file holds no picture.",
}


class DraftFigure(TypedDict):
    path: str
    # As the draft's marker names it: relative to the draft's folder, with no suffix.
    name: str
    # Where the draft places it; null for one no draft in this folder names.
    line: int | None
    # What to put in the draft's text to place it.
    marker: str
    twin: str | None
    # `figure sync --check`'s action, and that in words.
    sync: str
    said: str
    # The picture `figure look` made, while it is of the figure as it is now.
    look: str | None
    # Another one for each picture, which are all at one path.
    look_digest: str | None


class MissingFigure(TypedDict):
    name: str
    line: int
    said: str


class FigureListPayload(Envelope, results.Noted):
    draft: str
    # Where a new figure of this draft goes.
    folder: str
    # The scaffolds it can start from.
    layouts: list[str]
    figures: list[DraftFigure]
    # Named by the draft, with no file.
    missing: list[MissingFigure]
    conventions: FigureConventions


class _Ref(NamedTuple):
    name: str
    line: int
    marker: bool


def _refs(draft: Path) -> list[_Ref]:
    text = draft.read_text(encoding="utf-8", errors="replace")

    def at(match: re.Match) -> int:
        return text.count("\n", 0, match.start(1)) + 1

    marked = _FIGURE_MARKER_TEX_RE.finditer(text)
    if not is_latex(draft):
        marked = _markers.live(_FIGURE_MARKER_MD_RE, text, latex=False)
    found = [_Ref(m.group(1), at(m), True) for m in marked]
    found += [
        _Ref(m.group(1).removesuffix(".tex"), at(m), False)
        for m in _LATEX_INCLUDE_RE.finditer(text)
        if m.group(1).endswith(".tex")
    ]
    return sorted(found, key=lambda ref: ref.line)


def _beside(draft: Path) -> list[str]:
    """In the figures folder, and named by no draft that shares it."""
    named = set()
    for each in draft.parent.iterdir():
        if each.suffix in (".md", ".tex") and each.is_file():
            # Another draft that cannot be read hides none of this one's figures.
            with suppress(OSError):
                named.update(ref.name for ref in _refs(each))
    names = (f"{_FOLDER}/{path.stem}" for path in (draft.parent / _FOLDER).glob("*.tex"))
    return sorted(set(names) - named)


def _said(path: Path, outcome: Outcome) -> str:
    try:
        path.read_bytes()
    except OSError as exc:
        return f"It could not be read: {exc.strerror}."
    return _SAID.get(outcome.action, f"It was not checked: {outcome.detail}.")


def _marker(draft: Path, name: str) -> str:
    if is_latex(draft):
        return f"\\input{{{name}.tex}}\n% figure: {name}"
    return f"<!-- figure: {name} -->"


def _entry(draft: Path, path: Path, ref: _Ref, house: House) -> DraftFigure:
    outcome = sync_file(path, house, check=True)
    twin, look = path.with_suffix(".txt"), picture_of(path)
    return DraftFigure(
        path=draft_relpath(path),
        name=ref.name,
        line=ref.line or None,
        marker=_marker(draft, ref.name),
        twin=draft_relpath(twin) if twin.is_file() else None,
        sync=outcome.action,
        said=_said(path, outcome),
        look=draft_relpath(look[0]) if look else None,
        look_digest=look[1] if look else None,
    )


LIST = Invocation("figure list", Positional("draft", kind="path"))


@results.command(LIST)
def build_figure_list(draft: Path) -> FigureListPayload:
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft}")
    dossier_dir(draft)  # Refuses a file outside the drafts folder.
    house = _house()
    figures: dict[str, DraftFigure] = {}
    missing: dict[str, MissingFigure] = {}
    for ref in [*_refs(draft), *(_Ref(name, 0, False) for name in _beside(draft))]:
        path = _resolve_sibling(draft.parent, f"{ref.name}.tex")
        if ref.name in figures:
            continue
        if path is not None:
            figures[ref.name] = _entry(draft, path, ref, house)
        elif ref.marker:
            missing.setdefault(ref.name, MissingFigure(name=ref.name, line=ref.line, said=NO_FILE))
    return FigureListPayload(
        draft=draft_relpath(draft),
        folder=draft_relpath(draft.parent / _FOLDER),
        layouts=layout_names(),
        figures=list(figures.values()),
        missing=list(missing.values()),
        conventions=conventions_of(draft),
    )
