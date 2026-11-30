"""`figure check`'s `--json` payload, serialised from what `_check.py` found,
and its text report, rendered from that payload so the two never differ.

One line per finding, `<rule-id> <target> <measurement>`, as an agent quotes it
in a `% cg-allow:` line; a target with a space is double-quoted (#1058).
Non-findings sit under their own headings and never change "No findings". The
emptiness proportion keeps `review figure`'s label: R3 keeps a continuous score
out of anything something could drive to zero.
"""

from typing import TypedDict

from chitragupta.core.figure._allow import Allow
from chitragupta.core.figure._check import FIGURE, CheckResult
from chitragupta.core.figure._rules import RULES, Finding
from chitragupta.core.page import Page
from chitragupta.core.review.figure_layout import EMPTINESS_LABEL

FindingEntry = TypedDict(
    "FindingEntry",
    {"rule": str, "class": str, "scope": str, "target": str, "measurement": str},
)


class AllowEntry(TypedDict):
    rule: str
    target: str
    reason: str
    line: int


class AllowedEntry(AllowEntry):
    measurement: str


class SetAsideEntry(AllowEntry):
    why: str


class MalformedEntry(TypedDict):
    line: int
    text: str
    problem: str


class NotMeasuredEntry(TypedDict):
    rule: str
    why: str


class Diagnostics(TypedDict):
    edges: list[list[str]]
    empty_fraction: float | None
    empty_fraction_note: str
    names_unmeasured: list[str]
    lines_not_between_nodes: int | None


class CheckReport(TypedDict):
    figure: str
    width_pt: float
    layout: str | None
    findings: list[FindingEntry]
    advisory: list[FindingEntry]
    allowed: list[AllowedEntry]
    stale: list[SetAsideEntry]
    unchecked: list[SetAsideEntry]
    malformed: list[MalformedEntry]
    not_measured: list[NotMeasuredEntry]
    diagnostics: Diagnostics


class CheckedPage(TypedDict):
    name: str
    text_width_pt: float
    text_height_pt: float
    why: str


def format_text(result: CheckResult) -> str:
    return report_text(payload(result))


def report_text(report: CheckReport) -> str:
    lines = [report["figure"]]
    lines += [_row(f["rule"], _quoted(f["target"]), f["measurement"]) for f in report["findings"]]
    lines += _section(
        "advisory (read; never resolved, allowed or capped)",
        [_row(f["rule"], f["target"], f["measurement"]) for f in report["advisory"]],
    )
    lines += _section("allowed", _allow_rows(report["allowed"], "measurement"))
    lines += _section("stale allows", _allow_rows(report["stale"], "why"))
    lines += _section("unchecked allows", _allow_rows(report["unchecked"], "why"))
    lines += _section(
        "malformed allows",
        [f"  line {bad['line']}: {bad['text']}  ({bad['problem']})" for bad in report["malformed"]],
    )
    lines += _section(
        "not measured", [f"  {row['rule']}: {row['why']}" for row in report["not_measured"]]
    )
    lines += _section("diagnostics (not findings)", _diagnostics(report["diagnostics"]))
    if not report["findings"]:
        lines.append("No findings. This is not a verdict on the figure.")
    found = len(report["findings"])
    lines.append(
        f"figure check: {found} finding{'' if found == 1 else 's'}, "
        f"{len(report['allowed'])} allowed, {len(report['stale'])} stale, "
        f"{len(report['unchecked'])} unchecked, {len(report['malformed'])} malformed"
    )
    return "\n".join(lines)


def _row(rule: str, target: str, text: str) -> str:
    # 21 is the longest rule id, `loads-library-by-hand`.
    return f"  {rule:<21} {target:<10} {text}"


def _allow_rows(entries: list, said: str) -> list[str]:
    """One row per allow: what it set aside, or why it is stale or
    unchecked, then its own reason."""
    return [
        _row(
            entry["rule"],
            _quoted(entry["target"]) or FIGURE,
            f"{entry[said]} -- {entry['reason']} (line {entry['line']})",
        )
        for entry in entries
    ]


def _quoted(target: str) -> str:
    """`target` double-quoted when it has a space, unless its rule already
    quoted it (w4's label text)."""
    return f'"{target}"' if " " in target and not target.startswith('"') else target


def _section(heading: str, rows: list[str]) -> list[str]:
    return [heading, *rows] if rows else []


def _diagnostics(found: Diagnostics) -> list[str]:
    rows = []
    if found["edges"]:
        drawn = ", ".join(f"{one} -> {other}" for one, other in found["edges"])
        rows.append(f"  edges (confirm against the prose): {drawn}")
    if found["names_unmeasured"]:
        rows.append(f"  declared but not measured: {', '.join(found['names_unmeasured'])}")
    if found["lines_not_between_nodes"]:
        rows.append(
            "  lines not between two nodes, not checked by c1 to c7: "
            f"{found['lines_not_between_nodes']}"
        )
    if found["empty_fraction"] is not None:
        rows.append(
            f"  {found['empty_fraction'] * 100:.0f}% of the figure's box is empty "
            f"({found['empty_fraction_note']})"
        )
    return rows


def payload(result: CheckResult) -> CheckReport:
    figure = result.figure
    return {
        "figure": str(result.path),
        "width_pt": result.width_pt,
        "layout": result.layout or None,
        "findings": [_finding(f) for f in result.findings],
        "advisory": [_finding(f) for f in result.advisory],
        "allowed": [
            {**_allow(allow), "measurement": measured} for allow, measured in result.allowed
        ],
        "stale": [{**_allow(allow), "why": why} for allow, why in result.stale],
        "unchecked": [{**_allow(allow), "why": why} for allow, why in result.unchecked],
        "malformed": [
            {"line": bad.line, "text": bad.text, "problem": bad.problem} for bad in result.malformed
        ],
        "not_measured": [{"rule": rule, "why": why} for rule, why in result.not_measured],
        "diagnostics": {
            "edges": [list(edge) for edge in figure.edges],
            "empty_fraction": figure.empty_fraction,
            "empty_fraction_note": EMPTINESS_LABEL,
            "names_unmeasured": figure.unmeasured,
            "lines_not_between_nodes": result.loose_lines,
        },
    }


def _finding(finding: Finding) -> FindingEntry:
    return {
        "rule": finding.rule,
        "class": RULES[finding.rule].cls,
        "scope": RULES[finding.rule].scope,
        "target": finding.target,
        "measurement": finding.measurement,
    }


def _allow(allow: Allow) -> AllowEntry:
    return {"rule": allow.rule, "target": allow.target, "reason": allow.reason, "line": allow.line}


def page_entry(on: Page, why: str) -> CheckedPage:
    """The page a figure was checked against, and why that page (#1140)."""
    return {
        "name": on.name,
        "text_width_pt": on.text_width_pt,
        "text_height_pt": on.text_height_pt,
        "why": why,
    }


def page_row(entry: CheckedPage) -> str:
    size = f"{entry['text_width_pt']:.1f}pt x {entry['text_height_pt']:.1f}pt"
    return f"page     {entry['name']} ({size}), {entry['why']}"
