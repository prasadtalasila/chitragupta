"""A textbook chapter's Check yourself blocks, `::: {.check}` divs drawn as a box in LaTeX-bound
output only.

The filter runs only when `has_check_block` finds a block, so a div pandoc accepts but this misses
stays unboxed instead of naming an undefined environment.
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
    """Outside fenced code."""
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
