"""What a snapshot copies besides the draft: the figures its markers name."""

from pathlib import Path

from chitragupta.core.draft.render_output._figures import (
    _FIGURE_MARKER_MD_RE,
    _FIGURE_MARKER_TEX_RE,
    _INPUT_WITH_MARKER_RE,
    _resolve_sibling,
)
from chitragupta.core.draft.render_output._paths import _MARKDOWN_SUFFIXES

_FIGURE_FORMS = (".tex", ".txt")


def figure_names(text: str, suffix: str) -> list[str]:
    """Every figure `text` names, as its marker spells it (`figures/<base>`).

    A `.tex` fragment names it twice (TikZ input and ASCII comment); both
    are read, since a fragment with only one still has that figure.
    """
    if suffix in _MARKDOWN_SUFFIXES:
        names = _FIGURE_MARKER_MD_RE.findall(text)
    else:
        inputs = [ref.removesuffix(".tex") for ref, _ in _INPUT_WITH_MARKER_RE.findall(text)]
        names = inputs + _FIGURE_MARKER_TEX_RE.findall(text)
    return list(dict.fromkeys(names))


def figure_files(draft: Path, text: str) -> list[tuple[str, Path]]:
    """(marker reference with its form, file) for each drawn figure `text` names."""
    found = []
    for name in figure_names(text, draft.suffix):
        for form in _FIGURE_FORMS:
            ref = f"{name}{form}"
            figure = _resolve_sibling(draft.parent, ref)
            if figure is not None:
                found.append((ref, figure))
    return found


def _as_read_text(raw: bytes) -> str:
    """`raw` as `Path.read_text(encoding="utf-8")` returns it, newlines and all.

    Universal newlines, so the fingerprint matches `dossier stamp`'s.
    From the bytes already read, so copy and fingerprint agree even if
    the draft is saved in between.
    """
    return raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
