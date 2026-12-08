"""A textbook chapter's Check yourself blocks: `::: {.check}` divs that
`assets/pandoc/check_blocks.lua` draws as a `checkbox` (from
`assets/latex/chitragupta-check.tex`) in LaTeX-bound output only.

Wired like `_floats`: a standalone render gets the definition by
`--include-in-header`, a fragment gets a copy beside it and a note naming
the `\\input` its book needs. The filter runs only when `has_check_block`
finds a block, so a div pandoc accepts but this misses stays unboxed
instead of naming an undefined environment.
"""

import re
import shutil
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.render_output._tables import _LATEX_BOUND

NAME = "chitragupta-check"
FILTER = config.shipped("assets", "pandoc", "check_blocks.lua")

_OPENING = re.compile(
    r"^[ \t]*:{3,}[ \t]*(?:\{[^}\n]*(?<![\w-])\.check(?![\w-])[^}\n]*\}|check)[ \t]*:*[ \t]*$",
    re.MULTILINE,
)


def path() -> Path:
    return config.shipped("assets", "latex", f"{NAME}.tex")


def has_check_block(text: str) -> bool:
    """Whether `text` opens a check div outside fenced code."""
    return bool(_OPENING.search(citation_gate._blank_code(text, latex=False)))


def pandoc_args(output_format: str, fragment: bool, has_block: bool, out_dir: Path) -> list[str]:
    if output_format not in _LATEX_BOUND or not has_block:
        return []
    boxed = ["--lua-filter", str(FILTER)]
    if not fragment:
        return [*boxed, "--include-in-header", str(path())]
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path(), out_dir / f"{NAME}.tex")
    events.note(
        f"[check] {NAME}.tex copied beside the fragment -- a fragment has no "
        f"preamble; \\input{{{NAME}}} in the assembling document's preamble"
    )
    return boxed
