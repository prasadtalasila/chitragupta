"""`unit contract`, `accept` and `status`: each builds its payload here; `cli/draft/unit.py` prints
it.
"""

from collections.abc import Iterable, Iterator, Mapping
from itertools import count
from pathlib import Path
from typing import Any, Literal, TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import events, results
from chitragupta.core._atomic_write import write_authored
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate, spec
from chitragupta.core.draft.citation_gate import CHECKED, GateChecked, GateFile
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.scope_md import recorded_draft_digest
from chitragupta.core.draft.dossier._stage import UNWRITTEN, stage_of_draft
from chitragupta.core.draft.spec._matter import APPENDICES, BACK, FRONT
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.draft.unit import (
    UNITS_DIRNAME,
    UnitError,
    acceptance_units,
    changed_part,
    chapter_of,
    contract,
    draft_path,
    input_digest,
    misalignment,
    outline,
    record_path,
    record_text,
    state,
)
from chitragupta.core.ledger_citable import STALE, citability


class UnitContractPayload(Envelope, results.Noted):
    unit: str
    kind: str
    title: str
    ancestors: list[str]
    ancestor_titles: list[str]
    brief: str
    sources: list[str]
    registries: list[str]
    draft: str
    signed_off: bool
    input_digest: str


class UnitAcceptPayload(Envelope, results.Noted):
    unit: str
    input_digest: str
    path: str
    gate: GateFile


class UnitRow(TypedDict):
    id: str
    state: str
    fingerprint: str
    title: str
    chapter: str
    draft: str


ChapterState = Literal["accepted", "stale", "unwritten", "drafted"]


class ChapterRow(TypedDict):
    id: str
    title: str
    state: ChapterState
    units: list[str]
    part: str
    part_title: str
    # As the book numbers it: "1", "A", or "" for front and back matter.
    number: str


class UnitStatusPayload(Envelope, results.Noted):
    units: list[UnitRow]
    accepted: int
    orphaned: list[str]
    chapters: list[ChapterRow]


CONTRACT = Invocation(
    "draft unit contract",
    Positional("book", kind="path"),
    Positional("unit"),
    Option("sources", "--source", kind="append"),
)

ACCEPT = Invocation(
    "draft unit accept",
    Positional("book", kind="path"),
    Positional("unit"),
    Option("sources", "--source", kind="append"),
)

STATUS = Invocation("draft unit status", Positional("book", kind="path"))


@results.command(CONTRACT)
def build_unit_contract(book: str, unit: str, *, sources: list[str]) -> UnitContractPayload:
    built = contract(book, unit, sources)
    return UnitContractPayload(**built, input_digest=input_digest(built))


def _refuse_before_the_ledger(book: str, unit: str, built: dict, draft: Path) -> None:
    """So an unsigned book refuses with that reason even where no ledger has been built."""
    if not built["signed_off"]:
        part = changed_part(book, unit)
        if part:
            raise UnitError(
                f"{book}'s outline is not signed off for {unit}: its part `{part}` changed "
                "after the outline was signed. A re-sign clears it: "
                f"`{prog_for('draft')} spec sign {book}`."
            )
        raise UnitError(
            f"{book}'s outline is not signed off, so there is nothing to "
            f"accept a unit against. `{prog_for('draft')} spec sign {book}`."
        )
    drifted = misalignment(book, chapter_of(built))
    if drifted:
        raise UnitError(
            f"{unit}'s chapter no longer matches the outline it was approved "
            f"against ({drifted}). `{prog_for('draft')} spec align {book}` "
            "lists what moved."
        )
    if not draft.is_file():
        raise UnitError(
            f"no draft at {draft}. Generate the unit from its contract before accepting it."
        )
    stage = stage_of_draft(draft)
    if stage in UNWRITTEN:
        raise UnitError(
            f"{draft} is at {stage}: its full draft is not written yet, so it cannot be accepted."
        )


def _refuse_unknown_sources(built: dict, known: "set[str]", unparsed: "dict[str, str]") -> None:
    """An unchecked `--source` would put citekeys no real parse produced into the permanent
    record.
    """
    unknown = [source for source in built["sources"] if source not in known]
    if not unknown:
        return
    # A .bib entry whose PDF never parsed is refused too, and said so, so nobody re-exports a bib
    # that already holds it.
    reasons = [
        f"{s} is no longer in the bib file: the last sync found it gone"
        if unparsed[s] == STALE
        else f"{s} has no parsed PDF (status {unparsed[s]})"
        for s in unknown
        if s in unparsed
    ]
    absent = [source for source in unknown if source not in unparsed]
    if absent:
        reasons.append(f"{', '.join(absent)} is not in the ledger")
    raise UnitError(
        "; ".join(reasons) + ", so it cannot be recorded as a source this unit is grounded in. "
        f"`{prog_for('corpus')} sync` picks up a newly exported .bib."
    )


