"""Turning checked figures into a JSON payload, and that into the lines
the printed and the filed report share.

Nothing here checks anything. The emptiness proportion is labelled
advisory everywhere and kept out of `findings` (R3): a number in a
findings array is one something will try to drive to zero.
"""

from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import review
from chitragupta.core.review.figure_layout._result import FigureResult
from chitragupta.core.review.figure_layout._source import MAX_NODE_WORDS

# Said the same way in all three formats.
EMPTINESS_LABEL = "advisory, human-read only -- nothing consumes this"

# #405: "nothing here to check" used to print the same as "fine".
UNMEASURABLE = (
    "names no node, so nothing was measured -- the overlap, protrusion "
    "and emptiness checks did not run"
)


class DoesNotCompile(TypedDict):
    figure: str
    kind: Literal["does-not-compile"]
    detail: str


class NodeTextOverload(TypedDict):
    figure: str
    kind: Literal["node-text-overload"]
    node: str
    words: int


class NodeOverlap(TypedDict):
    figure: str
    kind: Literal["node-overlap"]
    nodes: list[str]


class StrandedArrowhead(TypedDict):
    figure: str
    kind: Literal["stranded-arrowhead"]
    at: str


class LoadsLibraryByHand(TypedDict):
    figure: str
    kind: Literal["loads-library-by-hand"]
    internal: str


class WholeFigureFinding(TypedDict):
    figure: str
    kind: Literal["content-protrusion", "nothing-measurable"]


FigureFinding = (
    DoesNotCompile
    | NodeTextOverload
    | NodeOverlap
    | StrandedArrowhead
    | LoadsLibraryByHand
    | WholeFigureFinding
)


def _of(found: list[dict], kind: str) -> list[dict]:
    return [finding for finding in found if finding["kind"] == kind]


def _finding_lines(found: list[dict]) -> list[str]:
    lines = [f"  - does not compile: {f['detail']}" for f in _of(found, "does-not-compile")]
    lines += [
        f"  - node `{f['node']}` has {f['words']} words (over {MAX_NODE_WORDS})"
        for f in _of(found, "node-text-overload")
    ]
    lines += [
        f"  - an arrowhead lands mid-line at `({f['at']})`, where another path "
        f"continues -- put the `->` on the last piece only"
        for f in _of(found, "stranded-arrowhead")
    ]
    lines += [
        f"  - loads its TikZ library by hand (`{f['internal']}`) -- the renderer loads "
        f"the union in the preamble, so delete this and keep only the plain "
        f"`\\usetikzlibrary` line"
        for f in _of(found, "loads-library-by-hand")
    ]
    lines += [
        f"  - nodes `{f['nodes'][0]}` and `{f['nodes'][1]}` overlap"
        for f in _of(found, "node-overlap")
    ]
    if _of(found, "content-protrusion"):
        lines.append("  - content protrudes past the main block, wasting vertical space")
    if _of(found, "nothing-measurable"):
        lines.append(f"  - {UNMEASURABLE}")
    return lines


def figure_lines(shown: dict, index: int) -> list[str]:
    """What the report says about figure `index` of `shown`, the payload
    with `extras()` added; shared by the printed and the filed report."""
    figure = shown["figures"][index]
    found = [f for f, at in zip(shown["findings"], shown["finding_figure"]) if at == index]
    lines = _finding_lines(found)
    if figure["names_unmeasured"]:
        # A diagnostic, not a finding: it makes a protrusion untrustworthy.
        # Named, not counted: a ratio is something to drive (R3).
        named = ", ".join(f"`{name}`" for name in figure["names_unmeasured"])
        lines.append(
            f"  - declared but not measured: {named} "
            f"(the geometry checks ran over less than the figure)"
        )
    if figure["edges"]:
        drawn = ", ".join(f"{one} -> {other}" for one, other in figure["edges"])
        lines.append(f"  - edges (confirm against the prose): {drawn}")
    if figure["empty_fraction"] is not None:
        lines.append(
            f"  - {figure['empty_fraction'] * 100:.0f}% of the figure's box is empty "
            f"({EMPTINESS_LABEL})"
        )
    if shown["geometry_skipped"]:
        lines.append(f"  - geometry not checked: {shown['geometry_skipped']}")
    return lines


