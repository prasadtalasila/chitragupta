"""What `chitragupta figure check` finds in one figure file.

One compile through `review figure`'s boxed probe, then every rule in `_rules.RULES`, then the
figure's `% cg-allow:` lines settled. It measures; it never places.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.page import ARTICLE
from chitragupta.core.figure._advisory import UNRECORDED, advise
from chitragupta.core.figure._allow import Allow, Malformed, parse_allows, settle

from chitragupta.core.figure._connector_check import (
    CONNECTOR,
    SEVERAL,
    connector_rules,
    panels,
)
from chitragupta.core.figure._connectors import connectors
from chitragupta.core.figure._contrast import CONTRAST, contrast_check
from chitragupta.core.figure._house import HOUSE, house_check, source_rules
from chitragupta.core.figure._layout import declared_layout, reference
from chitragupta.core.figure._overlap import drawn_overlaps
from chitragupta.core.figure._rules import FIGURE, RULES, Finding
from chitragupta.core.figure._wording import wording_rules
from chitragupta.core.figure._twin import agree
from chitragupta.core.review.figure_layout import (
    BBOX_NAME,
    MAX_NODE_WORDS,
    FigureResult,
    check_figure,
    has_extent,
)

_HFUZZ_PT = 0.1
_STRAY_PT = 0.5

# Listed as not measured when the geometry is missing, so their silence is never read as a pass.
GEOMETRY = (
    "nothing-measurable",
    "size-width",
    "size-stray",
    "content-protrusion",
    "node-overlap",
    *CONNECTOR,
    *CONTRAST,
    *HOUSE,
)

# The probe sits in each `tikzpicture`, so a file with none is not compiled at all, rather than
# blaming the figure for the probe's failure.
NO_PICTURE = "the file has no tikzpicture environment to measure"
NO_EXTENT = "the picture's extent was not printed (is its last tikzpicture inside a macro?)"
_NOT_COMPILED = "the figure does not compile"

_PICTURE_RE = re.compile(r"\\begin\s*\{tikzpicture\}")


@dataclass
class CheckResult:
    """`advisory` is kept out of `findings`: nothing about it is resolved or allowed. `layout` is
    what those reports were read against.
    """

    path: Path
    width_pt: float
    figure: FigureResult
    # Stroked lines not between two nodes, so unchecked; `None` where nothing was drawn.
    loose_lines: int | None = None
    findings: list[Finding] = field(default_factory=list)
    allowed: list[tuple[Allow, str]] = field(default_factory=list)
    stale: list[tuple[Allow, str]] = field(default_factory=list)
    unchecked: list[tuple[Allow, str]] = field(default_factory=list)
    malformed: list[Malformed] = field(default_factory=list)
    not_measured: list[tuple[str, str]] = field(default_factory=list)
    advisory: list[Finding] = field(default_factory=list)
    layout: str = ""


def check(
    path: Path, width_pt: float, layout: str = "", height_pt: float = ARTICLE.text_height_pt
) -> CheckResult:
    """The caller has checked that `lualatex`, `tikz.sty` and a UTF-8 `path` exist."""
    source = path.read_text(encoding="utf-8")  # pragma: no cover-windows
    skipped = "" if _pictures(source) else NO_PICTURE  # pragma: no cover-windows
    figure = check_figure(path, skipped, boxed=True)  # pragma: no cover-windows
    twin = _twin_text(path)  # pragma: no cover-windows
    return apply(
        path, width_pt, figure, source, layout, twin, height_pt
    )  # pragma: no cover-windows


def _twin_text(path: Path) -> str | None:
    """Undecodable bytes are replaced: a check must not crash on the twin."""
    twin = path.with_suffix(".txt")
    return twin.read_text(encoding="utf-8", errors="replace") if twin.is_file() else None


def apply(
    path: Path,
    width_pt: float,
    figure: FigureResult,
    source: str,
    layout: str = "",
    twin: str | None = None,
    height_pt: float = ARTICLE.text_height_pt,
) -> CheckResult:
    """Each allow is matched against everything that fired, so two allows for one target both
    report. `layout` overrides the figure's `% cg-layout:` line.
    """
    layout = layout or declared_layout(source)
    fired, not_measured = evaluate(source, figure, width_pt, layout)
    paired, unpaired = agree(source, twin, path.with_suffix(".txt").name)
    fired, not_measured = _in_rule_order(fired + paired), not_measured + unpaired
    rows, unmeasurable = reference(layout), _unmeasurable(source, figure)
    advisory, unmeasured = advise(figure, source, layout, rows, unmeasurable, height_pt=height_pt)
    advisory += wording_rules(source)[1]
    allows = parse_allows(source)
    settled = settle(allows.wellformed, fired, not_measured, layout, _names(figure))
    loose = sum(len(connectors(d)[1]) for d in panels(figure.drawn)) if figure.drawn else None
    return CheckResult(
        path,
        width_pt,
        figure,
        loose,
        settled.findings,
        settled.allowed,
        settled.stale,
        settled.unchecked,
        allows.malformed,
        not_measured + unmeasured,
        advisory,
        layout,
    )


def evaluate(
    source: str, figure: FigureResult, width_pt: float, layout: str = ""
) -> tuple[list[Finding], list[tuple[str, str]]]:
    """`(findings, not_measured)` in `RULES` order. `layout` feeds the connector exemptions; `""`
    reads the figure's own line.
    """
    findings: list[Finding] = []
    if figure.failed:
        findings.append(Finding("does-not-compile", FIGURE, figure.failed))
    missing = _missing(figure)
    not_measured = [(rule, missing) for rule in GEOMETRY] if missing else []
    if not missing:
        findings, not_measured = _size(source, figure, width_pt)
        findings += _geometry(figure)
        if _pictures(source) > 1 and not _split(figure):
            not_measured.append(("node-overlap", SEVERAL.format(_pictures(source))))
        else:
            findings += _overlaps(figure)
        connected, unmeasured = connector_rules(
            source, figure, layout or declared_layout(source), _pictures(source)
        )
        findings += connected
        not_measured += unmeasured
        contrasted, unmeasured = contrast_check(source, figure, _pictures(source))
        housed, more = house_check(source, figure)
        findings += contrasted + housed
        not_measured += unmeasured + more
    findings += source_rules(source, figure.drawn) + _static(figure) + wording_rules(source)[0]
    return _in_rule_order(findings), not_measured


def _in_rule_order(findings: list[Finding]) -> list[Finding]:
    order = list(RULES)
    return sorted(findings, key=lambda finding: order.index(finding.rule))


def _missing(figure: FigureResult) -> str:
    if figure.failed:
        return _NOT_COMPILED
    if figure.boxes is None:
        return figure.skipped
    if BBOX_NAME not in figure.boxes or figure.input_width is None:
        return NO_EXTENT
    return ""


def _names(figure: FigureResult) -> set[str] | None:
    """`None` where the geometry is missing."""
    if _missing(figure):
        return None
    return set(figure.boxes) | set(figure.drawn.nodes if figure.drawn else ())


def _unmeasurable(source: str, figure: FigureResult) -> str:
    """`""` when they can. Each picture has its own extent, so several are not measured."""
    pictures = _pictures(source)
    if pictures > 1 and not _missing(figure):
        return f"{pictures} tikzpictures; each has its own extent, not measured across them"
    return _missing(figure)


def _pictures(source: str) -> int:
    return len(_PICTURE_RE.findall(strip_comments(source)))


def _size(
    source: str, figure: FigureResult, width_pt: float
) -> tuple[list[Finding], list[tuple[str, str]]]:
    """Several pictures are seen side by side, so their width is the whole box and its extra width
    is spacing, not stray space.
    """
    pictures = _pictures(source)
    if pictures == 1 and not has_extent(figure.boxes):
        rules = ("size-width", "size-stray", "content-protrusion")
        return [], [(rule, UNRECORDED) for rule in rules]
    x1, _, x2, _ = figure.boxes[BBOX_NAME]
    picture = x2 - x1
    found, not_measured = [], []
    width, whole = (
        (figure.input_width, f" (whole input, {pictures} pictures)")
        if pictures > 1
        else (picture, "")
    )
    if width > width_pt + _HFUZZ_PT:
        found.append(
            Finding("size-width", FIGURE, f"{width:.1f}pt wide{whole}, target {width_pt:.1f}pt")
        )
    if pictures > 1:
        not_measured.append(
            ("size-stray", f"{pictures} tikzpictures; panels and their spacing are not stray")
        )
    elif figure.input_width - picture > _STRAY_PT:
        stray = figure.input_width - picture
        found.append(
            Finding(
                "size-stray",
                FIGURE,
                f"{stray:.1f}pt stray (input {figure.input_width:.1f}pt, picture {picture:.1f}pt)",
            )
        )
    return found, not_measured


def _geometry(figure: FigureResult) -> list[Finding]:
    found = []
    if figure.nothing_measurable:
        found.append(
            Finding("nothing-measurable", FIGURE, "names no node, so nothing was measured")
        )
    if figure.protruding:
        found.append(Finding("content-protrusion", FIGURE, "content protrudes past the main block"))
    return found


def _split(figure: FigureResult) -> bool:
    """Whether the probe measured each picture alone."""
    return bool(figure.drawn.panels if figure.drawn else figure.panels)


def _overlaps(figure: FigureResult) -> list[Finding]:
    """Every drawn node where the probe logged them, so unnamed text such as a zone title is
    measured.
    """
    if not figure.drawn:
        pairs = figure.overlapping
    else:
        pairs = [pair for drawn in panels(figure.drawn) for pair in drawn_overlaps(drawn)]
    return [Finding("node-overlap", f"{one}+{other}", "boxes intersect") for one, other in pairs]


def _static(figure: FigureResult) -> list[Finding]:
    """These hold whether or not the figure compiled."""
    found = []
    if figure.by_hand:
        found.append(Finding("loads-library-by-hand", FIGURE, ", ".join(figure.by_hand)))
    found += [
        Finding("node-text-overload", name, f"{count} words (over {MAX_NODE_WORDS})")
        for name, count in figure.overlong
    ]
    found += [
        Finding("stranded-arrowhead", f"({point})", "arrowhead lands mid-line")
        for point in figure.stranded
    ]
    return found
