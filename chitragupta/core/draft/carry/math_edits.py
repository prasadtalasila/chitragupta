"""What carrying mapped mathematics does to each draft's `math.md`, and
the two warnings it owes: one form of mathematics per draft, and the
target's own spans the new rows turn into `[math]` gaps."""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.carry import math_rows
from chitragupta.core.draft.carry.math_rows import Table
from chitragupta.core.draft.carry.selection import newline
from chitragupta.core.draft.render_output._math_findings import findings
from chitragupta.core.draft.render_output._math_symbols import glossary_spans
from chitragupta.core.draft.style_latex import MATH

_GAPS = ("gap", "symbol")


@dataclass
class MathEdit:
    files: dict[Path, str] = field(default_factory=dict)
    rows: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)


def _raw(source: Table, group: str, keys: list[str]) -> list[str]:
    held = getattr(source, group)
    return [source.lines[held[key]] for key in keys]


def _forms(text: str, keys: list[str], target_text: str, target: Table) -> list[str]:
    mapped = ", ".join(f"`{key}`" for key in keys)
    if keys and MATH.search(target_text) and not target.latex:
        return [
            f"The carried text maps {mapped} through math.md, but the target writes its "
            "mathematics inline as $...$; one form per draft (WRITING-STANDARDS §12), and "
            "nothing is converted."
        ]
    inline = list(dict.fromkeys(MATH.findall(text)))
    if inline and target.latex:
        return [
            f"The carried text writes {', '.join(inline)} inline, but the target maps its "
            "mathematics through math.md; one form per draft (WRITING-STANDARDS §12), and "
            "nothing is converted."
        ]
    return []


def _gaps(target_text: str, draft: Path, before: Table, after: Table) -> list[str]:
    glossary = glossary_spans(draft)

    def found(table: Table, has_file: bool) -> list[str]:
        held = findings(target_text, table.latex, has_file, frozenset(table.code), glossary)
        return [finding.message for finding in held if finding.kind in _GAPS]

    old = found(before, bool(before.text))
    return [message for message in found(after, True) if message not in old]


def target_edit(text: str, drafts: tuple[Path, Path], target_text: str) -> MathEdit:
    """The source rows `text` uses and the target lacks, appended; a row the
    target holds, the same or not, is left as the target wrote it."""
    source, target = math_rows.of(drafts[0]), math_rows.of(drafts[1])
    edit = MathEdit()
    keys = math_rows.used(text, source)
    held = set(target.latex) | set(target.code)
    mapped = [key for key in keys if key in source.latex and key not in held]
    code = [key for key in keys if key not in source.latex and key not in held]
    symbols = [key for key in mapped if key in source.symbols and key not in target.symbols]
    edit.warnings += _forms(text, [key for key in keys if key in source.latex], target_text, target)
    if not mapped and not code:
        return edit
    new = target.text
    for group, wanted in (("rows", mapped), ("code", code), ("symbols", symbols)):
        if wanted:
            raw = _raw(source, group, wanted)
            new = math_rows.with_rows(new, group, raw, newline(target_text))
    edit.files[math_rows.path_of(drafts[1])] = new
    edit.rows = mapped + code
    edit.links = math_rows.links(source.text, symbols)
    for gap in _gaps(target_text, drafts[1], target, math_rows.parsed(new)):
        edit.warnings.append(f"A new math.md row makes a [math] gap in the target: {gap}.")
        edit.checklist.append(f"Give the target a math.md row or reword: {gap}.")
    return edit


def source_edit(text: str, source: Path, new_source: str) -> MathEdit:
    edit = MathEdit(rows=math_rows.source_gone(text, source, new_source))
    if edit.rows:
        path = math_rows.path_of(source)
        edit.files[path] = math_rows.dropped(math_rows.of(source).text, edit.rows)
    return edit
