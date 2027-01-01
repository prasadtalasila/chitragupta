"""Markdown snippets to LaTeX in one pandoc process, for text not read from a draft."""

from chitragupta.core import config
from chitragupta.core import tex_engine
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
    args = [  # pragma: no cover-windows
        "--from=markdown",
        "--to=latex",
        "--wrap=none",
        "--no-highlight",
        "--lua-filter",
        str(config.shipped("assets", "pandoc", "breakable_inline_code.lua")),
    ]
    result = tex_engine.run(  # pragma: no cover-windows
        "pandoc", args, input=joined, timeout=tex_engine.TIMEOUT
    )
    result.check_returncode()
    parts = [part.strip() for part in result.stdout.split(f"%{_SEPARATOR}")]
    if len(parts) != len(texts):
        raise ConversionError(f"pandoc returned {len(parts)} parts for {len(texts)} texts")
    return parts
