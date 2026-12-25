"""The Verbatim cards shown beside each copied or restated passage. Runs the scan's two quick tiers
on the saved draft and joins the filed report's restatements whose words are still there; never the
embedding tier. Nothing is filed, so `recheck`'s "before" stays the author's.
"""

import io
from pathlib import Path
from typing import TypedDict

from chitragupta.core import events, overlap_index, results, review
from chitragupta.core.draft import citation_gate
from chitragupta.core.envelope import Envelope
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _filed_reports, _verbatim_cards, _verbatim_run
from chitragupta.core.review._verbatim_cards import VerbatimCard
from chitragupta.core.review.verbatim_check import _lexical
from chitragupta.core.review.verbatim_check._scan import TierNotRun, published
from chitragupta.core.review.verbatim_check._scan_notes import _not_run_lines

__all__ = ["Restatements", "VerbatimCard", "VerbatimCardsPayload", "build_verbatim_cards"]

NEVER_RUN: TierNotRun = {
    "tier": "embedding",
    "reason": (
        "the restatement tier has not been run for this draft -- run "
        "`review verbatim scan <draft> --write`"
    ),
    "partial": False,
}


class Restatements(TypedDict):
    # None unless the filed report's restatements come from a timed run.
    run_at: str | None
    seconds: float | None
    # Restatements of that run whose words are no longer in the draft, those
    # a lexical re-file has since dropped from the report included.
    changed: int
    not_run: list[TierNotRun]


class VerbatimCardsPayload(review.AidEnvelope, results.Noted):
    # Why there are no cards when the draft is copied text by design.
    note: str | None
    # The draft text the cards' spans were read from, as the draft-text route's `expect` hashes it.
    fingerprint: str
    latex: bool
    # What a full run must file again, so no older render is left behind.
    formats: list[str]
    restatements: Restatements
    # Whether the webapp is running a full scan of this draft: only it can
    # know, so the CLI prints false.
    scan_running: bool
    cards: list[VerbatimCard]


def _built(draft: Path, text: str, filed: dict | None) -> tuple[list[VerbatimCard], int]:
    """At the filed report's floor and never its limit. The count is how many of the last full run's
    restatements no longer match the draft.
    """
    min_run = _lexical.filed_int(filed, "min_run", overlap_index.DEFAULT_N)
    try:
        scanned = _lexical.scan(draft, min_run, _lexical.filed_int(filed, "gap", 1), text)
    except ValueError as exc:
        raise UsageRefused(str(exc)) from exc
    for line in _not_run_lines(scanned.not_run):
        events.note(line)
    before = (filed or {}).get("findings")
    kept, changed = _lexical.kept_embedding(before if isinstance(before, list) else [], scanned)
    kept, _ = _lexical.not_allowlisted(kept, scanned)
    findings = [published(finding) for finding in scanned.findings + kept]
    changed += _lexical.filed_changed(filed)
    return _verbatim_cards.cards(draft, scanned, findings, filed), changed


def _restatements(draft: Path, filed: dict | None, changed: int) -> Restatements:
    # The "earlier run" entry a lexical re-file adds is left out: `run_at` dates that run and
    # `changed` counts what its entry says was dropped.
    not_run = [NEVER_RUN]
    if filed is not None:
        not_run = [e for e in _lexical.filed_not_run(filed) if not e.get("earlier")]
    run_at, seconds = _verbatim_run.last(draft)
    ran = all(entry["partial"] for entry in not_run)
    return Restatements(
        run_at=run_at if ran else None, seconds=seconds, changed=changed, not_run=not_run
    )


@results.command(Invocation("review verbatim-cards", Positional("draft", kind="path"), slow=True))
def build_verbatim_cards(draft: Path, *, envelope: Envelope) -> VerbatimCardsPayload:
    """In draft order."""
    draft = review.reviewable(draft)
    data = draft.read_bytes()
    # Newlines as the scan reads them, or a wrapped restatement filed from a
    # CRLF draft would never be found in it again.
    text = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8").read()
    filed = _filed_reports.filed(draft, "verbatim")
    note = _verbatim_cards.standing_note(draft)
    cards, changed = ([], 0) if note else _built(draft, text, filed)
    return VerbatimCardsPayload(
        **review.placed(envelope, review.envelope(draft, "verbatim", envelope["command"])),
        note=note,
        fingerprint=fingerprint([draft], {draft: data}),
        latex=citation_gate.is_latex(draft),
        formats=review.filed_formats(draft, "verbatim"),
        restatements=_restatements(draft, filed, changed),
        scan_running=False,
        cards=cards,
    )
