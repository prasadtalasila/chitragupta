"""`focal-count`'s reading of a figure's source: which nodes carry an accent, `cgkey`, `cgkeystate`
or `cgfocus`.

An accent reached via a figure-defined style is not seen.
"""

import re

from chitragupta.core.markup.tex_comments import strip_comments
from chitragupta.core.tikz._scan import declaration
from chitragupta.core.tikz._source import node_keywords

# A whole style name, not `cgkeyish`.
_CGKEY_RE = re.compile(r"(?<![\w-])(?:cgkey(?:state)?|cgfocus)(?![\w-])")


def cgkey_nodes(source: str) -> list[str]:
    """`(unnamed)` for a node with no name."""
    return styled_nodes(source, _CGKEY_RE)


def styled_nodes(source: str, style: re.Pattern[str]) -> list[str]:
    """`(unnamed)` for a node with no name."""
    text = strip_comments(source)
    found = []
    for end in node_keywords(text):
        declared = declaration(text, end)
        if style.search(declared.options):
            found.append(declared.name or "(unnamed)")
    return found