def render_markdown(shown: dict) -> str:
    """The findings as a Markdown document, filed and read later."""
    lines = review.header(Path(shown["draft"]), "figure", shown["command"])
    lines += [
        "## How to read this",
        "",
        "Geometry, not taste. Every binary finding below is a fact about where",
        "TeX actually put something -- but a figure with no findings is not",
        "thereby a good figure, and docs/TIKZ-STYLE.md's own checklist has",
        "several items nothing here can see. Arrow crossings in particular are",
        "deliberately not checked.",
        "",
        "**The edge list is the one to read closely.** Nothing here knows which",
        "edges *should* exist, so confirming them against the prose the figure",
        "illustrates is the check -- and it is the failure mode that a review",
        "of the rendered picture would most easily miss.",
        "",
    ]
    if not shown["figures"]:
        lines += [f"No figures found in `{shown['draft']}`.", ""]
        return "\n".join(lines)
    for index, figure in enumerate(shown["figures"]):
        lines += ["## " + figure["path"], ""]
        said = [f"- {line.strip().removeprefix('- ')}" for line in figure_lines(shown, index)]
        # Every figure keeps its heading here: a filed record must show
        # what was checked.
        lines += said or ["Nothing to report for this figure."]
        lines.append("")
    return "\n".join(lines)


def _result_findings(result: FigureResult) -> list[FigureFinding]:
    figure = str(result.path)
    findings = []
    if result.failed:
        findings.append({"figure": figure, "kind": "does-not-compile", "detail": result.failed})
    findings += [
        {"figure": figure, "kind": "node-text-overload", "node": name, "words": count}
        for name, count in result.overlong
    ]
    findings += [
        {"figure": figure, "kind": "node-overlap", "nodes": [one, other]}
        for one, other in result.overlapping
    ]
    findings += [
        {"figure": figure, "kind": "stranded-arrowhead", "at": point} for point in result.stranded
    ]
    findings += [
        {"figure": figure, "kind": "loads-library-by-hand", "internal": internal}
        for internal in result.by_hand
    ]
    if result.protruding:
        findings.append({"figure": figure, "kind": "content-protrusion"})
    if result.nothing_measurable:
        findings.append({"figure": figure, "kind": "nothing-measurable"})
    return findings


def _findings(results: list[FigureResult]) -> list[FigureFinding]:
    """One object per binary finding.

    `empty_fraction` and the unmeasured names ride per-figure instead
    (R3: a score among findings is a target). `nothing-measurable` is
    binary with one fix, so it is a finding.
    """
    return [finding for result in results for finding in _result_findings(result)]


def extras(results: list[FigureResult]) -> dict:
    """What the printed and filed text need beyond the JSON document: the
    host's reason geometry was skipped (one per run), and the index into
    `figures` of each finding, since one figure can be named twice."""
    return {
        "geometry_skipped": results[0].skipped if results else "",
        "finding_figure": [
            index for index, result in enumerate(results) for _ in _result_findings(result)
        ],
    }


def payload(draft_path: Path, results: list[FigureResult], command: str) -> dict:
    """The findings as data: a serialisation, never a second computation."""
    body = review.envelope(draft_path, "figure", command)
    body.update(
        {
            "findings": _findings(results),
            "figures": [
                {
                    "path": str(result.path),
                    "edges": [list(edge) for edge in result.edges],
                    "empty_fraction": result.empty_fraction,
                    "empty_fraction_note": EMPTINESS_LABEL,
                    # True because a compile happened, not because anything
                    # was checked (#405); a shipped key, so the two fields
                    # beside it carry the fix.
                    "geometry_checked": result.boxes is not None,
                    "names_declared": result.declared,
                    "names_unmeasured": result.unmeasured,
                }
                for result in results
            ],
        }
    )
    return body
