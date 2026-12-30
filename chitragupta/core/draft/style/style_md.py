"""The shape of `style.md`: its rows, its text and the numbers that fill them. Pure functions."""

import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from chitragupta.core import config
from chitragupta.core.draft.style import profile as style_profile
from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.draft.style.profile import FEATURES, REPAIR, Measures

_T = TypeVar("_T")

MIN_PAPERS = 3
NONE = "-"
_SOURCE_COUNT = re.compile(r"^(.*) \((\d+) papers\)$")
_CASE_COUNT = re.compile(r"^(\w+) x(\d+)$")
_FORMATS = {
    "avg-sentence-words": "{:.1f}",
    "passive-share": "{:.2f}",
    "longest-sentence-words": "{:d}",
    "we-per-paragraph-max": "{:d}",
}
_COLUMNS = ("feature", "low", "high", "papers", "values", "repair")
_HEADINGS = ("## Measured", "## Observed", "## Conflicts with the writing standards")


class StyleError(DossierError):
    pass


@dataclass(frozen=True)
class Row:
    feature: str
    low: str
    high: str
    papers: int
    values: str
    repair: str


@dataclass(frozen=True)
class StyleDoc:
    source: str
    papers: list[str]
    rows: list[Row]
    observed: str
    conflicts: list[dict[str, str]]
    measured_with: str = field(default="")
    # Those chosen one by one beside a collection, which `source` only counts.
    single: list[str] = field(default_factory=list)


def _bounds(values: list[str]) -> tuple[str, str]:
    if len(values) < MIN_PAPERS:
        return NONE, NONE
    return values[0], values[-1]


def _row(feature: str, per_paper: dict[str, Measures]) -> Row:
    measured = [
        style_profile.value(m, feature)
        for m in per_paper.values()
        if style_profile.value(m, feature) is not None
    ]
    if feature == "heading-case":
        counts = sorted(
            ((case, measured.count(case)) for case in set(measured)), key=lambda c: (-c[1], c[0])
        )
        text = ", ".join(f"{case} x{n}" for case, n in counts)
        low, high = (
            (counts[0][0],) * 2 if len(counts) == 1 and len(measured) >= MIN_PAPERS else (NONE,) * 2
        )
        return Row(feature, low, high, len(measured), text or NONE, REPAIR[feature])
    ordered = [_FORMATS[feature].format(n) for n in sorted(measured)]
    low, high = _bounds(ordered)
    return Row(feature, low, high, len(measured), ", ".join(ordered) or NONE, REPAIR[feature])


def aggregate(per_paper: dict[str, Measures]) -> list[Row]:
    """In `FEATURES` order."""
    return [_row(feature, per_paper) for feature in FEATURES]


def derived_bounds(row: Row) -> tuple[str, str]:
    if row.feature == "heading-case":
        cases = [m.group(1) for m in map(_CASE_COUNT.match, row.values.split(", ")) if m]
        return (cases[0],) * 2 if len(cases) == 1 and row.papers >= MIN_PAPERS else (NONE,) * 2
    tokens = []
    for token in row.values.split(", "):
        try:
            tokens.append((float(token), token))
        except ValueError:
            continue
    ordered = [token for _, token in sorted(tokens)]
    return _bounds(ordered)


def table_conflicts(rows: list[Row]) -> list[dict[str, str]]:
    with config.STYLE_CONFLICTS_PATH.open("rb") as handle:
        standards = tomllib.load(handle)
    return [
        {
            "feature": row.feature,
            "standard": standards[row.feature]["standard"],
            "found-by": "table",
        }
        for row in rows
        if row.feature in standards
    ]


def render(doc: StyleDoc) -> str:
    lines = [
        "# Style learnt from example papers",
        "",
        f"- source: {doc.source} ({len(doc.papers)} papers)",
        f"- papers: {', '.join(doc.papers)}",
        *([f"- chosen-singly: {', '.join(doc.single)}"] if doc.single else []),
        f"- measured-with: {doc.measured_with}",
        "",
        _HEADINGS[0],
        "",
        "Written by `dossier style --from`. Edit `low`/`high` to move a range;",
        "`values` keeps what was measured.",
        "",
        f"| {' | '.join(_COLUMNS)} |",
        f"| {' | '.join('---' for _ in _COLUMNS)} |",
    ]
    lines += [
        f"| {r.feature} | {r.low} | {r.high} | {r.papers} | {r.values} | {r.repair} |"
        for r in doc.rows
    ]
    lines += [
        "",
        _HEADINGS[1],
        "",
        doc.observed,
        "",
        _HEADINGS[2],
        "",
        "The standards always win.",
        "",
    ]
    for conflict in doc.conflicts:
        head = "feature" if "feature" in conflict else "pattern"
        lines.append(f"- {head}: {conflict[head]}")
        lines += [f"  {key}: {value}" for key, value in conflict.items() if key != head]
    return "\n".join(lines) + "\n"


