"""A change report written out: Markdown for a person, JSON for a reviser.

No timestamp of its own (only the baseline's date), so the same
comparison gives the same bytes. The header is shared with the redline.
"""

from dataclasses import asdict
from typing import TypedDict

from chitragupta.core.draft.draft_diff._compare import LOGGED_KINDS, ChangeReport
from chitragupta.core.draft.draft_diff._views import VersionView

_SEPARATOR = " · "

# U+2212, so "−1" reads as a count dropped, not a hyphenated word.
_MINUS = "−"


class Side(TypedDict):
    ref: str
    label: str
    date: str
    suffix: str


class SectionRow(TypedDict):
    title: str
    kind: str
    words_changed: int
    log: list[str]


class FigureRow(TypedDict):
    name: str
    kind: str
    forms: str
    side: str


class AddedKey(TypedDict):
    key: str
    section: str


class DroppedKey(TypedDict):
    key: str
    status: str


class DiffReport(TypedDict):
    header: str
    old: Side
    new: Side
    words_changed: int
    has_changes: bool
    unlogged: list[str]
    sections: list[SectionRow]
    citekeys_added: list[AddedKey]
    citekeys_dropped: list[DroppedKey]
    figures: list[FigureRow] | None
    log_entries: list[str]
    unmatched_log_sections: list[str]
    hand_edits: bool


def header(report: ChangeReport) -> str:
    """`Changes since <ref> · <label> · <date> — review copy`, empty parts left out."""
    old = report.old
    since = _SEPARATOR.join(part for part in (old.ref, old.label, old.date) if part)
    return f"Changes since {since} — review copy"


def _words(count: int) -> str:
    return f"{count} word{'' if count == 1 else 's'}"


def _figures_summary(figures: list[FigureRow] | None) -> str:
    if figures is None:
        return "figures unknown"
    counts = {kind: sum(f["kind"] == kind for f in figures) for kind in ("added", "removed")}
    redrawn = sum(f["kind"] == "redrawn" for f in figures)
    extra = "".join(f", {n} {kind}" for kind, n in counts.items() if n)
    return f"figures {redrawn} redrawn{extra}"


def _summary(report: DiffReport) -> str:
    # Counts are of the new draft's sections, so removed ones are counted
    # apart; a regenerated References section is named, never counted.
    kinds = [c["kind"] for c in report["sections"]]
    in_new = [kind for kind in kinds if kind not in ("removed", "regenerated")]
    touched = sum(kind != "unchanged" for kind in in_new)
    removed = kinds.count("removed")
    gone = f", {removed} removed" if removed else ""
    gone += ", references regenerated" if "regenerated" in kinds else ""
    parts = (
        f"{_words(report['words_changed'])} changed in {touched} of {len(in_new)} sections{gone}",
        f"citekeys +{len(report['citekeys_added'])} {_MINUS}{len(report['citekeys_dropped'])}",
        _figures_summary(report["figures"]),
    )
    # One part per line for markdownlint's 80 columns; soft breaks render
    # as one line.
    return (_SEPARATOR.rstrip() + "\n").join(parts)


def _revision_log(report: DiffReport) -> list[str]:
    lines = [f"- {entry}" for entry in report["log_entries"]] or ["No entries since the baseline."]
    if report["unmatched_log_sections"]:
        lines += ["", "Not matched to any heading: " + ", ".join(report["unmatched_log_sections"])]
    return lines


# The kind leads each row: a title such as "3. Results" at the start of a
# list item would open a nested numbered list.
def _section_row(change: SectionRow) -> list[str]:
    # A moved section's words are unchanged, so a count of 0 says nothing.
    words = f" ({_words(change['words_changed'])})" if change["words_changed"] else ""
    return [f"- {change['kind']}: {change['title']}{words}"] + [
        f"  - ↳ {log}" for log in change["log"]
    ]


def _sections(report: DiffReport) -> list[str]:
    rows = [
        line
        for change in report["sections"]
        if change["kind"] != "unchanged"
        for line in _section_row(change)
    ]
    unchanged = sum(c["kind"] == "unchanged" for c in report["sections"])
    if unchanged:
        rows += [*([""] if rows else []), f"{unchanged} unchanged"]
    return rows or ["No sections."]


def _citekeys(report: DiffReport) -> list[str]:
    lines = [f"- Added `{c['key']}` in {c['section']}" for c in report["citekeys_added"]]
    lines += [f"- Dropped `{c['key']}`: {c['status']}" for c in report["citekeys_dropped"]]
    return lines or ["No citekeys added or dropped."]


def _figure_row(change: FigureRow) -> str:
    if change["kind"] == "missing":
        return f"- `{change['name']}`: missing in {change['side']}"
    forms = f" ({change['forms']})" if change["forms"] else ""
    return f"- `{change['name']}`: {change['kind']}{forms}"


def _figures(report: DiffReport) -> list[str]:
    if report["figures"] is None:
        return ["Baseline figures unknown."]
    return [_figure_row(change) for change in report["figures"]] or ["No figures changed."]


def _unlogged(report: DiffReport) -> list[SectionRow]:
    return [c for c in report["sections"] if c["kind"] in LOGGED_KINDS and not c["log"]]


def markdown(report: DiffReport) -> str:
    """The Markdown report from its JSON document alone."""
    blocks = [[f"# {report['header']}"]]
    if not report["has_changes"]:
        blocks.append(["No changes."])
    else:
        blocks.append([_summary(report)])
        if report["hand_edits"]:
            # What is measured, not why: an agenda pass never stamps.
            blocks.append(["The draft differs from its last dossier stamp."])
        for title, body in (
            ("Revision log", _revision_log(report)),
            ("Sections", _sections(report)),
            ("Citekeys", _citekeys(report)),
            ("Figures", _figures(report)),
        ):
            blocks += [[f"## {title}"], body]
        if unlogged := _unlogged(report):
            blocks += [
                ["## Needs a log entry"],
                [f"- {c['kind']}: {c['title']}" for c in unlogged],
            ]
    return "\n\n".join("\n".join(block) for block in blocks) + "\n"


def to_markdown(report: ChangeReport) -> str:
    return markdown(to_json(report))


def _side(view: VersionView) -> Side:
    return {"ref": view.ref, "label": view.label, "date": view.date, "suffix": view.suffix}


def to_json(report: ChangeReport) -> DiffReport:
    """The report as plain JSON-ready values; neither side's text is included."""
    figures = None if report.figures is None else [asdict(f) for f in report.figures]
    return {
        "header": header(report),
        "old": _side(report.old),
        "new": _side(report.new),
        "words_changed": report.words_changed,
        "has_changes": report.has_changes,
        "unlogged": report.unlogged,
        "sections": [asdict(change) for change in report.sections],
        "citekeys_added": [{"key": k, "section": s} for k, s in report.citekeys_added],
        "citekeys_dropped": [{"key": k, "status": s} for k, s in report.citekeys_dropped],
        "figures": figures,
        "log_entries": list(report.log_entries),
        "unmatched_log_sections": list(report.unmatched_log_sections),
        "hand_edits": report.hand_edits,
    }
