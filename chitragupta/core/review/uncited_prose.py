"""Uncited-prose report: which sentences of a draft carry no citation at
all.

Not `citation_coverage.py`, which asks which surfaced *candidates* got
cited; this asks which *sentences* rest on nothing. Naively that flags
78-95% of a draft, so two things narrow it
(plans/c1-uncited-prose-report.md): structural exclusions owned by
`_claims.py`, and the genre's standing (`_units.UNCITED_PROSE`). A citing
enclosing block is deliberately not an exclusion, or a paragraph with one
citation and four unrelated assertions would pass; `block_cites` is
reported instead.

Surfaced, never repaired unattended: the fix for an uncited claim is
evidence, and rewording would make it look supported without being so.
A review aid, never a gate, no write lock; reads the draft and its sections (the agenda's identity).

Usage:
    python -m chitragupta.review uncited <draft.md>
    python -m chitragupta.review uncited <draft.md> --genre survey --write
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core import results, review
from chitragupta.core.draft import dossier
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.review import _claim_span, _claims, _uncited_cards, _uncited_render, _units
from chitragupta.core.review.agenda import _identity

ORDINARY = "ordinary"


class UncitedFinding(TypedDict):
    id: str
    section: str | None
    line: int
    sentence: str
    block_cites: bool
    span: _claim_span.ClaimSpan


class UncitedReport(review.AidEnvelope):
    genre: str | None
    genre_source: str
    standing: str
    sentences_total: int
    uncited: int
    bare: int
    findings: list[UncitedFinding]


class UncitedPayload(UncitedReport, results.Noted):
    written: dict[str, str]
    # Only with `--line`: that line's block's cards, never filed.
    cards: NotRequired[list[_uncited_cards.UncitedCard]]


@dataclass
class Report:
    draft: Path
    genre: str | None
    genre_source: str
    standing: str
    sentences: list[_claims.Sentence]
    text: str = ""

    @property
    def uncited(self) -> list[_claims.Sentence]:
        return [s for s in self.sentences if not s.cites]

    @property
    def bare(self) -> list[_claims.Sentence]:
        """Uncited sentences whose block cites nothing either: read first."""
        return [s for s in self.uncited if not s.block_cites]


def resolve(draft: Path, genre: str | None) -> tuple[str, str | None, str]:
    """The standing of uncited prose, the genre, and where it came from."""
    return _units.resolve_standing(draft, genre)


def build_report(
    draft: Path, standing: str, genre: str | None, genre_source: str, text: str | None = None
) -> Report:
    """`text`: the draft as already read, so a caller's spans and fingerprint
    are of the same words."""
    text = Path(draft).read_text(encoding="utf-8") if text is None else text
    return Report(Path(draft), genre, genre_source, standing, _claims.claim_sentences(text), text)


def finding_id(section: str | None, sentence: str) -> str:
    """The agenda's own item id, so a card and its agenda item are one."""
    return _identity.item_id("uncited", "uncited-claim", section, None, sentence)


def findings(report: Report) -> list[UncitedFinding]:
    """One object per uncited sentence -- none when the genre treats
    uncited prose as ordinary -- bare blocks first, then by line.
    """
    if report.standing == ORDINARY:
        return []
    sections = dossier.sections(report.text)
    found = []
    for s in report.uncited:
        section = _identity.section_anchor(sections, s.line)
        found.append(
            UncitedFinding(
                id=finding_id(section, s.text),
                section=section,
                line=s.line,
                sentence=s.text,
                block_cites=s.block_cites,
                span=s.span,
            )
        )
    return sorted(found, key=lambda f: (f["block_cites"], f["line"]))


def uncited_payload(report: Report, command: str) -> UncitedReport:
    """The findings as data: a serialisation, never a second computation."""
    payload = review.envelope(report.draft, "uncited", command)
    payload.update(
        {
            "genre": report.genre,
            "genre_source": report.genre_source,
            "standing": report.standing,
            "sentences_total": len(report.sentences),
            "uncited": len(report.uncited),
            "bare": len(report.bare),
            "findings": findings(report),
        }
    )
    return payload


INVOCATION = Invocation(
    "review uncited",
    Positional("draft", kind="path"),
    Option("genre", "--genre"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
    Option("line", "--line", kind="int", recorded=False),
)


@results.command(INVOCATION)
def build_uncited(
    draft: Path,
    *,
    genre: str | None = None,
    formats: Sequence[str] = review.FORMATS,
    write: bool = False,
    line: int | None = None,
    envelope: Envelope,
    notes: list[str],
) -> UncitedPayload:
    """`line`: also the cards of the block holding it, shown but never filed."""
    draft_path = review.reviewable(draft)
    report = build_report(draft_path, *resolve(draft_path, genre))
    found = findings(report)
    command = envelope["command"]
    payload = review.placed(envelope, uncited_payload(report, command))
    shown = dict(payload)
    if line is not None:
        shown["cards"] = _uncited_cards.line_cards(draft_path, report.text, found, line)
    review.show(shown)
    written = {}
    if write:
        markdown = _uncited_render.render_markdown(report, command, found)
        written = review.file_report(draft_path, "uncited", payload, markdown, formats, notes)
    return UncitedPayload(**shown, written=written)
