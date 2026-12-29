"""Markdown and JSON for one `Agenda`, both read off the same computed item list, so the two forms
cannot disagree.
"""

from chitragupta.core import review
from chitragupta.core.draft.style_report import not_shown
from chitragupta.core.review.agenda._items import CLASSES
from chitragupta.core.review.agenda._payload import AcceptedRecord, AgendaItem, AgendaSources
from chitragupta.core.review.agenda._sources import AID_NAMES
from chitragupta.core.review.agenda._passages import (
    _passage_lines,
    _verbatim_finding,
)
from chitragupta.core.review.agenda._stale import stale_dicts, stale_lines

# Derived from `AID_NAMES`, so `_source_notes` can never hit a missing key.
_SOURCE_LABELS = {aid: review.AIDS[aid] for aid in AID_NAMES}

# Read for the header, but neither yields items.
_NO_CLASS_AIDS = ("synthesis", "figure")

# Quotation's nothing-checked universes (#838), so a header over zero `misquoted` items says
# whether any quote was looked at. Pinned against `quotation.UNIVERSES`.
_QUOTATION_UNIVERSE_NOTES = {"no-dossier": "no dossier", "no-quotes": "no quote the draft cites"}


def _unavailable(source) -> str:
    # An aid that raised during the refresh (#893) did run: not "not run", and with no earlier
    # findings to call stale.
    if source.refresh_error:
        unreadable = f" (and the earlier report is unreadable: {source.reason})"
        raised = f"**not refreshed** -- raised: {source.refresh_error}"
        return raised + (unreadable if source.reason else "")
    return f"not run -- {source.reason}" if source.reason else "not run"


def _aid_note(aid: str, label: str, source) -> str:
    if not source.available:
        return f"- {label}: {_unavailable(source)}"
    state = "read, no item class defined" if aid in _NO_CLASS_AIDS else "read"
    data = source.data or {}
    if universe := _QUOTATION_UNIVERSE_NOTES.get(data.get("universe")):
        if data.get("prose_universe") == "checked":
            state += f", only prose quotations checked -- {universe}"
        else:
            state += f", nothing checked -- {universe}"
    if source.stale:
        state += ", **stale** (older than the draft)"
    if source.refreshed is False:
        raised = f"raised: {source.refresh_error}; " if source.refresh_error else ""
        state += f", **not refreshed** ({raised}an earlier run's findings; not counted)"
    return f"- {label}: {state}"


def _style_note(style) -> str:
    # A broken exceptions or preferences file reads as not run, not as absent Vale (#1187).
    if style.reason:
        return f"- Prose (style_check): not run -- {style.reason}"
    state = "**partial** -- vale not on PATH" if style.partial else "read"
    hidden = not_shown(style.silenced)
    return f"- Prose (style_check): {state}{f', {hidden}' if hidden else ''}"


def _source_notes(agenda) -> list[str]:
    notes = [
        _aid_note(aid, label, agenda.sources.aids[aid]) for aid, label in _SOURCE_LABELS.items()
    ]
    notes.append(_style_note(agenda.sources.style))

    drift = agenda.sources.drift
    if not drift.available:
        notes.append("- Dossier drift: not available -- no dossier for this draft")
    elif not drift.corpus_available:
        notes.append("- Dossier drift: read, but the corpus ledger is unavailable")
    else:
        notes.append("- Dossier drift: read")

    # Named even when absent: a source missing from the header reads as one that found nothing.
    recorded = agenda.sources.recorded
    notes.append(
        "- Recorded-but-uncited citekeys: read"
        if recorded.available
        else "- Recorded-but-uncited citekeys: not available -- no dossier for this draft"
    )
    notes.append(_accepted_note(agenda.sources.accepted))
    return notes


def _accepted_note(accepted) -> str:
    """An unreadable record is named, saying the worklist below is the full one."""
    if accepted.reason:
        return (
            f"- Accepted items: **unreadable** -- {accepted.reason}. "
            "Nothing is suppressed, so every accepted item is listed below again"
        )
    if not accepted.available:
        return "- Accepted items: none recorded for this draft"
    return f"- Accepted items: read, {len(accepted.records)} recorded"


def _accepted_lines(agenda) -> list[str]:
    """Rows matching nothing (the span changed) are shown, or an acceptance would look permanent."""
    records = agenda.sources.accepted.records
    if not records:
        return []
    suppressed = {item.id for item in agenda.suppressed}
    lines = [
        "## Accepted",
        "",
        "Considered and accepted by a person, and therefore kept off the",
        "worklist below while each finding's identity is unchanged. An edit to",
        "an accepted span raises a new id, which no record matches, so the item",
        "returns by itself -- there is no reopen command because none is needed.",
        "",
    ]
    for record in records:
        state = "suppressed" if record["id"] in suppressed else "not raised by this run"
        lines.append(
            f"- `{record['id']}` [{record.get('class')}, {state}]: {record.get('summary')}"
        )
    lines.append("")
    return lines


