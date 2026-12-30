"""Markdown snippets to LaTeX in one pandoc process, for text not read from a draft."""

import subprocess

from chitragupta.core import config
from chitragupta.core import programs
from chitragupta.core.draft.render_output._errors import ConversionError, require_binary

# A raw LaTeX block, not a paragraph: a text starting `: ` would turn a separator paragraph into a
# definition-list term.
_SEPARATOR = "CHITRAGUPTATEXTSEPARATOR"
_SEPARATOR_BLOCK = f"\n\n```{{=latex}}\n%{_SEPARATOR}\n```\n\n"


def markdown_to_latex(texts: "list[str]") -> "list[str]":
    """In order, with the draft render's inline-code filter so code spans break the same way."""
    if any(_SEPARATOR in text for text in texts):
        raise ConversionError(f"a text holds the separator {_SEPARATOR!r}")
    if not texts:
        return []
    require_binary("pandoc")
    joined = _SEPARATOR_BLOCK.join(texts)
    argv = [  # pragma: no cover-windows
        programs.require_program("pandoc"),
        "--from=markdown",
        "--to=latex",
        "--wrap=none",
        "--no-highlight",
        "--lua-filter",
        str(config.shipped("assets", "pandoc", "breakable_inline_code.lua")),
    ]
    result = subprocess.run(  # pragma: no cover-windows
        argv, input=joined, check=True, capture_output=True, text=True
    )
    parts = [part.strip() for part in result.stdout.split(f"%{_SEPARATOR}")]
    if len(parts) != len(texts):
        raise ConversionError(f"pandoc returned {len(parts)} parts for {len(texts)} texts")
    return parts
