"""The `python -m chitragupta.draft style` findings about tables.

Plain Python, since a table's relationship to the prose is not a Vale
pattern: a table with no caption renders unnumbered (WRITING-STANDARDS.md
§13), and one no sentence refers to is left to the reader (issue 395).
Only decidable checks: that a sentence explains a table is not.

A `.tex` fragment is out of scope (§13's carve-out): it carries a real
`\\begin{table}`. The marker syntax lives only in `core/draft/render_output/_tables.py`,
and id and reference checks are `style_elements.py`'s.
"""

import re
from pathlib import Path

from chitragupta.core.draft import citation_gate, style_captions, style_elements
from chitragupta.core.draft.render_output import _paths, _tables

RULES = {
    "no-caption": "chitragupta.TableNoCaption",
    "no-id": "chitragupta.TableNoId",
    "duplicate-id": "chitragupta.TableDuplicateId",
    "malformed-id": "chitragupta.TableMalformedId",
    "unreferenced": "chitragupta.TableUnreferenced",
    "unknown-ref": "chitragupta.TableUnknownRef",
    "ref-outside-section": "chitragupta.TableRefOutsideSection",
    "number-absent": "chitragupta.TableNumberAbsent",
    "caption-interprets": "chitragupta.CaptionInterprets",
}

_NUMBER_RE = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d+)?%?(?![\w])")
_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")
_BLANK_LINES_RE = re.compile(r"\n[ \t]*\n")
_NOISE_RE = re.compile(
    r"<!--.*?-->|\[[^\]]*@[^\]]*\]|§\s*\d+(?:\.\d+)*|\[\^[^\]]+\]|^\s*(?:[-*+]\s+)?\d+[.)]\s",
    re.DOTALL,
)

# A pipe table's row plus separator; the header row is what a finding
# points at.
_TABLE_HEAD_RE = re.compile(r"^[ \t]*\|.*\|[ \t]*\n[ \t]*\|[ \t:|-]+\|[ \t]*$", re.MULTILINE)

# Used only to tell "no caption" from "a caption nobody can refer to".
_CAPTION_RE = re.compile(r"^[ \t]*:[ \t]*\S.*$", re.MULTILINE)


def _finding(rule: str, match: str, line: int, message: str, repair: str = "edit") -> dict:
    """One finding in the shape `style_occurrences.group` merges, bound to `RULES`."""
    return style_elements.finding(RULES, rule, match, line, message, repair)


def _uncaptioned(text: str, tables: "list[_tables.Table]") -> "list[dict]":
    """A pipe table with no declared table attached to it.

    `no-id` where a caption is present: "add a caption" is the wrong
    instruction for someone who wrote one and left out the marker.
    """
    declared = {table.line for table in tables}
    captions = {_tables.line_of(text, m.start()) for m in _CAPTION_RE.finditer(text)}
    heads = [_tables.line_of(text, m.start()) for m in _TABLE_HEAD_RE.finditer(text)]
    # Split once, not per table (#511/m-77): O(document) per table on a
    # 178k-word book.
    lines = text.splitlines()
    found = []
    for index, line in enumerate(heads):
        # Bounded by the next table, or a bare table would claim a later
        # table's caption.
        next_head = heads[index + 1] if index + 1 < len(heads) else len(lines) + 1
        following = {c for c in captions if line < c < next_head}
        if following & declared:
            continue
        if following:
            found.append(
                _finding(
                    "no-id",
                    lines[line - 1].strip(),
                    min(following),
                    "this table's caption carries no `<!-- table: <id> -->` "
                    "marker under it, so no sentence can refer to it "
                    "(docs/writing-standards/tables.md §13).",
                )
            )
        else:
            found.append(
                _finding(
                    "no-caption",
                    lines[line - 1].strip(),
                    line,
                    "this table has no caption line, so it renders with no "
                    "number in every format (docs/writing-standards/tables.md §13).",
                )
            )
    return found


def _number_key(token: str) -> str:
    """`0.50`, `.5` and `0.5` agree, as do `50%` and `50`."""
    token = token.replace(",", "").rstrip("%")
    if token.startswith("."):
        token = "0" + token
    if "." in token:
        token = token.rstrip("0").rstrip(".")
    return token


def _numbers(text: str) -> "list[str]":
    return [m.group(0) for m in _NUMBER_RE.finditer(text) if any(c.isdigit() for c in m.group(0))]


def _is_year(token: str) -> bool:
    return token.isdigit() and 1900 <= int(token) <= 2099


def _cells(text: str, table: "_tables.Table") -> "set[str]":
    """The normalised numbers in the pipe rows above `table`'s caption."""
    rows = []
    for row in reversed(text.splitlines()[: table.line - 1]):
        if row.lstrip().startswith("|"):
            rows.append(row)
        elif row.strip() or rows:
            break
    return {_number_key(token) for row in rows for token in _numbers(row)}


def _sentences(text: str) -> "list[tuple[int, str]]":
    """Each sentence of each paragraph with the 1-based line it starts on."""
    found = []
    offset = 0
    for paragraph in _BLANK_LINES_RE.split(text):
        start = text.index(paragraph, offset)
        offset = start + len(paragraph)
        position = 0
        for sentence in _SENTENCE_END_RE.split(paragraph):
            at = paragraph.index(sentence, position)
            position = at + len(sentence)
            found.append((_tables.line_of(text, start + at), sentence))
    return found


def _number_problems(text: str, tables: "list[_tables.Table]") -> "list[dict]":
    by_id = {table.id: table for table in tables}
    found = []
    for line, sentence in _sentences(text):
        refs = [m.group("id") for m in _tables._REF_RE.finditer(sentence)]
        cited = [by_id[ref] for ref in refs if ref in by_id]
        if not cited:
            continue
        present = {key for table in cited for key in _cells(text, table)}
        seen = set()
        for token in _numbers(_NOISE_RE.sub(" ", sentence)):
            key = _number_key(token)
            if _is_year(token) or key in present or key in seen:
                continue
            seen.add(key)
            found.append(
                _finding(
                    "number-absent",
                    token,
                    line,
                    f"this sentence refers to a table and states `{token}`, "
                    "which is in none of that table's cells. Check the number "
                    "against the table (docs/writing-standards/tables.md §13).",
                    repair="review",
                )
            )
    return found


def findings(draft: Path) -> "list[dict]":
    """Every table finding for `draft`, ordered by where it is."""
    # `render`'s own Markdown test, so a draft is checked and rendered
    # under the same contract.
    if draft.suffix.lower() not in _paths._MARKDOWN_SUFFIXES:
        return []
    # Fenced code blanked in place, so a tutorial's example table is not
    # reported and line numbers stay true.
    text = citation_gate._blank_code(draft.read_text(encoding="utf-8"))
    tables = _tables.tables(text)
    found = (
        _uncaptioned(text, tables)
        + style_elements.id_problems(RULES, tables, "table", "tab")
        + style_elements.reference_problems(
            RULES,
            text,
            tables,
            _tables.references(text),
            "table",
            "docs/writing-standards/tables.md §13",
        )
        + _number_problems(text, tables)
        + style_captions.caption_problems(
            RULES, tables, "table", "docs/writing-standards/tables.md §13"
        )
    )
    return sorted(found, key=lambda finding: (finding["line"], finding["rule"]))
