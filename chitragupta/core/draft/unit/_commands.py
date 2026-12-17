"""`unit contract`, `accept` and `status`: each builds its payload here;
`cli/draft/unit.py` prints it."""

from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import events, results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate, spec
from chitragupta.core.draft.citation_gate import CHECKED, GateChecked, GateFile
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._draft_fingerprint import recorded_draft_digest
from chitragupta.core.draft.spec._align import align
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.draft.unit import (
    UNITS_DIRNAME,
    UnitError,
    acceptance_units,
    chapter_of,
    contract,
    draft_path,
    input_digest,
    outline,
    record_path,
    record_text,
    state,
)
from chitragupta.core.ledger_citable import citable_citekeys, unparsed_citekeys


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


def _misalignment(book, chapter: str) -> str:
    """How this unit's chapter disagrees with the outline, or "".

    Only chapters described at section level are held to it. An unwritten
    chapter is not a refusal, or the first unit could never be accepted.
    """
    parsed = spec.parse(spec.spec_path(book).read_text(encoding="utf-8"))
    for report in align(book, parsed)["chapters"]:
        if report["id"] != chapter or not report.get("written"):
            continue
        counts = {
            "not authored": len(report["not_authored"]),
            "not declared": len(report["not_declared"]),
            "renamed": len(report["renamed"]),
        }
        named = [f"{n} {what}" for what, n in counts.items() if n]
        if report["out_of_order"]:
            named.append("out of order")
        return ", ".join(named)
    return ""


def _refuse_before_the_ledger(book: str, unit: str, built: dict, draft: Path) -> None:
    """Answerable without the ledger, so an unsigned book refuses with that
    reason even where no ledger has been built."""
    if not built["signed_off"]:
        raise UnitError(
            f"{book}'s outline is not signed off, so there is nothing to "
            f"accept a unit against. `python -m chitragupta.draft spec sign {book}`."
        )
    drifted = _misalignment(book, chapter_of(built))
    if drifted:
        raise UnitError(
            f"{unit}'s chapter no longer matches the outline it was approved "
            f"against ({drifted}). `python -m chitragupta.draft spec align {book}` "
            "lists what moved."
        )
    if not draft.is_file():
        raise UnitError(
            f"no draft at {draft}. Generate the unit from its contract before accepting it."
        )


def _refuse_unknown_sources(built: dict, known: "set[str]", unparsed: "dict[str, str]") -> None:
    """An unchecked `--source` put citekeys no real parse produced into the
    permanent record (#506/m-69), which CLAUDE.md's one rule forbids."""
    unknown = [source for source in built["sources"] if source not in known]
    if not unknown:
        return
    # A .bib entry whose PDF never parsed is refused too, and said so
    # (#1118), so nobody re-exports a bib that already holds it.
    reasons = [f"{s} has no parsed PDF (status {unparsed[s]})" for s in unknown if s in unparsed]
    absent = [source for source in unknown if source not in unparsed]
    if absent:
        reasons.append(f"{', '.join(absent)} is not in the ledger")
    raise UnitError(
        "; ".join(reasons) + ", so it cannot be recorded as a source this unit is grounded in. "
        "`python -m chitragupta.corpus sync` picks up a newly exported .bib."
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
        known, unparsed = citable_citekeys(con), unparsed_citekeys(con)
    _refuse_unknown_sources(built, known, unparsed)
    # Read once and gate *that* string: re-reading after gating let a
    # concurrent write get a record for ungated prose (#506/m-69).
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
    # The gate's LaTeX-aware blanking, or a citation between LaTeX
    # quotes would drop from the record.
    citekeys = sorted({key for _, key in citation_gate.extract_citekeys_for(draft, text)})
    path = record_path(book, unit)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(record_text(built, text, citekeys), encoding="utf-8")
    return UnitAcceptPayload(
        unit=unit, input_digest=input_digest(built), path=str(path), gate=checked
    )


def _fingerprint(book, unit_id: str) -> str:
    """What the *dossier* says about this unit's prose.

    `output_digest` (changed since accepted) and the dossier fingerprint
    (changed since stamped) can disagree; reported, never enforced.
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
    """Acceptance records whose unit the outline no longer holds.

    Listed, never deleted (#1137): the record is evidence a person
    approved the prose.
    """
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


def _chapters(rows: list[UnitRow], entries: dict[str, dict]) -> list[ChapterRow]:
    grouped: dict[str, list[UnitRow]] = {}
    for row in rows:
        grouped.setdefault(row["chapter"], []).append(row)
    return [
        ChapterRow(
            id=chapter,
            title=entries[chapter]["title"],
            state=chapter_state([row["state"] for row in held]),
            units=[row["id"] for row in held],
            part=entries[chapter]["ancestors"][-1],
            part_title=entries[chapter]["ancestor_titles"][-1],
        )
        for chapter, held in grouped.items()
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


def unit_status_verdict(payload: UnitStatusPayload) -> int:
    return 0 if payload["accepted"] == len(payload["units"]) else 1
