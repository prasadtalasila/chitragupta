"""`dossier points`: a skeleton's points, and what the author changed since it was written."""

from dataclasses import asdict
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import results
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier_files import dossier_dir, draft_relpath
from chitragupta.core.draft.scope_md import recorded_genre
from chitragupta.core.draft.dossier._citekeys import evidence_blocks
from chitragupta.core.draft.dossier._heading_mismatch import HeadingMismatch, heading_mismatches
from chitragupta.core.draft.dossier._points import Entry, Parsed, parse
from chitragupta.core.draft.dossier._points_compare import Comparison, Pair, compare
from chitragupta.core.draft.dossier._points_markers import Kind
from chitragupta.core.draft.dossier._points_objectives import (
    ObjectiveEntry,
    objectives,
    unserved,
)
from chitragupta.core.draft.dossier._points_picks import UnusedPick, unused_picks
from chitragupta.core.draft.dossier._points_settled import answers, read_settled, record
from chitragupta.core.draft.dossier._stage import (
    Stage,
    authors_version,
    newest_skeleton,
    stage_of,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import Conflict, NotFound


class PointEntry(TypedDict):
    kind: Kind
    text: str
    support: str
    citekeys: list[str]
    uncited: bool
    section: str
    line: int
    last: int


class PointPair(TypedDict):
    was: PointEntry
    now: PointEntry


class UncertainPair(PointPair):
    id: str


class UnparsedEntry(TypedDict):
    line: int
    text: str


Fault = Literal["no_source", "uncited_in_survey", "no_evidence"]


class UnsupportedEntry(TypedDict):
    entry: PointEntry
    fault: Fault
    missing: list[str]


class PointsReport(TypedDict):
    """The seven lists of the comparison are empty until there is a `baseline`. `read_from` names
    the snapshot of the author's version once the draft holds prose, and `approved` when it was
    taken; both are None before.
    """

    draft: str
    genre: str | None
    stage: Stage | None
    baseline: str | None
    read_from: str | None
    approved: str | None
    entries: list[PointEntry]
    unparsed: list[UnparsedEntry]
    kept: list[PointPair]
    moved: list[PointPair]
    cut: list[PointEntry]
    new: list[PointEntry]
    uncertain: list[UncertainPair]
    support_changed: list[PointPair]
    unsupported: list[UnsupportedEntry]
    objectives_unserved: list[ObjectiveEntry]
    prunable: list[str]
    heading_mismatches: list[HeadingMismatch]
    unused_picks: list[UnusedPick]


class DossierPointsPayload(Envelope, PointsReport, results.Noted):
    pass


POINTS = Invocation(
    "draft dossier points",
    Positional("draft", kind="path"),
    Option("settle", "--settle", kind="pairs"),
)


def _entry(entry: Entry) -> PointEntry:
    return PointEntry(**asdict(entry) | {"citekeys": list(entry.citekeys)})


def _pairs(pairs: tuple[Pair, ...]) -> list[PointPair]:
    return [PointPair(was=_entry(pair.was), now=_entry(pair.now)) for pair in pairs]


def _fault(entry: Entry, genre: str | None, blocks: set[str]) -> tuple[Fault | None, list[str]]:
    missing = [key for key in entry.citekeys if key not in blocks]
    if missing:
        return "no_evidence", missing
    if entry.kind != "point":
        return None, []
    if entry.uncited and genre == "survey":
        return "uncited_in_survey", []
    return (None if entry.citekeys or entry.uncited else "no_source"), []


def unsupported(parsed: Parsed, genre: str | None, blocks: set[str]) -> list[UnsupportedEntry]:
    """A point's citations and their `evidence.md` blocks alone decide: `outline.md` is never
    consulted, so deleting a claim or a pick never affects a point.
    """
    found = []
    for entry in parsed.entries:
        fault, missing = _fault(entry, genre, blocks)
        if fault:
            found.append(UnsupportedEntry(entry=_entry(entry), fault=fault, missing=missing))
    return found


def _prunable(old: Parsed, cited: set[str], blocks: set[str]) -> list[str]:
    before = {key for entry in old.entries for key in entry.citekeys}
    return sorted((before - cited) & blocks)


def points_report(draft: Path) -> PointsReport:
    dossier = dossier_dir(draft)
    stage, genre = stage_of(dossier), recorded_genre(dossier)
    baseline = newest_skeleton(draft)
    edited = authors_version(draft)
    if stage in ("draft", "revised") and edited is None:
        # Prose the author wrote in place of the points: none of them was cut.
        baseline = None
    source = edited.source if edited else draft
    text = source.read_text(encoding="utf-8")
    parsed, blocks = parse(source, text), set(evidence_blocks(dossier))
    old, changes = Parsed(), Comparison()
    if baseline:
        old = parse(baseline.source, baseline.source.read_text(encoding="utf-8"))
        changes = compare(old, parsed, read_settled(dossier))
    cited = {key for _, key in citation_gate.extract_citekeys_for(source, text)}
    return PointsReport(
        draft=draft_relpath(draft),
        genre=genre,
        stage=stage,
        baseline=baseline.path.name if baseline else None,
        read_from=edited.path.name if edited else None,
        approved=edited.taken_at if edited else None,
        entries=[_entry(entry) for entry in parsed.entries],
        unparsed=[UnparsedEntry(line=line, text=words) for line, words in parsed.unparsed],
        kept=_pairs(changes.kept),
        moved=_pairs(changes.moved),
        cut=[_entry(entry) for entry in changes.cut],
        new=[_entry(entry) for entry in changes.new],
        uncertain=[
            UncertainPair(id=q.id, was=_entry(q.was), now=_entry(q.now)) for q in changes.uncertain
        ],
        support_changed=_pairs(changes.support_changed),
        unsupported=unsupported(parsed, genre, blocks),
        objectives_unserved=(
            unserved(objectives(source, text), parsed) if genre == "textbook-chapter" else []
        ),
        prunable=_prunable(old, cited, blocks),
        heading_mismatches=heading_mismatches(draft),
        unused_picks=unused_picks(dossier, parsed),
    )


def _asked(draft: Path) -> set[str]:
    """Every question, answered or not, so an answer can be changed."""
    baseline = newest_skeleton(draft)
    if baseline is None:
        return set()
    old, new = (parse(at, at.read_text(encoding="utf-8")) for at in (baseline.source, draft))
    return {question.id for question in compare(old, new, {}).uncertain}


@results.command(POINTS)
def build_dossier_points(draft: str, settle: list[str] | None = None) -> DossierPointsPayload:
    """`settle` alternates an id and its answer."""
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    if settle:
        given = answers(settle)
        stage = stage_of(dossier_dir(path))
        if stage != "skeleton":
            raise Conflict(
                f"{draft_relpath(path)} is at {stage or 'no stage'}: answers are taken only while "
                "it is a skeleton. Nothing was settled."
            )
        record(dossier_dir(path), given, _asked(path))
    return DossierPointsPayload(**points_report(path))
