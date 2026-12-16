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

from chitragupta.core import config, results, review
from chitragupta.core.draft import citation_gate
from chitragupta.core.envelope import Envelope
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.mtime import iso_at
from chitragupta.core.review import _sources_cards, _support_run, citation_provenance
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
    "build_sources",
    "check_ids",
]

ReportState = Literal["missing", "current", "stale"]


class SourcesPayload(review.AidEnvelope, results.Noted):
    provenance_report: ReportState
    support_report: ReportState
    changed_since_support: int
    # When the support report was filed, ISO 8601 UTC, and how long its run took.
    support_modified: str | None
    support_seconds: float | None
    # What Run support files: what is filed already, so no older render stays.
    support_formats: list[str]
    # The draft text the cards' spans were read from, as the draft-text route's `expect` hashes it.
    fingerprint: str
    citations: int
    cards: list[SourceCard]
    # Whether the webapp is running a provenance re-check or a support run of
    # this draft: only it can know, so the CLI prints false.
    recheck_running: bool
    support_running: bool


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


def _support_modified(draft: Path, state: ReportState) -> str | None:
    return None if state == "missing" else iso_at(review.report_path(draft, "support", "json"))


INVOCATION = Invocation("review sources", Positional("draft", kind="path"))


@results.command(INVOCATION)
def build_sources(draft: Path, *, envelope: Envelope) -> SourcesPayload:
    """Every citation's card, in line order. With no provenance report
    filed there are no cards and `provenance_report` says "missing", so an
    unchecked draft never reads as one citing nothing."""
    draft = review.reviewable(draft)
    data = draft.read_bytes()
    text = data.decode("utf-8")
    claims = citation_provenance.claims(text, latex=citation_gate.is_latex(draft))
    filed = _sources_cards.filed(draft, "provenance")
    found: list[SourceCard] = []
    if filed is not None:
        found, _ = _sources_cards.cards(
            draft, claims, filed.get("findings", []), config.REVIEW_CHECK_COUNT, text
        )
    changed, support = _support_state(draft, claims)
    return SourcesPayload(
        **review.placed(envelope, review.envelope(draft, "provenance", envelope["command"])),
        provenance_report=_provenance_state(draft, filed),
        support_report=support,
        changed_since_support=changed,
        support_modified=_support_modified(draft, support),
        support_seconds=_support_run.last_seconds(draft),
        support_formats=review.filed_formats(draft, "support"),
        fingerprint=fingerprint([draft], {draft: data}),
        recheck_running=False,
        support_running=False,
        citations=len(claims),
        cards=found,
    )
