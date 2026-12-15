"""`math.md` rows a carry copies: the mapping rows, "Not mathematics" spans
and `## Symbols` rows of the mapped spans in the carried text, appended to
the target's tables byte for byte and never over a row the target holds.
On a move, the source's rows for spans it no longer uses go."""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.carry import Answers, CarryRefused, Choice, chose
from chitragupta.core.draft.carry.selection import (
    blocks,
    inserted,
    lf,
    lines_of,
    newline,
    relined,
    removed,
)
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.render_output._math import (
    _BLOCK_RE,
    _FENCE_RE,
    _NOT_MATH_ROW_RE,
    _ROW_RE,
    _SPAN_RE,
    MAPPING_FILENAME,
    _body_of,
    without_symbols,
)
from chitragupta.core.draft.render_output._math_findings import _used
from chitragupta.core.draft.render_output._math_symbols import _ROW_RE as _SYMBOL_ROW_RE
from chitragupta.core.draft.render_output._math_symbols import glossary_spans, load_symbols

_HEADERS = {
    "rows": "| ASCII in the draft | LaTeX |\n| --- | --- |\n",
    "code": "## Not mathematics\n\n| Code in the draft |\n| --- |\n",
    "symbols": "## Symbols\n\n| Symbol | Meaning |\n| --- | --- |\n",
}


@dataclass
class Table:
    text: str
    lines: list[str]
    latex: dict[str, str] = field(default_factory=dict)
    rows: dict[str, int] = field(default_factory=dict)
    code: dict[str, int] = field(default_factory=dict)
    symbols: dict[str, int] = field(default_factory=dict)


def path_of(draft: Path) -> Path:
    return dossier_dir(draft) / MAPPING_FILENAME


def parsed(text: str) -> Table:
    table = Table(text, lines_of(text))
    masked = without_symbols(lf(text)).splitlines()
    for index, line in enumerate(table.lines):
        bare = line.rstrip("\r\n")
        if (masked[index] if index < len(masked) else "") != bare:
            if found := _SYMBOL_ROW_RE.match(bare):
                table.symbols[found.group("symbol").strip()] = index
        elif found := _ROW_RE.match(bare):
            table.rows[found.group("ascii").strip()] = index
            table.latex[found.group("ascii").strip()] = found.group("latex").strip()
        elif found := _NOT_MATH_ROW_RE.match(bare):
            table.code[found.group("ascii").strip()] = index
    return table


def of(draft: Path) -> Table:
    path = path_of(draft)
    return parsed(path.read_bytes().decode("utf-8") if path.is_file() else "")


def bodies(text: str) -> set[str]:
    """Every backtick span outside a fence and every `<!-- math -->` body."""
    text = lf(text)
    masked = _BLOCK_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    masked = _FENCE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), masked)
    spans = {match.group("body").strip() for match in _SPAN_RE.finditer(masked)}
    return spans | {_body_of(match) for match in _BLOCK_RE.finditer(text)}


def used(text: str, source: Table) -> list[str]:
    """The source rows `text` uses, mapped and listed as code, in file order."""
    found = bodies(text)
    mapped = _used(found, source.latex)
    keys = [key for key in source.rows if key in mapped]
    return keys + [key for key in source.code if key in found and key not in keys]


def _conflicts(keys: list[str], source: Table, target: Table) -> list[str]:
    return [
        key
        for key in keys
        if (key in source.latex and key in target.code)
        or (key in source.latex and target.latex.get(key, source.latex[key]) != source.latex[key])
        or (key not in source.latex and key in target.latex)
    ]


def skipped(
    text: str, drafts: tuple[Path, Path], answers: Answers
) -> tuple[str, list[Choice], set[str]]:
    """`text` without the blocks whose mapping the target holds differently,
    when `--on-math-conflict skip`; the target's row stays either way."""
    source, target = of(drafts[0]), of(drafts[1])
    clashing = _conflicts(used(text, source), source, target)
    answer = answers.on_math_conflict
    choices = [
        chose("on_math_conflict", "the target maps it differently", f"`{key}`", answer)
        for key in clashing
    ]
    if answer != "skip" or not clashing:
        return text, choices, set()
    lines = lines_of(text)
    for span in reversed(blocks(lines)):
        if set(used("".join(lines[span.start - 1 : span.end]), source)) & set(clashing):
            lines = removed(lines, span)
    if not "".join(lines).strip():
        raise CarryRefused("Every carried block uses a span the target maps differently.")
    return "".join(lines), choices, set(clashing)


def _ended(line: str, ending: str) -> str:
    return line if line.endswith(("\n", "\r")) else line + ending


def _heading_at(lines: list[str], title: str, start: int = 0) -> int | None:
    found = (i for i in range(start, len(lines)) if lines[i].startswith(title))
    return next(found, None)


def _anchor(table: Table, group: str) -> int:
    """Where a new `group` table goes: rows ahead of the first `## `
    section, so `## Symbols` never swallows them; code ahead of
    `## Symbols`; symbols at the end of their section or of the file."""
    end = len(table.lines)
    if group == "rows":
        found = _heading_at(table.lines, "## ")
    elif group == "code":
        found = _heading_at(table.lines, "## Symbols")
    else:
        section = _heading_at(table.lines, "## Symbols")
        found = None if section is None else _heading_at(table.lines, "## ", section + 1)
    return end if found is None else found


def with_rows(text: str, group: str, rows: list[str], fallback: str = "\n") -> str:
    """`text` with `rows` after its `group` rows, each ending as the file's
    lines do, or as `fallback` for a file with none."""
    table = parsed(text)
    held = list(getattr(table, group).values())
    lines = list(table.lines)
    ending = newline(text, fallback)
    added = [row.rstrip("\r\n") + ending for row in rows]
    if held:
        at = max(held)
        lines[at] = _ended(lines[at], ending)
        return "".join(lines[: at + 1] + added + lines[at + 1 :])
    block = lines_of(relined(_HEADERS[group], ending)) + added
    section = group == "symbols" and _heading_at(lines, "## Symbols") is not None
    return "".join(inserted(lines, _anchor(table, group), block[2:] if section else block))


def dropped(text: str, keys: list[str]) -> str:
    table = parsed(text)
    doomed = {
        held[key] for held in (table.rows, table.code, table.symbols) for key in keys if key in held
    }
    return "".join(line for index, line in enumerate(table.lines) if index not in doomed)


def links(text: str, keys: list[str]) -> list[str]:
    """The glossary terms the `## Symbols` rows of `keys` link to."""
    return [m.text for symbol, m in load_symbols(lf(text)) if symbol in keys and m.kind == "link"]


def source_gone(carried: str, source: Path, new_source: str) -> list[str]:
    """The carried keys a moved-out source no longer uses anywhere."""
    table = of(source)
    still = set(used(new_source, table)) | set(_used(set(glossary_spans(source)), table.latex))
    return [key for key in used(carried, table) if key not in still]