def _split(text: str) -> dict[str, list[tuple[int, str]]]:
    sections: dict[str, list[tuple[int, str]]] = {"": []}
    current = ""
    for number, line in enumerate(text.splitlines(), 1):
        if line in _HEADINGS and line not in sections:
            current = line
            sections[current] = []
        else:
            sections[current].append((number, line))
    for heading in _HEADINGS:
        if heading not in sections:
            raise StyleError(f"style.md has no `{heading}` section.")
    return sections


def _header(lines: list[tuple[int, str]]) -> dict[str, str]:
    found: dict[str, str] = {}
    for number, line in lines:
        if line.startswith("- "):
            key, sep, rest = line[2:].partition(": ")
            if not sep:
                raise StyleError(f"style.md line {number}: expected `- key: value`, got {line!r}.")
            found[key] = rest
    for key in ("source", "papers", "measured-with"):
        if key not in found:
            raise StyleError(f"style.md has no `- {key}:` line.")
    return found


def _table(lines: list[tuple[int, str]]) -> list[Row]:
    rows = []
    cells = [
        (n, [c.strip() for c in line.strip("|").split("|")])
        for n, line in lines
        if line.startswith("|")
    ]
    if len(cells) < 2 or cells[0][1] != list(_COLUMNS):
        raise StyleError("style.md's Measured table has no `feature | low | ...` header row.")
    for number, parts in cells[2:]:
        if len(parts) != len(_COLUMNS) or not parts[3].isdigit():
            raise StyleError(f"style.md line {number}: not a Measured table row.")
        rows.append(Row(parts[0], parts[1], parts[2], int(parts[3]), parts[4], parts[5]))
    return rows


def _conflicts(lines: list[tuple[int, str]]) -> tuple[list[dict[str, str]], list[str]]:
    """The conflicts, and one sentence per line that is not a field of one. The fields under an
    unreadable first line are unreadable too, or they would change the conflict above it.
    """
    conflicts: list[dict[str, str]] = []
    unreadable: list[str] = []
    under = False
    for number, line in lines:
        if not line.strip() or line == "The standards always win.":
            continue
        indented = line.startswith("  ")
        key, sep, rest = line[2:].partition(": ") if line.startswith(("- ", "  ")) else ("", "", "")
        if (
            not sep
            or (not indented and key not in ("feature", "pattern"))
            or (indented and not under)
        ):
            unreadable.append(f"style.md line {number}: expected a conflict field, got {line!r}.")
            under = under and indented
        elif indented:
            conflicts[-1][key] = rest
        else:
            conflicts.append({key: rest})
            under = True
    return conflicts, unreadable


def _parse_leaving_out(text: str) -> tuple[StyleDoc, list[str]]:
    sections = _split(text)
    header = _header(sections[""])
    counted = _SOURCE_COUNT.match(header["source"])
    body = [line for _, line in sections[_HEADINGS[1]]]
    rows = _table(sections[_HEADINGS[0]])
    conflicts, unreadable = _conflicts(sections[_HEADINGS[2]])
    doc = StyleDoc(
        source=counted.group(1) if counted else header["source"],
        papers=[p for p in header["papers"].split(", ") if p],
        rows=rows,
        observed="\n".join(body).strip("\n"),
        conflicts=conflicts,
        measured_with=header["measured-with"],
        single=[p for p in header.get("chosen-singly", "").split(", ") if p],
    )
    return doc, unreadable


def parse(text: str) -> StyleDoc:
    """Raises `StyleError` naming the line it cannot read."""
    doc, unreadable = _parse_leaving_out(text)
    if unreadable:
        raise StyleError(unreadable[0])
    return doc


def _read(target: Path, parsed: Callable[[str], _T]) -> tuple[str, _T]:
    """A file that cannot be read says how to recover."""
    try:
        text = target.read_text(encoding="utf-8")
        return text, parsed(text)
    except (StyleError, UnicodeDecodeError) as exc:
        problem = (
            "is not valid UTF-8" if isinstance(exc, UnicodeDecodeError) else str(exc).rstrip(".")
        )
        raise StyleError(
            f"{target} cannot be read: {problem}. Fix the line it names, or delete "
            "style.md and re-run `dossier style --from`."
        ) from exc


def read_doc(target: Path) -> tuple[str, StyleDoc]:
    return _read(target, parse)


def read_for_check(target: Path) -> tuple[str, StyleDoc, list[str]]:
    """Leaves out the conflict lines it cannot read and names them. Never for a caller that writes
    the file again, which would lose them.
    """
    text, (doc, unreadable) = _read(target, _parse_leaving_out)
    return text, doc, unreadable
