"""Tables: a caption and an id marker in the draft, a number in every rendered format.

The caption is text (it may cite, and the gate must see it); only the id hides in a comment.
LaTeX-bound output carries a label, so the consuming document decides the number; elsewhere it is
counted here. Not pandoc-crossref's `@tbl:id`: the gate would read it as a fabricated citekey.
`.tex` fragments are untouched.
"""

import re
from typing import NamedTuple

from chitragupta.core.draft.render_output._markers import live, sub_live


# The marker must sit directly under the caption: adjacency tells a caption from a paragraph
# starting with a colon.
_TABLE_RE = re.compile(
    r"^[ \t]*:[ \t]*(?P<caption>\S.*?)[ \t]*\n"
    r"[ \t]*<!--[ \t]*table:[ \t]*(?P<id>\S+)[ \t]*-->[ \t]*$",
    re.MULTILINE,
)

# A marker with no caption line above it, matched separately so it is reported as itself.
_MARKER_RE = re.compile(r"^[ \t]*<!--[ \t]*table:[ \t]*(?P<id>\S+)[ \t]*-->[ \t]*$", re.MULTILINE)

# Inline, because it stands in for a noun phrase inside a sentence.
_REF_RE = re.compile(r"<!--[ \t]*tableref:[ \t]*(?P<id>\S+?)[ \t]*-->")

# Same set as `_figures._TEX_FORMATS`, kept separate: figures care because TikZ draws nowhere else,
# a different reason that may change.
_LATEX_BOUND = {"tex", "latex", "pdf"}


class Table(NamedTuple):
    """`line` is for `style_tables.py`'s reports; nothing in this module reads it."""

    id: str
    caption: str
    number: int
    line: int


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def tables(text: str, latex: "bool | None" = None) -> "list[Table]":
    """In document order, which is LaTeX's counting order, so md/docx and pdf numbers agree.
    `latex` is `_markers.live`'s: `None` for text whose code is already blanked.
    """
    return [
        Table(m.group("id"), m.group("caption"), number, line_of(text, m.start()))
        for number, m in enumerate(live(_TABLE_RE, text, latex), start=1)
    ]


def references(text: str) -> "list[tuple[str, int]]":
    """(id, 1-based line)."""
    return [(m.group("id"), line_of(text, m.start())) for m in _REF_RE.finditer(text)]


def _caption_for(table: Table, output_format: str) -> str:
    if output_format in _LATEX_BOUND:
        return f": {table.caption}\\label{{tab:{table.id}}}"
    if output_format == "md":
        return f"**Table {table.number}:** {table.caption}"
    return f": Table {table.number}: {table.caption}"


def _reference_for(table: Table, output_format: str) -> str:
    """The LaTeX form is wrapped in a raw-attribute span: pandoc's reader owns `~` (subscript) and
    would escape the reference.
    """
    if output_format in _LATEX_BOUND:
        return f"`Table~\\ref{{tab:{table.id}}}`{{=latex}}"
    return f"Table {table.number}"


def substitute(text: str, output_format: str, latex: bool = False) -> str:
    """A reference to a missing table is left as is (deleting it would cut a noun phrase from a
    sentence); `warnings` reports it. Captions are numbered by position, so a reused id still
    numbers both.
    """
    declared = tables(text, latex)
    by_id = {table.id: table for table in declared}
    in_order = iter(declared)

    def _caption(_match: "re.Match[str]") -> str:
        return _caption_for(next(in_order), output_format)

    text = sub_live(_TABLE_RE, _caption, text, latex)

    def _reference(match: "re.Match[str]") -> str:
        table = by_id.get(match.group("id"))
        return match.group(0) if table is None else _reference_for(table, output_format)

    return sub_live(_REF_RE, _reference, text, latex)


def warnings(text: str, latex: bool = False) -> "list[str]":
    """Printed, never fatal."""
    ids = [table.id for table in tables(text, latex)]
    # Both patterns end at the same marker line's end, so the end offset (not the id) tells a
    # captioned marker from an uncaptioned one reusing its id.
    captioned = {m.end() for m in _TABLE_RE.finditer(text)}
    found = [
        f"`{marker.group('id')}` has no caption line above its marker, so nothing numbers it"
        for marker in live(_MARKER_RE, text, latex)
        if marker.end() not in captioned
    ]
    found += [
        f"`{table_id}` is declared by more than one table"
        for table_id in sorted(set(ids))
        if ids.count(table_id) > 1
    ]
    found += [
        f"`{ref}` is referred to but no table declares it"
        for ref in sorted({m.group("id") for m in live(_REF_RE, text, latex)} - set(ids))
    ]
    return found
