"""What pandoc's Markdown reader does not read as prose, found by block structure."""

# The gate must extract exactly the citations pandoc resolves;
# tests/core/draft/test_citation_gate_pandoc.py compares the two.
# Blanking prose pandoc reads makes a citation vanish from the gate, so a construct is blanked only
# when complete, and an unplaceable container is read as a larger indent. Known safe-side gaps:
# `$math$` and raw inline HTML other than comments.
# Linear: closers come from an index or memoised search, and containers deeper than `_MAX_DEPTH`
# are read as prose.

import re

from chitragupta.core.draft import _markdown_openers as openers
from chitragupta.core.draft._markdown_inline import InlineScanner
from chitragupta.core.draft._markdown_lines import (
    FenceClosers,
    Finder,
    Line,
    TableBorders,
    dedent,
    document_lines,
    drop,
    indent,
    is_blank,
    is_setext,
    is_term,
    simple_table,
    unquote,
)
from chitragupta.core.draft._markdown_marks import ContainerText, Found

# A thousand `>` would otherwise recurse past Python's limit.
_MAX_DEPTH = 32


class _Container(ContainerText):
    def __init__(self, lines: list[Line], depth: int, in_item: bool, found: Found) -> None:
        super().__init__(lines, found)
        self.depth = depth
        self.in_item = in_item
        self._closers = FenceClosers(lines)
        self._tables = TableBorders(lines)
        self._inline = InlineScanner(self)
        self._raw_closers: dict = {}
        self._defining = False

    def fence_at(self, row: int) -> "int | None":
        # None when the fence is not complete.
        line = self.lines[row]
        columns, chars = indent(line)
        match = openers.FENCE_RE.match(line.text, chars) if columns < 4 else None
        if not match:
            return None
        return self._closers.after(row, match.group(1)[0], len(match.group(1)))

    def interrupts(self, row: int) -> bool:
        # Short, since pandoc wants a blank line before most blocks. A definition or footnote
        # marker interrupts because a miss would cost a citation; a tilde fence does not.
        line = self.lines[row]
        columns, chars = indent(line)
        if columns >= 4:
            return False
        rest = line.text[chars:]
        if rest.startswith("```") and self.fence_at(row) is not None:
            return True
        if self.in_item and openers.ITEM_RE.match(rest):
            return True
        return bool(openers.DEFINITION_RE.match(rest) or openers.FOOTNOTE_RE.match(rest))

    def paragraph_end(self, row: int) -> int:
        row += 1
        while row < len(self.lines) and not is_blank(self.lines[row]) and not self.interrupts(row):
            row += 1
        return row

    def scan(self) -> None:
        row = 0
        while row < len(self.lines):
            row = self._block(row)

    def _block(self, row: int) -> int:
        # Returns the row after the block. Pandoc's order: a fence, a raw block and a bullet list,
        # then a setext heading and a simple table, and only then indented code and every other
        # container. Reading the later ones first blanks a line pandoc reads as prose.
        line = self.lines[row]
        if is_blank(line):
            return row + 1
        columns, chars = indent(line)
        rest = line.text[chars:]
        defining, self._defining = self._defining, False
        handled = self._term(row) if defining and columns < 4 else None
        handled = handled or (self._before_heading(row, chars, rest) if columns < 4 else None)
        handled = handled or self._heading(row) or self._table(row)
        if handled is not None:
            return handled
        if columns >= 4:
            return self._indented(row)
        handled = self._container(row, chars, rest) or self._term(row)
        handled = handled or self._reference(row, rest)
        if handled is not None:
            return handled
        end = row + 1 if openers.ATX_RE.match(rest) else self.paragraph_end(row)
        return self._inline.scan(row, end)

    def _before_heading(self, row: int, chars: int, rest: str) -> "int | None":
        handled = self._yaml(row, rest) or self._fence(row) or self._raw_block(row, rest)
        if handled is None and openers.BULLET_RE.match(rest):
            return self._container(row, chars, rest)
        return handled

    def _alone(self, line: Line) -> None:
        # Nothing in it pairs with anything outside it.
        InlineScanner(ContainerText([line], self.found)).scan(0, 1)

    def _term(self, row: int) -> "int | None":
        # Inside a definition list any line may be the next term, a bullet's included; elsewhere a
        # term is read after the lists and before a reference definition.
        if not is_term(self.lines, row):
            return None
        self._alone(self.lines[row])
        self._defining = True
        return row + 1

    def _heading(self, row: int) -> "int | None":
        if not is_setext(self.lines, row):
            return None
        self._alone(self.lines[row])
        return row + 2

    def _table(self, row: int) -> "int | None":
        table = simple_table(self.lines, row)
        if table is None:
            return None
        for cell in table[1]:
            self._alone(cell)
        return table[0]

    def _indented(self, row: int) -> int:
        # Paragraphs are consumed whole, so this is a block start.
        end = row
        while end < len(self.lines) and (
            is_blank(self.lines[end]) or indent(self.lines[end])[0] >= 4
        ):
            end += 1
        self.mark_rows(row, end - 1, code=True)
        return end

    def _yaml(self, row: int, rest: str) -> "int | None":
        # Skipped, not blanked: pandoc reads its values as Markdown, so a `nocite` list there is
        # citations.
        if self.depth or rest.rstrip() != "---" or rest != self.lines[row].text:
            return None
        if row and not is_blank(self.lines[row - 1]):
            return None
        if row + 1 == len(self.lines) or is_blank(self.lines[row + 1]):
            return None
        for end in range(row + 1, len(self.lines)):
            if self.lines[end].text.rstrip() in ("---", "..."):
                return end + 1
        return None

    def _fence(self, row: int) -> "int | None":
        # Code only with its closer: blanking an unclosed fence hides every later citation.
        end = self.fence_at(row)
        if end is None:
            return None
        if openers.RAW_TEX_RE.search(self.lines[row].text):
            self.mark_raw_tex(self.offsets[row], self.line_end(end), block=True)
        else:
            self.mark_rows(row, end, code=True)
        return end + 1

    def _container(self, row: int, chars: int, rest: str) -> "int | None":
        if openers.RULE_RE.match(rest):
            return self._tables.after(row) or row + 1
        if self.depth >= _MAX_DEPTH:
            return None
        if rest.startswith(">"):
            return self._quote(row)
        match = openers.FOOTNOTE_RE.match(rest)
        if match:
            return self._item(row, chars + match.end(), True, self.in_item)
        match = openers.ITEM_RE.match(rest)
        if match:
            example = openers.EXAMPLE_RE.fullmatch(match.group())
            below = self.lines[row + 1].text if row + 1 < len(self.lines) else ""
            if example and not openers.UNDERLINE_RE.match(below):
                self.found.labels.add(example.group(1) or example.group(2))
            defines = self._defining = match.group() in (":", "~")
            return self._item(row, chars + match.end(), defines, self.in_item or not defines)
        return None

    def _quote(self, row: int) -> int:
        # Includes the lazy lines pandoc lets follow a non-blank one.
        inner = [unquote(self.lines[row])]
        end = row + 1
        while end < len(self.lines):
            line = self.lines[end]
            columns, chars = indent(line)
            if columns < 4 and line.text[chars:].startswith(">"):
                inner.append(unquote(line))
            elif not is_blank(line) and not is_blank(self.lines[end - 1]):
                inner.append(line)
            else:
                break
            end += 1
        _Container(inner, self.depth + 1, self.in_item, self.found).scan()
        return end

    def _item(self, row: int, marker_end: int, four: bool, listed: bool) -> int:
        # The content column is the first non-space after the marker, or one past it when 5+ spaces
        # open indented code; a footnote's or a definition's is four (`four`). Indented and lazy
        # continuation lines belong to the item. A list marker interrupts a paragraph inside only
        # when `listed`: a footnote or definition outside a list keeps such a line as text, so
        # `@key.` there is a citation.
        line = self.lines[row]
        after = drop(line, marker_end)
        gap, gap_chars = indent(after)
        marker = after.col - line.col
        if four:
            column, first = 4, drop(after, gap_chars)
        elif 0 < gap <= 4 and not is_blank(after):
            column, first = marker + gap, drop(after, gap_chars)
        else:
            column, first = marker + 1, dedent(after, 1)
        inner = [first]
        last = row
        for end in range(row + 1, len(self.lines)):
            nxt = self.lines[end]
            if is_blank(nxt):
                continue
            columns, chars = indent(nxt)
            if columns >= column:
                inner.extend(dedent(self.lines[k], column) for k in range(last + 1, end + 1))
            elif end == last + 1 and not self._interrupts_lazily(nxt.text, chars, listed):
                inner.append(nxt)
            else:
                break
            last = end
        _Container(inner, self.depth + 1, listed, self.found).scan()
        return last + 1

    @staticmethod
    def _interrupts_lazily(text: str, chars: int, listed: bool) -> bool:
        if listed:
            return bool(openers.ITEM_RE.match(text, chars))
        return bool(
            openers.DEFINITION_RE.match(text, chars) or openers.FOOTNOTE_RE.match(text, chars)
        )

    def _raw_block(self, row: int, rest: str) -> "int | None":
        """Raw to their closing tag, as pandoc keeps them. Unclosed, they are prose."""
        match = openers.RAW_BLOCK_RE.match(rest)
        if not match:
            return None
        tag = match.group(1).lower()
        finder = self._raw_closers.setdefault(
            tag, Finder(self.text, re.compile(rf"</{tag}\s*>", re.IGNORECASE))
        )
        found = finder.find(self.offsets[row])
        if found is None:
            return None
        self.mark(self.offsets[row], found.end(), code=False)
        return self.row_of(found.end() - 1) + 1

    def _reference(self, row: int, rest: str) -> "int | None":
        if not openers.REFERENCE_RE.match(rest):
            return None
        self.mark_rows(row, row, code=False)
        return row + 1


def _scan(text: str) -> Found:
    found = Found()
    _Container(document_lines(text), 0, False, found).scan()
    return found


def non_prose_spans(text: str, *, code_only: bool = False) -> list[tuple[int, int]]:
    """With `code_only`, just the fenced, indented and inline code. Ranges never include a
    newline.
    """
    return [(start, end) for start, end, code in _scan(text).spans if code or not code_only]


def prose(text: str) -> tuple[str, set[str]]:
    """`blank(text)` and the example-list labels `text` defines. Only a list-item marker defines a
    label: reading `(@label)` elsewhere as one would hide a citation.
    """
    found = _scan(text)
    return _blanked(text, [(start, end) for start, end, _ in found.spans]), found.labels


def raw_tex_spans(text: str) -> list[tuple[int, int, bool]]:
    """(start, end, block), in document order: a complete raw LaTeX fence (`block`) or an inline
    span, attribute included. Never one inside code.
    """
    return sorted(_scan(text).raw_tex)


def _blanked(text: str, spans: list[tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        chars[start:end] = " " * (end - start)
    return "".join(chars)


def blank(text: str, *, code_only: bool = False) -> str:
    """Every offset and line number is unchanged."""
    return _blanked(text, non_prose_spans(text, code_only=code_only))
