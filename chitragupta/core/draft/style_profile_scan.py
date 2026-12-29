"""Where a draft's headings are, line by line. A heading is what a repair edits unattended, so a
commented one, a `#` with no space and anything in a code fence are never one.
"""

import re

from chitragupta.core.markup import structure

_TEX_COMMAND = re.compile(r"\\[A-Za-z]+\*?\s*")
_TEX_SECTIONS = ("section", "subsection", "subsubsection")
# Code indented further is a list's, or an example shown as text, and is measured with it.
_FENCE_INDENT = 3

Entries = list[tuple[str | None, str]]


def tex_entries(text: str, plain: list[str]) -> Entries:
    """`plain` is `text` as Vale is given it. The text of any command in a title is kept."""
    entries: Entries = [
        (None, "" if line.lstrip().startswith("%") else shown)
        for line, shown in zip(text.splitlines(), plain)
    ]
    for each in structure.read(text, latex=True):
        if each.command in _TEX_SECTIONS and each.closed:
            title = _TEX_COMMAND.sub("", each.text).replace("{", "").replace("}", "")
            blank = [(None, "")] * (each.last - each.line)
            entries[each.line - 1 : each.last] = [(" ".join(title.split()), ""), *blank]
    return entries


def markdown_entries(text: str) -> Entries:
    """An underlined heading is measured as the prose it was before this read any."""
    lines = text.splitlines()
    titles = {each.line: each.text for each in structure.read(text) if each.kind == "hash"}
    code = structure.code_rows(text, indent=_FENCE_INDENT)
    return [
        (titles[row].strip(), "") if row in titles else (None, "" if row in code else line)
        for row, line in enumerate(lines, 1)
    ]
