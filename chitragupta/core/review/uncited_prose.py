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
A review aid, never a gate, no write lock; reads only the draft.

Usage:
    python -m chitragupta.review uncited <draft.md>
    python -m chitragupta.review uncited <draft.md> --genre survey --write
"""

import hashlib
import shlex
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.review import _claims, _uncited_render, _units

ORDINARY = "ordinary"


class UncitedFinding(TypedDict):
    id: str
    line: int
    sentence: str
    block_cites: bool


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


@dataclass
class Report:
    draft: Path
    genre: str | None
    genre_source: str
    standing: str
    sentences: list[_claims.Sentence]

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


def build_report(draft: Path, standing: str, genre: str | None, genre_source: str) -> Report:
    text = Path(draft).read_text(encoding="utf-8")
    return Report(Path(draft), genre, genre_source, standing, _claims.claim_sentences(text))


def finding_id(sentence: str) -> str:
    """A finding's name, stable across runs and position-free.

    Keyed on the sentence alone: unrelated edits rename nothing, citing it
    removes the finding (R2), and a citation elsewhere in the block only
    flips `block_cites`.
    """
    return hashlib.sha256(sentence.encode()).hexdigest()[:12]


def findings(report: Report) -> list[UncitedFinding]:
    """One object per uncited sentence -- none when the genre treats
    uncited prose as ordinary -- bare blocks first, then by line.
    """
    if report.standing == ORDINARY:
        return []
    found = [
        UncitedFinding(
            id=finding_id(s.text), line=s.line, sentence=s.text, block_cites=s.block_cites
        )
        for s in report.uncited
    ]
    return sorted(found, key=lambda f: (f["block_cites"], f["line"]))


def _command(draft: Path, genre: str | None, as_json: bool, write: bool) -> str:
    """The invocation recorded in the Markdown header and JSON envelope;
    `--genre` included, since an override chose the standing."""
    parts = ["python", "-m", "chitragupta.review", "uncited", str(draft)]
    if genre:
        parts += ["--genre", genre]
    if as_json:
        parts += ["--json"]
    if write:
        parts += ["--write"]
    return shlex.join(parts)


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


# `record_json` and `write` are recorded in `command` until #1275 makes it canonical.
@results.command(
    "review uncited",
    lambda a: _command(Path(a["draft"]), a["genre"], a["record_json"], a["write"]),
)
def build_uncited(
    draft: Path,
    *,
    genre: str | None = None,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> UncitedPayload:
    draft_path = review.reviewable(draft)
    report = build_report(draft_path, *resolve(draft_path, genre))
    found = findings(report)
    command = envelope["command"]
    payload = review.placed(envelope, uncited_payload(report, command))
    written = review.show_then_file(
        draft_path,
        "uncited",
        payload,
        lambda: _uncited_render.render_markdown(report, command, found),
        formats,
        filing=write,
        notes=notes,
    )
    return UncitedPayload(**payload, written=written)
