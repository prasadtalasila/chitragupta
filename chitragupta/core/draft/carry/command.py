"""`draft carry`: a dry run of carrying a section or blocks from one draft
to another, and with `--apply` the carry itself. The webapp's plan and
apply routes run the same builder, its review ticks sent as `--ref`
answers, adding the `expect` fingerprints and `plan_digest` of the plan
the person saw."""

from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import results
from chitragupta.core._journal import Unplaced
from chitragupta.core.draft.carry import ANSWERS, Answers, Choice, markers
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.assets import CarriedFile, canonical
from chitragupta.core.draft.carry.book import BookPanel
from chitragupta.core.draft.carry.dossier_edits import CarriedKey, Reopened
from chitragupta.core.draft.carry.plan import (
    CarryPlan,
    CarryPosition,
    CarrySelection,
    Request,
    plan_carry,
)
from chitragupta.core.draft.carry.fingerprints import plan_digest as digested
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._status import unfinished_carries
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import Conflict, UsageRefused

INVOCATION = Invocation(
    "draft carry",
    Positional("source", kind="path"),
    Positional("target", kind="path"),
    Option("section", "--section"),
    Option("blocks", "--blocks"),
    Option("after", "--after"),
    Option("before", "--before"),
    Flag("end", "--end"),
    Flag("move", "--move"),
    Flag("add_to_spec", "--add-to-spec"),
    Flag("apply", "--apply"),
    Option("on_clash", "--on-clash", default="rename"),
    Option("on_ref", "--on-ref", default="bring"),
    Option("on_left_ref", "--on-left-ref", default="keep"),
    Option("on_duplicate_figure", "--on-duplicate-figure", default="drop"),
    Option("on_math_conflict", "--on-math-conflict", default="target"),
    Option("refs", "--ref", kind="append"),
)


class CarryWrite(TypedDict):
    path: str
    action: Literal["write", "create", "append"]


class CarryPayload(Envelope, results.Noted):
    source: str
    target: str
    kind: Literal["copy", "move"]
    applied: bool
    selection: CarrySelection
    position: CarryPosition
    text: str
    citekeys: list[CarriedKey]
    reopened: list[Reopened]
    files: list[CarriedFile]
    brought: list[str]
    glossary: list[str]
    math: list[str]
    outline: list[str]
    writes: list[CarryWrite]
    choices: list[Choice]
    warnings: list[str]
    left_for_you: list[str]
    books: list[BookPanel]
    citations: int
    expect: dict[str, str]
    plan_digest: str
    carry: str | None
    record: str | None
    snapshots: list[str]
    unplaced: list[Unplaced]
    overwritten: list[str]
    unfinished: list[str]


def carry_verdict(payload: CarryPayload) -> int:
    """3 when the carry stands but a file is still to be placed."""
    return 3 if payload["unplaced"] else 0


def _writes(plan: CarryPlan) -> list[CarryWrite]:
    changed = [
        CarryWrite(path=draft_relpath(path), action="create" if path in plan.created else "write")
        for path in plan.writes
    ]
    return changed + [
        CarryWrite(path=draft_relpath(path), action="append") for path in plan.appends
    ]


def _unchanged(plan: CarryPlan, expect: dict[str, str], shown: str | None) -> None:
    # Every file this plan reads must have been read, unchanged, by the one shown.
    moved = sorted(k for k in plan.expect if expect.get(k) != plan.expect[k])
    if moved:
        raise Conflict(
            f"{', '.join(moved)} changed since the carry was shown; nothing was written. "
            "Look at it again."
        )
    if shown is not None and shown != digested(plan):
        raise Conflict(
            "The carry as planned now differs from the one shown; nothing was written. "
            "Look at it again."
        )


def _unfinished(plan: CarryPlan) -> list[str]:
    return sorted({*unfinished_carries(plan.source), *unfinished_carries(plan.target)})


def _ticks(refs: list[str] | None) -> tuple[tuple[str, str], ...]:
    """Each `--ref BLOCK=ANSWER`, the block named as the plan names it, once."""
    ticks: dict[str, str] = {}
    for ref in refs or []:
        block, _, answer = (part.strip() for part in ref.partition("="))
        if not block or answer not in ANSWERS["on_ref"]:
            raise UsageRefused(f"--ref takes BLOCK=bring, cut or leave, not {ref!r}.")
        if ticks.setdefault(block, answer) != answer:
            raise UsageRefused(f"--ref gives two answers for {block}: {ticks[block]} and {answer}.")
    return tuple(sorted(ticks.items()))


@results.command(INVOCATION)
def build_carry(
    source: str,
    target: str,
    section: str | None = None,
    blocks: str | None = None,
    after: str | None = None,
    before: str | None = None,
    *,
    end: bool = False,
    move: bool = False,
    add_to_spec: bool = False,
    apply: bool = False,
    on_clash: str = "rename",
    on_ref: str = "bring",
    on_left_ref: str = "keep",
    on_duplicate_figure: str = "drop",
    on_math_conflict: str = "target",
    refs: list[str] | None = None,
    expect: dict[str, str] | None = None,
    plan_digest: str | None = None,
    envelope: Envelope,
) -> CarryPayload:
    given = dict(locals())
    if end and (after is not None or before is not None):
        raise UsageRefused("Give at most one of --after, --before and --end.")
    ticks = _ticks(refs)
    # The command reproduces the ticks as read: trimmed, each block once.
    said = INVOCATION.command({**given, "refs": [f"{block}={answer}" for block, answer in ticks]})
    answers = Answers(on_clash, on_ref, on_left_ref, on_duplicate_figure, on_math_conflict, ticks)
    request = Request(section, blocks, after, before, move, add_to_spec, answers)
    plan = plan_carry(canonical(Path(source)), canonical(Path(target)), request)
    if expect is not None:
        _unchanged(plan, expect, plan_digest)
    applied = apply_carry(plan) if apply else None
    return CarryPayload(  # type: ignore[typeddict-item]
        **{**envelope, "command": said},
        source=draft_relpath(plan.source),
        target=draft_relpath(plan.target),
        kind="move" if move else "copy",
        applied=applied is not None,
        selection=plan.selection,
        position=plan.position,
        text=plan.text,
        citekeys=plan.keys,
        reopened=plan.reopened,
        files=plan.files,
        brought=[markers.named(ref) for ref in plan.brought],
        glossary=plan.glossary,
        math=plan.math,
        outline=plan.outline,
        writes=_writes(plan),
        choices=plan.choices,
        warnings=plan.warnings,
        left_for_you=plan.checklist,
        books=plan.books,
        citations=plan.citations,
        expect=plan.expect,
        plan_digest=digested(plan),
        carry=applied["carry"] if applied else None,
        record=applied["record"] if applied else None,
        snapshots=applied["snapshots"] if applied else [],
        unplaced=applied["unplaced"] if applied else [],
        overwritten=applied["overwritten"] if applied else [],
        unfinished=[] if applied else _unfinished(plan),
    )
