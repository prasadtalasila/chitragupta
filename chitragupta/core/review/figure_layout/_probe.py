r"""Getting a figure's real geometry out of TeX: a node's box depends on fonts and TikZ's layout,
and the PDF keeps no node names, so an injected `\typeout` records name-to-box while TikZ still
knows it.
"""

import re
from dataclasses import dataclass, field

# This module's one patch point for external launches (#854): patching the global `subprocess.run`
# reaches every launch in the process.
from subprocess import TimeoutExpired
from subprocess import run as _run
import tempfile
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._tex_comments import blank_comments
from chitragupta.core import pdf_fonts, programs, tex_engine
from chitragupta.core.draft.render_output._tikz_libraries import libraries_in
from chitragupta.core.review.figure_layout._drawn import Drawn, parse_drawn
from chitragupta.core.review.figure_layout._geometry import BBOX_NAME, Box
from chitragupta.core.review.figure_layout._source import named_nodes

_CGBOX_RE = re.compile(
    r"^CGBOX (?P<name>.+?) "
    r"(?P<x1>-?[\d.]+)pt (?P<y1>-?[\d.]+)pt "
    r"(?P<x2>-?[\d.]+)pt (?P<y2>-?[\d.]+)pt\s*$",
    re.MULTILINE,
)

_CGWIDTH_RE = re.compile(r"^CGWIDTH (?P<wd>-?[\d.]+)pt\s*$", re.MULTILINE)


class FigureCompileError(RuntimeError):
    """One figure's own TikZ did not compile: the caller catches it and checks the rest."""


def node_names(source: str) -> list[str]:
    r"""In source order. Wrong in either direction fails badly: a spurious name makes
    `\pgfpointanchor` kill the compile; a missed one reads its band as empty. Names holding `#` sit
    in a macro definition and are skipped. The name may follow the position.
    """
    return [name for name, _ in named_nodes(source) if "#" not in name]


# Side anchors, not corners: corners lie on the curve for a circle (#1054), and a quarter-turned
# node's `west`/`east` share an x (#1064). `cg-figure-probe.tex` uses it too.
_SIDES = (
    "\\def\\cgside#1#2{\\pgfpointanchor{#1}{#2}\\pgfgetlastxy{\\cgpx}{\\cgpy}%\n"
    "  \\ifdim\\cgpx<\\cgx\\relax\\let\\cgx\\cgpx\\fi\n"
    "  \\ifdim\\cgpx>\\cgxx\\relax\\let\\cgxx\\cgpx\\fi\n"
    "  \\ifdim\\cgpy<\\cgy\\relax\\let\\cgy\\cgpy\\fi\n"
    "  \\ifdim\\cgpy>\\cgyy\\relax\\let\\cgyy\\cgpy\\fi}\n"
    "\\def\\cgsides#1{\\pgfpointanchor{#1}{west}\\pgfgetlastxy{\\cgx}{\\cgy}%\n"
    "  \\let\\cgxx\\cgx\\let\\cgyy\\cgy\n"
    "  \\cgside{#1}{south}\\cgside{#1}{east}\\cgside{#1}{north}}\n"
)


def scaffold(source: str, names: list[str], *, boxed: bool = False) -> str:
    r"""`boxed` preloads the figure's libraries and sets it in a box; together, or a library's load
    spaces count as width (#1046). The box is `\setbox...\hbox{}`: `\sbox` freezes `&`'s catcode,
    and `lrbox` trims the trailing space a stray would set. It is shipped because LuaTeX refuses a
    run with PDF objects and no page.

    `article`, not `standalone`, whose package `_require_tikz()` does not check. Coordinates via
    public `\pgfgetlastxy`: `\pgf@x` without `\makeatletter` silently prints literal text while
    exiting 0. Fonts and 12pt must match the pdf render, since a box is its label's width.

    Probes go inside the figure's own `tikzpicture`: in a later picture `current bounding box` is
    TikZ's empty sentinel.
    """
    figure = _with_probes_inside(source, names, boxed)
    libraries = libraries_in(source) if boxed else []
    if boxed:
        figure = (
            f"\\setbox\\cgfigbox=\\hbox{{%\n{figure}%\n}}%\n"
            "\\typeout{CGWIDTH \\the\\wd\\cgfigbox}%\n"
            "\\noindent\\usebox\\cgfigbox"
        )
    return (
        "\\documentclass[12pt]{article}\n"
        "\\usepackage{fontspec}\n"
        "\\usepackage{unicode-math}\n"
        f"{pdf_fonts.latex_fonts()}"
        "\\usepackage{tikz}\n"
        + (f"\\usetikzlibrary{{{','.join(libraries)}}}\n" if libraries else "")
        + (_drawing_hook() if boxed else "")
        + _SIDES
        + ("\\newsavebox\\cgfigbox\n" if boxed else "")
        + "\\begin{document}\n"
        f"{figure}\n"
        "\\end{document}\n"
    )


def _drawing_hook() -> str:
    r"""Inlined: the probe compiles behind the `openin_any=p` read fence (#823), so it cannot
    `\input` a file outside its own directory.
    """
    return config.shipped("assets", "latex", "cg-figure-probe.tex").read_text(encoding="utf-8")


_PICTURE_END_RE = re.compile(r"\\end\{tikzpicture\}")

