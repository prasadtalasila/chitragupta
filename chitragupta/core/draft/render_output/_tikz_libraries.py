r"""Which TikZ libraries a draft's figures ask for, as one preamble load.

Never loaded inside a figure's float: a library's macros are defined locally but its loaded flag
globally, so the second float finds no macros, and forcing a reload shifts nodes with a clean exit.
"""

import re
from pathlib import Path

# `strip_comments` lives in a leaf module so `chitragupta.core.figure` can use it without importing
# this package; older callers still import it from here.
from chitragupta.core import events
from chitragupta.core.markup.tex_comments import strip_comments
from chitragupta.core.draft.render_output._figures import _TEX_FORMATS, _resolve_sibling

# PGF has no optional-argument form.
_USETIKZLIBRARY_RE = re.compile(r"\\usetikzlibrary\s*\{([^}]*)\}")


def libraries_in(source: str) -> list[str]:
    r"""In source order, deduped. An empty name is dropped: loading it is fatal in TeX."""
    names: list[str] = []
    for group in _USETIKZLIBRARY_RE.findall(strip_comments(source)):
        for raw in group.split(","):
            name = raw.strip()
            if name and name not in names:
                names.append(name)
    return names


def library_union(figure_refs: list[str], draft_dir: Path) -> list[str]:
    """Sorted, not set order: output must be byte-identical across processes. An unreadable
    reference contributes nothing silently: `_figure_warnings` reports it.
    """
    found: set[str] = set()
    for ref in figure_refs:
        resolved = _resolve_sibling(draft_dir, ref)
        if resolved is not None:
            found.update(libraries_in(resolved.read_text(encoding="utf-8", errors="replace")))
    return sorted(found)


def preamble_libraries(
    figure_refs: list[str], draft_dir: Path, fragment: bool, output_format: str
) -> list[str]:
    r"""A `--fragment` has no preamble, so one stderr line tells the skill what the including
    document must load.
    """
    libraries = library_union(figure_refs, draft_dir)
    if fragment and libraries and output_format in _TEX_FORMATS:
        events.note(
            f"[tikz-libraries] {','.join(libraries)} -- a fragment has no preamble; "
            "load these in the assembling document"
        )
    return libraries


def header_include(libraries: list[str]) -> str:
    r"""One string, since the libraries need `tikz` loaded first and pandoc's order for repeated
    variables is no contract.
    """
    load = r"\usepackage{tikz}"
    if not libraries:
        return load
    return load + r"\usetikzlibrary{" + ",".join(libraries) + "}"