def _summary_lines(agenda) -> list[str]:
    counts: dict[str, int] = {}
    for item in agenda.items:
        counts[item.cls] = counts.get(item.cls, 0) + 1
    lines = ["## Summary", ""]
    for cls in CLASSES:
        if counts.get(cls):
            lines.append(f"- {counts[cls]} {cls}")
    lines.append("")
    return lines


def _findings_lines(agenda) -> list[str]:
    """The blank line before each later heading is load-bearing: directly under a bullet, `###` is
    lazy continuation, and the heading vanishes into the item above it.
    """
    lines = ["## Findings", ""]
    current = None
    for item in agenda.items:
        if item.cls != current:
            if current is not None:
                lines.append("")
            lines += [f"### {item.cls}", ""]
            current = item.cls
        marker = "unattended" if item.unattended else "surfaced"
        section = f" ({item.section})" if item.section else ""
        lines.append(f"- `{item.id}` [{marker}]{section}: {item.summary}")
        lines += _passage_lines(agenda, item)
    lines.append("")
    return lines


def render_markdown(agenda, command: str) -> str:
    lines = review.header(agenda.draft, "agenda", command)
    lines += [
        "## How to read this",
        "",
        "This is a **review aid, not a gate**: every item below is evidence",
        "for a human judgement, ranked by class and then severity, never a",
        "verdict. `unattended` items are ones the `agenda-reviser` skill may",
        "act on without asking first; every other item is surfaced for a",
        "person to decide.",
        "",
        "## Sources",
        "",
    ]
    lines += _source_notes(agenda)
    lines.append("")
    # Refusals sit above the worklist: a run whose every item was refused must still say so.
    lines += stale_lines(agenda.stale)
    lines += _accepted_lines(agenda)

    if not agenda.items:
        lines += ["No items -- nothing for this worklist to report.", ""]
        return "\n".join(lines)

    lines += _summary_lines(agenda)
    lines += _findings_lines(agenda)
    return "\n".join(lines)


def _item_dict(agenda, item) -> AgendaItem:
    """The locator keys are `None` where a class has no locator, so every item has one key set."""
    finding = (
        _verbatim_finding(agenda, item.detail.get("verbatim_id"))
        if item.cls == "verbatim-run"
        else None
    ) or {}
    return {
        "id": item.id,
        "class": item.cls,
        "section": item.section,
        "citekey": item.citekey,
        "line": item.line,
        "page": finding.get("page"),
        "end_page": finding.get("end_page"),
        "paragraph": finding.get("paragraph"),
        "end_paragraph": finding.get("end_paragraph"),
        "unattended": item.unattended,
        "summary": item.summary,
        "detail": item.detail,
    }


def _sources_dict(agenda) -> AgendaSources:
    return {
        "aids": {aid: source.flags() for aid, source in agenda.sources.aids.items()},
        "style": {
            "available": agenda.sources.style.available,
            "partial": agenda.sources.style.partial,
            "silenced": agenda.sources.style.silenced,
        },
        "drift": {
            "available": agenda.sources.drift.available,
            "corpus_available": agenda.sources.drift.corpus_available,
        },
        "accepted": {
            "available": agenda.sources.accepted.available,
            "count": len(agenda.sources.accepted.records),
        },
    }


def _accepted_dicts(agenda) -> list[AcceptedRecord]:
    """`suppressed` is computed per run, never stored."""
    suppressed = {item.id for item in agenda.suppressed}
    return [
        {**record, "suppressed": record["id"] in suppressed}
        for record in agenda.sources.accepted.records
    ]


def agenda_payload(agenda, command: str) -> dict:
    """Carries `pass_bound` and `objective_class_count` because a `SKILL.md` can import neither and
    must not write the literal into its prose.
    """
    # A top-level import is a cycle: the package imports this module. The parameter shadows the
    # package name, hence the alias.
    from chitragupta.core.review import agenda as agenda_module

    payload = review.envelope(agenda.draft, "agenda", command)
    payload.update(
        {
            "view": "report",
            "sources": _sources_dict(agenda),
            "pass_bound": agenda_module.PASS_BOUND,
            "objective_class_count": agenda.objective_class_count,
            "items": [_item_dict(agenda, item) for item in agenda.items],
            # Not `stale`, which already means an aid report older than the draft
            # (`sources.aids.<aid>.stale`).
            "stale_spans": stale_dicts(agenda.stale),
            "accepted": _accepted_dicts(agenda),
        }
    )
    return payload
