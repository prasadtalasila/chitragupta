r"""A hidden mark at each figure in a pdf render, a named destination `cgfig:<base>`, so its page
can be read back.

The mark goes after the figure in the same paragraph: before it, it would remove a possible page
break. Both travel in one raw LaTeX block because pandoc escapes braces of unknown commands.
Markdown drafts and pdf output only: pandoc's LaTeX reader would print the mark.
"""

import re

PREFIX = "cgfig:"

# A base TeX can read inside `name{...}`. Anything else gets no mark rather than one that breaks
# the render.
_SAFE_BASE_RE = re.compile(r"[\w./-]+")

_DEST_RE = re.compile(r'^\s*(?P<page>\d+)\s+\[[^\]]*\]\s+"' + PREFIX + r'(?P<base>.*)"\s*$', re.M)


def figure_block(ref: str, base: str, marked: bool) -> str:
    """The mark is added when `marked` and the base can carry one. The group keeps the centring to
    this paragraph.
    """
    mark = ""
    if marked and _SAFE_BASE_RE.fullmatch(base):
        mark = f"\\unskip\\pdfextension dest name{{{PREFIX}{base}}} xyz\\relax"
    return f"```{{=latex}}\n{{\\centering\\input{{{ref}}}{mark}\\par}}\n```\n"


def pages(dests: str) -> dict[str, int]:
    return {match["base"]: int(match["page"]) for match in _DEST_RE.finditer(dests)}