# pgf records the picture that made each node; a later picture reusing the name overwrites it.
_MINE = "\\expandafter\\ifx\\csname pgf@sh@pi@{name}\\endcsname\\pgfpictureid"
_UNSET = "\\expandafter\\ifx\\csname pgf@sh@pi@{name}\\endcsname\\relax"


def _with_probes_inside(source: str, names: list[str], boxed: bool) -> str:
    """Before each picture ends, as each has its own frame: an earlier one probes only its own
    nodes, the last every other name too, so a misread name still fails as before. A commented end
    is no picture's. With no `tikzpicture`, the probes are appended and find nothing.
    """
    ends = [m.start() for m in _PICTURE_END_RE.finditer(blank_comments(source))]
    if not ends:
        return f"{source}\n{_probes(names, boxed, None, outside=True)}"
    pieces, start = [], 0
    for number, cut in enumerate(ends, 1):
        last = number == len(ends)
        mine = None if len(ends) == 1 else not last
        pieces += [source[start:cut], _probes(names, boxed, mine), "\n"]
        start = cut
    return "".join(pieces) + source[start:]


def _probes(names: list[str], boxed: bool, mine: bool | None, outside: bool = False) -> str:
    """`mine` is `None` for a lone picture, whose probes run unguarded."""
    # A macro-spelled name (`(s\i)`) is undefined after the loop and kills the compile (#1072):
    # left out here, kept in `names` as unmeasured.
    lines = [] if outside else ["\\typeout{CGPIC \\pgfpictureid}%"]
    for name in [*names, BBOX_NAME]:
        if "\\" in name:
            continue
        probe = (
            f"\\cgsides{{{name}}}%\n"
            f"\\typeout{{CGBOX {name} \\cgx\\space\\cgy\\space\\cgxx\\space\\cgyy}}"
        )
        if mine is not None and name != BBOX_NAME:
            probe = _guarded(name, probe, mine)
        lines.append(f"{probe}%")
    if boxed:
        lines.append("\\cgdumpmine%" if mine else "\\cgdumpnodes%")
    return "\n".join(lines)


def _guarded(name: str, probe: str, mine: bool) -> str:
    own = _MINE.format(name=name)
    if mine:
        return f"{own}{probe}\\fi"
    return f"{_UNSET.format(name=name)}{probe}\\else{own}{probe}\\fi\\fi"


def parse_boxes(log: str) -> dict[str, Box]:
    return {
        match.group("name"): (
            float(match.group("x1")),
            float(match.group("y1")),
            float(match.group("x2")),
            float(match.group("y2")),
        )
        for match in _CGBOX_RE.finditer(log)
    }


_PICTURE_RE = re.compile(r"^CGPIC \S+\s*$", re.MULTILINE)


def parse_panels(log: str) -> list[dict[str, Box]]:
    """Each picture's boxes, in its own frame; `[]` for a lone picture or none."""
    blocks = _PICTURE_RE.split(log)[1:]
    return [parse_boxes(block) for block in blocks] if len(blocks) > 1 else []


def parse_input_width(log: str) -> float | None:
    """`None` where the scaffold printed none."""
    match = _CGWIDTH_RE.search(log)
    return float(match.group("wd")) if match else None


@dataclass
class Measurement:
    """`input_width` is `None` unless `boxed`."""

    boxes: dict[str, Box]
    input_width: float | None = None
    # From the boxed compile's hook only.
    drawn: Drawn | None = None
    panels: list[dict[str, Box]] = field(default_factory=list)


def node_boxes(figure_path: Path) -> dict[str, Box]:
    return measure(figure_path).boxes  # pragma: no cover-windows


def measure(figure_path: Path, *, boxed: bool = False) -> Measurement:
    """Every artefact stays in the `TemporaryDirectory`, so a review never litters beside a draft.
    Raises `FigureCompileError` for a figure that does not compile.
    """
    # Needs a real lualatex, which CI's Windows leg does not install.
    source = figure_path.read_text(encoding="utf-8")  # pragma: no cover-windows
    with tempfile.TemporaryDirectory() as tmp:  # pragma: no cover-windows
        probe = Path(tmp) / "probe.tex"
        probe.write_text(scaffold(source, node_names(source), boxed=boxed), encoding="utf-8")
        try:
            result = _run(
                [
                    programs.require_program("lualatex"),
                    *tex_engine.engine_opts(),
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    probe.name,
                ],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
                # Draft text may be someone else's (#823): the pdf render's flags, read fence and
                # env; `max_print_line` keeps CGBOX whole.
                env=tex_engine.engine_env(),
                timeout=tex_engine.FIGURE_TIMEOUT,
            )
        except TimeoutExpired as exc:
            raise FigureCompileError(
                f"lualatex did not finish in {tex_engine.FIGURE_TIMEOUT} seconds and was stopped; "
                "a loop in the figure's TeX is the usual cause"
            ) from exc
        if result.returncode != 0:
            raise FigureCompileError(_compile_error_detail(result.stdout))
        log = result.stdout
        drawn = parse_drawn(log) if boxed else None
        return Measurement(parse_boxes(log), parse_input_width(log), drawn, parse_panels(log))


def _compile_error_detail(log: str) -> str:
    for line in log.splitlines():
        if line.startswith("!"):
            return line.strip()
    return "lualatex failed without reporting an error line"
