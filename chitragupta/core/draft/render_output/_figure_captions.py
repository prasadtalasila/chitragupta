"""A captioned figure's number, and the `figureref` that reads it.

The caption sits directly below the marker, no blank line. The marker line is kept byte-identical so
`_figures` still resolves it afterwards. An uncaptioned marker yields no `Figure` and renders as an
unnumbered one.
"""

import re
from typing import NamedTuple

from chitragupta.core.draft.render_output._markers import live, sub_live
from chitragupta.core.draft.render_output._tables import line_of

# A deliberate copy, not an import (see `_tables.py`).
_LATEX_BOUND = {"tex", "latex", "pdf"}

# The caption line may not start with `<!--`, `%` or `#`, so back-to-back figures do not read the
# second marker as the first one's caption.
_FIGURE_CAPTION_PAIR_RE = re.compile(
    r"^(?P<marker><!--[ \t]*figure:[ \t]*(?P<ref>\S+)[ \t]*-->)[ \t]*\n"
    r"[ \t]*(?P<caption>(?!<!--|%|#)\S.*?)[ \t]*$",
    re.MULTILINE,
)

# Inline, standing in for the noun phrase "Figure N".
_FIGUREREF_RE = re.compile(r"<!--[ \t]*figureref:[ \t]*(?P<id>\S+?)[ \t]*-->")


class Figure(NamedTuple):
    id: str
    caption: str
    number: int
    line: int


def _figure_id(ref: str) -> str:
    """`figures/delivery-modes` -> `delivery-modes`."""
    return ref.rsplit("/", 1)[-1]


def figures(text: str, latex: "bool | None" = None) -> "list[Figure]":
    """In document order, which is LaTeX's counting order, so written and LaTeX numbers agree.
    `latex` is `_markers.live`'s: `None` for text whose code is already blanked.
    """
    return [
        Figure(_figure_id(m.group("ref")), m.group("caption"), number, line_of(text, m.start()))
        for number, m in enumerate(live(_FIGURE_CAPTION_PAIR_RE, text, latex), start=1)
    ]


def references(text: str) -> "list[tuple[str, int]]":
    return [(m.group("id"), line_of(text, m.start())) for m in _FIGUREREF_RE.finditer(text)]


def _caption_wrap_for(figure: "Figure", marker: str, output_format: str) -> str:
    """The float's begin and end are separate raw blocks, and the caption wrapper is raw inline
    spans, so the caption itself stays Markdown: in one raw block `&` breaks it, `%` eats the label
    and `[@key]` stays literal.
    """
    if output_format in _LATEX_BOUND:
        caption_line = (
            f"`\\caption{{`{{=latex}}{figure.caption}`}}\\label{{fig:{figure.id}}}`{{=latex}}"
        )
        return (
            "```{=latex}\n\\begin{figure}\n```\n"
            f"{marker}\n\n"
            f"{caption_line}\n\n"
            "```{=latex}\n\\end{figure}\n```"
        )
    return f"{marker}\n**Figure {figure.number}:** {figure.caption}"


def substitute_captions(
    text: str, output_format: str, declared: "list[Figure] | None" = None, latex: bool = False
) -> str:
    """The marker line stays intact for `_figures._with_figures_for`, which runs after this.
    `declared` passes the list computed from the pristine text.
    """
    figs = figures(text, latex) if declared is None else declared
    remaining = iter(figs)

    def replace(match: "re.Match[str]") -> str:
        return _caption_wrap_for(next(remaining), match.group("marker"), output_format)

    return sub_live(_FIGURE_CAPTION_PAIR_RE, replace, text, latex)


def _figureref_for(figure: "Figure | None", raw: str, output_format: str) -> str:
    """`raw` if the id is not a captioned figure: `warnings` reports it rather than deleting it."""
    if figure is None:
        return raw
    if output_format in _LATEX_BOUND:
        return f"`Figure~\\ref{{fig:{figure.id}}}`{{=latex}}"
    return f"Figure {figure.number}"


def substitute_refs(
    text: str, output_format: str, declared: "list[Figure] | None" = None, latex: bool = False
) -> str:
    """Pass `declared`: recomputing `figures()` off text `substitute_captions` already rewrote would
    find false pairs and corrupt the numbering.
    """
    figs = figures(text, latex) if declared is None else declared
    by_id = {figure.id: figure for figure in figs}

    def replace(match: "re.Match[str]") -> str:
        return _figureref_for(by_id.get(match.group("id")), match.group(0), output_format)

    return sub_live(_FIGUREREF_RE, replace, text, latex)


def _continuation_line(text: str, match: "re.Match[str]") -> str | None:
    """A wrapped paragraph under a marker would lose its first line to a caption, and a following
    non-blank line is the symptom. A new marker, heading or comment is a deliberate abutment, so
    excluded.
    """
    rest = text[match.end() :]
    if not rest.startswith("\n"):
        return None
    line = rest[1:].split("\n", 1)[0]
    stripped = line.strip()
    if stripped and not line.lstrip().startswith(("<!--", "%", "#")):
        return stripped
    return None


def warnings(text: str, latex: bool = False) -> "list[str]":
    declared = figures(text, latex)
    declared_ids = [figure.id for figure in declared]
    found = [
        f"`{figure_id}` is declared by more than one figure"
        for figure_id in sorted(set(declared_ids))
        if declared_ids.count(figure_id) > 1
    ]
    found += [
        f"`{ref}` is referred to but no figure declares it"
        for ref in sorted(
            {m.group("id") for m in live(_FIGUREREF_RE, text, latex)} - set(declared_ids)
        )
    ]
    found += [
        f"`{figure.id}`'s caption is immediately followed by a non-blank line "
        f'("{continuation}") -- the caption may really be the first line of that '
        "paragraph, not a deliberate one-line caption; add a blank line after the "
        "marker if it should be uncaptioned, or after the caption if it should stay "
        "one line"
        for figure, match in zip(declared, live(_FIGURE_CAPTION_PAIR_RE, text, latex))
        if (continuation := _continuation_line(text, match)) is not None
    ]
    return found
