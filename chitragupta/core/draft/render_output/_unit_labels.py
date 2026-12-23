"""A fragment's derived heading labels, prefixed with its unit id: units repeat section names, so
derived labels collide across a book's chapters. Author-written labels are left alone, as the
outline and registry resolve against them. pandoc's LaTeX writer ignores `--id-prefix`.
"""

from pathlib import Path

from chitragupta.core import config

FILTER = config.shipped("assets", "pandoc", "unit_labels.lua")


def pandoc_args(input_path: Path, fragment: bool) -> list[str]:
    """None for a standalone render."""
    if not fragment:
        return []
    return [
        "--lua-filter",
        str(FILTER),
        "--metadata",
        f"chitragupta-label-prefix={input_path.stem}-",
    ]
