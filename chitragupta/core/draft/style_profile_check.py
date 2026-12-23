"""A draft's headings and "we" against the style learnt from example
papers (#1181), measured by the code that measured the papers."""

import math
from pathlib import Path

from chitragupta.core.draft import style_profile, style_profile_scan
from chitragupta.core.draft.dossier import STYLE_MD, DossierError, dossier_dir
from chitragupta.core.draft.dossier._style_doc import Row, StyleDoc, StyleError, parse

_CASES = ("sentence", "title")
_ACTIONABLE = ("edit", "review")
_SNIPPET_WORDS = 8


def _snippet(text: str) -> str:
    return " ".join(text.split()[:_SNIPPET_WORDS])


def _maximum(row: Row) -> float | None:
    try:
        found = float(row.high)
    except ValueError:
        return None
    return found if math.isfinite(found) else None


def profile_findings(draft: Path) -> tuple[list[dict], list[str]]:
    """`(findings, warnings)` for `draft` against its dossier's
    `style.md`; `([], [])` with none. Raises `ProfileValeMissing` when
    Vale cannot measure, for `style_check.check` to report as a profile
    warning beside the house findings."""
    try:
        target = dossier_dir(draft) / STYLE_MD
    except DossierError:
        return [], []
    if not target.is_file():
        return [], []
    try:
        doc = parse(target.read_text(encoding="utf-8"))
    except StyleError as exc:
        return [], [str(exc)]
    except UnicodeDecodeError:
        return [], [f"{target} is not valid UTF-8, so no learnt style was checked."]
    active, warnings = _active_rows(doc)
    if not active:
        return [], warnings
    blocks = style_profile_scan.draft_blocks(draft)
    measures = style_profile.measure(blocks)
    found = _heading_findings(blocks, measures, active.get("heading-case"))
    found += _we_findings(blocks, measures, active.get("we-per-paragraph-max"))
    return sorted(found, key=lambda f: f["line"]), warnings


def _active_rows(doc: StyleDoc) -> tuple[dict[str, Row], list[str]]:
    rows = {row.feature: row for row in doc.rows}
    silenced = {c["feature"] for c in doc.conflicts if "feature" in c}
    warnings: list[str] = []
    active: dict[str, Row] = {}
    for feature in ("heading-case", "we-per-paragraph-max"):
        row = rows.get(feature)
        if row is None:
            warnings.append(f"style.md has no `{feature}` row, so it was not checked.")
        elif row.repair not in _ACTIONABLE or feature in silenced or "-" in (row.low, row.high):
            continue
        elif feature == "heading-case" and row.low not in _CASES:
            warnings.append(
                f"style.md `heading-case` has low {row.low!r}, not sentence or title, "
                "so it was not checked."
            )
        elif feature == "we-per-paragraph-max" and _maximum(row) is None:
            warnings.append(
                f"style.md `we-per-paragraph-max` has high {row.high!r}, not a number, "
                "so it was not checked."
            )
        else:
            active[feature] = row
    return active, warnings


def _heading_findings(
    blocks: list[style_profile.Block], measures: style_profile.Measures, row: Row | None
) -> list[dict]:
    if row is None:
        return []
    return [
        _finding(
            "profile.HeadingCase",
            blocks[index],
            f"Heading is in {case} case; the example papers use {row.low} case.",
            row.repair,
            blocks[index].text,
        )
        for index, case in sorted(measures.case_by_block.items())
        if case in _CASES and case != row.low
    ]


def _we_findings(
    blocks: list[style_profile.Block], measures: style_profile.Measures, row: Row | None
) -> list[dict]:
    if row is None:
        return []
    limit = _maximum(row)
    return [
        _finding(
            "profile.WePerParagraph",
            blocks[index],
            f'"we" {count} times in one paragraph; the example papers\' most is {row.high}',
            row.repair,
            _snippet(blocks[index].text),
        )
        for index, count in sorted(measures.we_by_block.items())
        if count > limit
    ]


def _finding(rule: str, block: style_profile.Block, message: str, repair: str, match: str) -> dict:
    return {
        "rule": rule,
        "match": match,
        "line": block.line,
        "message": message,
        "severity": "warning",
        "count": 1,
        "repair": repair,
        "source": "profile",
    }
