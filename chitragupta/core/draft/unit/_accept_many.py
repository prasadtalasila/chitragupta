"""`unit accept-many`: several units accepted in one call, each on its own
record. A unit that is already accepted keeps the grounding recorded with it;
a first acceptance records none. A unit the gate or the contract refuses is
reported and the rest go on. A refusal that stops the call (no ledger) after
some units were recorded still returns those rows, the rest marked with it."""

from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.draft.unit import UnitError, recorded_sources
from chitragupta.core.draft.unit._commands import accept_unit
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import Refusal


class UnitAcceptedRow(TypedDict):
    unit: str
    accepted: bool
    input_digest: str | None
    sources: list[str]
    reason: str | None


class UnitAcceptManyPayload(Envelope, results.Noted):
    units: list[UnitAcceptedRow]
    accepted: int


ACCEPT_MANY = Invocation(
    "draft unit accept-many", Positional("book", kind="path"), Positional("units")
)


def _one(book: str, unit: str) -> UnitAcceptedRow:
    sources = recorded_sources(book, unit)
    try:
        done = accept_unit(book, unit, sources, announce=False)
    except UnitError as refusal:
        return UnitAcceptedRow(
            unit=unit, accepted=False, input_digest=None, sources=sources, reason=str(refusal)
        )
    return UnitAcceptedRow(
        unit=unit, accepted=True, input_digest=done["input_digest"], sources=sources, reason=None
    )


@results.command(ACCEPT_MANY)
def build_unit_accept_many(book: str, units: list[str]) -> UnitAcceptManyPayload:
    wanted = list(dict.fromkeys(units))
    rows: list[UnitAcceptedRow] = []
    for unit in wanted:
        try:
            rows.append(_one(book, unit))
        except Refusal as refusal:
            if not rows:
                raise
            reason = f"not accepted, the call stopped: {str(refusal).splitlines()[0]}"
            rows += [
                UnitAcceptedRow(
                    unit=left,
                    accepted=False,
                    input_digest=None,
                    sources=recorded_sources(book, left),
                    reason=reason,
                )
                for left in wanted[len(rows) :]
            ]
            break
    return UnitAcceptManyPayload(units=rows, accepted=sum(row["accepted"] for row in rows))


def unit_accept_many_verdict(payload: UnitAcceptManyPayload) -> int:
    return 0 if payload["accepted"] == len(payload["units"]) else 1
