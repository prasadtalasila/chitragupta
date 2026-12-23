"""The Source cards shown beside each cited sentence. Reads the filed `<stem>.provenance.json` and
`<stem>.support.json` and the agenda's acceptance record; never runs an aid. A card whose sentence
is not in the filed provenance report is `edited`, never shown with evidence computed for other
words.
"""

from pathlib import Path

from chitragupta.core import config, results, review
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.envelope import Envelope
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.mtime import iso_at
from chitragupta.core.review import _filed_reports, _sources_cards, _support_run
from chitragupta.core.review._cited_sentences import CitedSentence, cited_sentences
from chitragupta.core.review._citing import Citing, citing
from chitragupta.core.review._filed_reports import ReportState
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
    "CitedSentence",
    "SourcesPayload",
    "build_sources",
    "check_ids",
]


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
    # Each citing sentence once, in every state of the report.
    sentences: list[CitedSentence]
    # Whether the webapp is running a provenance re-check or a support run of
    # this draft: only it can know, so the CLI prints false.
    recheck_running: bool
    support_running: bool


def _ids(claims: list[Citing]) -> set[str]:
    return {_sources_cards.finding_id(each.citekey, each.claim) for each in claims}


def _support_state(draft: Path, claims: list[Citing]) -> tuple[int, ReportState]:
    """Independent of whether provenance has been filed."""
    support = _filed_reports.filed(draft, "support")
    if support is None:
        return 0, "missing"
    scored = _filed_reports.by_id(support.get("findings", []))
    changed = len(_ids(claims) - set(scored))
    return changed, "stale" if changed else "current"


def _support_modified(draft: Path, state: ReportState) -> str | None:
    return None if state == "missing" else iso_at(review.report_path(draft, "support", "json"))


INVOCATION = Invocation("review sources", Positional("draft", kind="path"))


@results.command(INVOCATION)
def build_sources(draft: Path, *, envelope: Envelope) -> SourcesPayload:
    """With no provenance report filed every citation is an "unchecked" card and `provenance_report`
    says "missing".
    """
    draft = review.reviewable(draft)
    data = draft.read_bytes()
    # Lines end as the re-check's `read_text` ends them, or a report could never read as current.
    text = _as_read_text(data)
    claims = citing(text, latex=citation_gate.is_latex(draft))
    filed = _filed_reports.filed(draft, "provenance")
    found, _ = _sources_cards.cards(
        draft,
        claims,
        None if filed is None else filed.get("findings") or [],
        config.REVIEW_CHECK_COUNT,
        text,
    )
    changed, support = _support_state(draft, claims)
    return SourcesPayload(
        **review.placed(envelope, review.envelope(draft, "provenance", envelope["command"])),
        provenance_report=_filed_reports.report_state(draft, "provenance", filed, _ids(claims)),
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
        sentences=cited_sentences(text, sorted(claims, key=lambda each: each.line), found),
    )
