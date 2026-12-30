"""What a snapshot copies besides the draft: the figures its markers name."""

from pathlib import Path

from chitragupta.core.draft.render_output import (
    FIGURE_MARKER_MD_RE,
    FIGURE_MARKER_TEX_RE,
    INPUT_WITH_MARKER_RE,
    resolve_sibling,
    MARKDOWN_SUFFIXES,
)

_FIGURE_FORMS = (".tex", ".txt")


def figure_names(text: str, suffix: str) -> list[str]:
    """As its marker spells it (`figures/<base>`). A `.tex` fragment names it twice; both are read,
    since a fragment with only one still has that figure.
    """
    if suffix in MARKDOWN_SUFFIXES:
        names = FIGURE_MARKER_MD_RE.findall(text)
    else:
        inputs = [ref.removesuffix(".tex") for ref, _ in INPUT_WITH_MARKER_RE.findall(text)]
        names = inputs + FIGURE_MARKER_TEX_RE.findall(text)
    return list(dict.fromkeys(names))


def figure_files(draft: Path, text: str) -> list[tuple[str, Path]]:
    found = []
    for name in figure_names(text, draft.suffix):
        for form in _FIGURE_FORMS:
            ref = f"{name}{form}"
            figure = resolve_sibling(draft.parent, ref)
            if figure is not None:
                found.append((ref, figure))
    return found
