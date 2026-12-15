"""The Source cards a draft's webapp views and `review provenance --line`
show beside each cited sentence: the passage provenance matched, the
score support gave, and whether a person accepted the citation.

Reads the filed `<stem>.provenance.json` and `<stem>.support.json` and the
agenda's acceptance record; never runs an aid. A card whose sentence is
not in the filed provenance report is `edited`, never shown with evidence
computed for other words.
"""

from pathlib import Path
from typing import Literal

from chitragupta.core import config, review
from chitragupta.core.draft import citation_gate
from chitragupta.core.envelope import envelope
from chitragupta.core.review import _sources_cards, citation_provenance
from chitragupta.core.review._sources_cards import (
    SourceCard,
    SourcePassage,
    SourceState,
    SourceSupport,
    check_ids,
)

__all__ = [
    "SourceCard",
    "SourcePassage",
    "SourceState",
    "SourceSupport",
    "SourcesPayload",
    "check_ids",
    "sources_payload",
]

ReportState = Literal["missing", "current", "stale"]


class SourcesPayload(review.AidEnvelope):
    provenance_report: ReportState
    support_report: ReportState
    changed_since_support: int
    citations: int
    cards: list[SourceCard]


def _provenance_state(draft: Path, filed: dict | None) -> ReportState:
    if filed is None:
        return "missing"
    path = review.report_path(draft, "provenance", "json")
    return "stale" if path.stat().st_mtime < draft.stat().st_mtime else "current"


def _support_state(draft: Path, claims: list) -> tuple[int, ReportState]:
    """Sentences the filed support report has no finding for, and its
    state; independent of whether provenance has been filed."""
    support = _sources_cards.filed(draft, "support")
    if support is None:
        return 0, "missing"
    scored = _sources_cards.by_id(support.get("findings", []))
    ids = {_sources_cards.finding_id(citekey, claim) for _, citekey, claim in claims}
    changed = len(ids - set(scored))
    return changed, "stale" if changed else "current"


def sources_payload(draft: Path) -> SourcesPayload:
    """Every citation's card, in line order. With no provenance report
    filed there are no cards and `provenance_report` says "missing", so an
    unchecked draft never reads as one citing nothing."""
    text = draft.read_text(encoding="utf-8")
    claims = citation_provenance.claims(text, latex=citation_gate.is_latex(draft))
    filed = _sources_cards.filed(draft, "provenance")
    found: list[SourceCard] = []
    if filed is not None:
        found, _ = _sources_cards.cards(
            draft, claims, filed.get("findings", []), config.REVIEW_CHECK_COUNT
        )
    changed, support = _support_state(draft, claims)
    command = citation_provenance.INVOCATION.command({"draft": draft})
    return SourcesPayload(
        **review.placed(
            envelope("review provenance", command), review.envelope(draft, "provenance", command)
        ),
        provenance_report=_provenance_state(draft, filed),
        support_report=support,
        changed_since_support=changed,
        citations=len(claims),
        cards=found,
    )