@results.command(ACCEPT)
def build_unit_accept(book: str, unit: str, *, sources: list[str]) -> UnitAcceptPayload:
    return accept_unit(book, unit, sources)


def accept_unit(
    book: str, unit: str, sources: list[str], *, announce: bool = True
) -> UnitAcceptPayload:
    built = contract(book, unit, sources)
    draft = Path(built["draft"])
    _refuse_before_the_ledger(book, unit, built, draft)
    with ledger.reading() as con:
        known, unparsed = citability(con)
    _refuse_unknown_sources(built, known, unparsed)
    # Read once and gate *that* string: re-reading after gating lets a concurrent write get a
    # record for ungated prose.
    text = draft.read_text(encoding="utf-8")
    result = citation_gate.check_text(draft, text, known, unparsed)
    checked = citation_gate.file_result(str(draft), result)
    if announce:
        events.emit(GateChecked(kind=CHECKED, file=checked))
    if not result.ok:
        raise UnitError(
            f"the citation gate refuses {draft}, so it cannot be "
            "accepted. Fix the citekeys it named."
        )
    # The gate's LaTeX-aware blanking, or a citation between LaTeX quotes would drop from the
    # record.
    citekeys = sorted({key for _, key in citation_gate.extract_citekeys_for(draft, text)})
    path = record_path(book, unit)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_authored(path, record_text(built, text, citekeys))
    return UnitAcceptPayload(
        unit=unit, input_digest=input_digest(built), path=str(path), gate=checked
    )


def _fingerprint(book, unit_id: str) -> str:
    """`output_digest` (changed since accepted) and the dossier fingerprint (changed since stamped)
    can disagree; reported, never enforced.
    """
    draft = draft_path(book, unit_id)
    target = dossier_dir(draft)
    if not target.is_dir():
        return "no dossier"
    recorded = recorded_draft_digest(target)
    if recorded is None:
        return "not stamped"
    if not draft.is_file():
        return "stamped, no draft"
    return "agrees" if recorded == spec.digest(draft.read_text(encoding="utf-8")) else "disagrees"


def _orphaned(book, found: list[dict]) -> list[str]:
    """Listed, never deleted: the record is evidence a person approved the prose."""
    units = spec.spec_dir(book) / UNITS_DIRNAME
    held = {entry["id"] for entry in found}
    return sorted(path.stem for path in units.glob("*.json") if path.stem not in held)


def chapter_state(states: list[str]) -> ChapterState:
    if all(found == "accepted" for found in states):
        return "accepted"
    if any(found.startswith("stale") for found in states):
        return "stale"
    if all(found == "unwritten" for found in states):
        return "unwritten"
    return "drafted"


def _numbers(parts: Iterable[str]) -> Iterator[str]:
    chapters, appendices = count(1), count(ord("A"))
    for part in parts:
        if part in (FRONT, BACK):
            yield ""
        else:
            yield chr(next(appendices)) if part == APPENDICES else str(next(chapters))


def _chapters(rows: list[UnitRow], entries: dict[str, dict]) -> list[ChapterRow]:
    grouped: dict[str, list[UnitRow]] = {}
    for row in rows:
        grouped.setdefault(row["chapter"], []).append(row)
    numbers = _numbers(entries[chapter]["ancestors"][-1] for chapter in grouped)
    return [
        ChapterRow(
            id=chapter,
            title=entries[chapter]["title"],
            state=chapter_state([row["state"] for row in held]),
            units=[row["id"] for row in held],
            part=entries[chapter]["ancestors"][-1],
            part_title=entries[chapter]["ancestor_titles"][-1],
            number=number,
        )
        for (chapter, held), number in zip(grouped.items(), numbers, strict=True)
    ]


@results.command(STATUS)
def build_unit_status(book: str) -> UnitStatusPayload:
    found = acceptance_units(book)
    orphaned = _orphaned(book, found)
    entries = {entry["id"]: entry for entry in outline(book)}
    rows = [
        UnitRow(
            id=entry["id"],
            state=state(book, entry["id"]),
            fingerprint=_fingerprint(book, entry["id"]),
            title=entry["title"],
            chapter=chapter_of(entry),
            draft=draft_relpath(draft_path(book, entry["id"])),
        )
        for entry in found
    ]
    accepted = sum(1 for row in rows if row["state"] == "accepted")
    return UnitStatusPayload(
        units=rows, accepted=accepted, orphaned=orphaned, chapters=_chapters(rows, entries)
    )


def all_accepted(payload: Mapping[str, Any]) -> int:
    return 0 if payload["accepted"] == len(payload["units"]) else 1


def unit_status_verdict(payload: UnitStatusPayload) -> int:
    return all_accepted(payload)
