"""What carried text refers to, read with the gate's and the renderer's own parsers."""

import itertools
import re
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.carry.selection import Span, by_line, lf, lines_of, removed
from chitragupta.core.draft.render_output._assets import _MD_IMAGE_RE, _URI_SCHEME_RE
from chitragupta.core.draft.render_output._figure_captions import _FIGUREREF_RE
from chitragupta.core.draft.render_output._figures import _FIGURE_MARKER_MD_RE

_FOOTNOTE = re.compile(r"\[\^[^\]\s]+\](?!:)")
_REFERENCE_LINK = re.compile(r"\[[^\]\n]+\]\[[^\]\n]*\]")
_DRIVE = re.compile(r"^[A-Za-z]:")


def citekeys(path: Path, text: str) -> list[str]:
    return list(dict.fromkeys(key for _, key in citation_gate.extract_citekeys_for(path, lf(text))))


def figure_markers(text: str) -> list[str]:
    return list(dict.fromkeys(_FIGURE_MARKER_MD_RE.findall(lf(text))))


def images(text: str) -> list[str]:
    """As the text spells it, percent-encoding and all."""
    spelled = (m.group("angled") or m.group("bare") for m in _MD_IMAGE_RE.finditer(text))
    return list(dict.fromkeys(ref for ref in spelled if not _URI_SCHEME_RE.match(ref)))


def image_path(spelled: str) -> str:
    return unquote(spelled)


def checked(ref: str, what: str) -> PurePosixPath:
    """Refused unless inside the draft's directory: the renderer skips only absolute and `..` paths,
    and a carry writes files.
    """
    path = PurePosixPath(ref)
    if "\\" in ref or _DRIVE.match(ref) or path.is_absolute() or ".." in path.parts:
        raise CarryRefused(
            f"The {what} path {ref!r} is absolute, leaves the draft's directory or is "
            "spelled for Windows; a carry copies only files beside the draft."
        )
    return path


def left_behind(text: str) -> list[str]:
    """Their definitions are other blocks and do not travel."""
    return list(dict.fromkeys(_FOOTNOTE.findall(text) + _REFERENCE_LINK.findall(text)))


def _swap(pattern: re.Pattern[str], group: str | int, old: str, new: str) -> Callable:
    def replace(match: re.Match[str]) -> str:
        if match.group(group) != old:
            return match.group(0)
        start, end = match.start(group) - match.start(0), match.end(group) - match.start(0)
        return match.group(0)[:start] + new + match.group(0)[end:]

    return lambda text: pattern.sub(replace, text)


def outside_code(change: Callable[[str], str], *, latex: bool = False) -> Callable[[str], str]:
    """Code as the gate reads it is kept byte for byte: an example of a label is not one."""

    def changed(text: str) -> str:
        blanked = citation_gate._blank_code(text, latex=latex)
        pieces = []
        for code, run in itertools.groupby(range(len(text)), lambda at: text[at] != blanked[at]):
            at = list(run)
            piece = text[at[0] : at[-1] + 1]
            pieces.append(piece if code else change(piece))
        return "".join(pieces)

    return changed


def renamed_figure(text: str, old: str, new: str) -> str:
    """Each `figureref` to the old id follows."""
    text = by_line(_swap(_FIGURE_MARKER_MD_RE, 1, old, new))(text)
    old_id, new_id = PurePosixPath(old).name, PurePosixPath(new).name
    return _swap(_FIGUREREF_RE, "id", old_id, new_id)(text) if old_id != new_id else text


def renamed_image(text: str, old: str, new: str) -> str:
    text = _swap(_MD_IMAGE_RE, "bare", old, new)(text)
    return _swap(_MD_IMAGE_RE, "angled", old, new)(text)


def without_image(text: str, spelled: str) -> str:
    """A line it leaves empty goes too."""

    def drop(match: re.Match[str]) -> str:
        return "" if (match.group("angled") or match.group("bare")) == spelled else match.group(0)

    lines = lines_of(text)
    emptied = []
    for index, line in enumerate(lines):
        lines[index] = _MD_IMAGE_RE.sub(drop, line)
        if line.strip() and not lines[index].strip():
            emptied.append(index)
    for index in reversed(emptied):
        lines = removed(lines, Span(index + 1, index + 1))
    return "".join(lines)
