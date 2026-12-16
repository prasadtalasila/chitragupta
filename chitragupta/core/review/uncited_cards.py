"""The Uncited cards a draft's webapp views show beside each sentence that
carries no citation: where it is, whether its block cites anything, and
whether a person accepted it.

Runs the aid in-process on the saved draft, so the cards are as current
as the file. `report` says whether the filed `uncited.json` is, since
`agenda --accept` resolves ids against that filed report, not this run.
"""

from pathlib import Path
from typing import Literal

from chitragupta.core import results, review
from chitragupta.core.draft import citation_gate
from chitragupta.core.envelope import Envelope
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.review import _sources_cards, _uncited_cards, _units, uncited_prose
from chitragupta.core.review._uncited_cards import UncitedCard, UncitedCardState

__all__ = [
    "UncitedCard",
    "UncitedCardState",
    "UncitedCardsPayload",
    "build_uncited_cards",
    "filed_genre",
]

ReportState = Literal["missing", "current", "stale"]


class UncitedCardsPayload(review.AidEnvelope, results.Noted):
    genre: str | None
    genre_source: str
    standing: str
    # Why there are no cards when the genre's prose is original by design.
    note: str | None
    report: ReportState
    # The draft text the cards' spans were read from, as the draft-text route's `expect` hashes it.
    fingerprint: str
    latex: bool
    cards: list[UncitedCard]
    # Whether the webapp is re-filing this draft's report: only it can know,
    # so the CLI prints false.
    refile_running: bool


def filed_genre(draft: Path) -> str | None:
    """The genre the filed report was read under when an author gave it with
    `--genre`, so a re-file never silently drops their override."""
    filed = _sources_cards.filed(draft, "uncited")
    if filed is None or filed.get("genre_source") != "--genre":
        return None
    genre = filed.get("genre")
    return genre if genre in _units.UNCITED_PROSE else None


def _report_state(draft: Path, filed: dict | None) -> ReportState:
    if filed is None:
        return "missing"
    path = review.report_path(draft, "uncited", "json")
    return "stale" if path.stat().st_mtime < draft.stat().st_mtime else "current"


def _note(standing: str, genre: str | None) -> str | None:
    if standing != uncited_prose.ORDINARY:
        return None
    return f"Uncited prose is ordinary in a {genre}: no cards."


INVOCATION = Invocation(
    "review uncited-cards", Positional("draft", kind="path"), Option("genre", "--genre")
)


@results.command(INVOCATION)
def build_uncited_cards(
    draft: Path, *, genre: str | None = None, envelope: Envelope
) -> UncitedCardsPayload:
    """Every uncited sentence's card, in the aid's order: bare blocks first."""
    draft = review.reviewable(draft)
    data = draft.read_bytes()
    text = data.decode("utf-8")
    standing, genre, source = uncited_prose.resolve(draft, genre or filed_genre(draft))
    report = uncited_prose.build_report(draft, standing, genre, source, text)
    return UncitedCardsPayload(
        **review.placed(envelope, review.envelope(draft, "uncited", envelope["command"])),
        genre=genre,
        genre_source=source,
        standing=standing,
        note=_note(standing, genre),
        report=_report_state(draft, _sources_cards.filed(draft, "uncited")),
        fingerprint=fingerprint([draft], {draft: data}),
        latex=citation_gate.is_latex(draft),
        refile_running=False,
        cards=_uncited_cards.cards(draft, uncited_prose.findings(report)),
    )
