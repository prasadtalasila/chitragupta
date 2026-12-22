"""Carrying a section or blocks between drafts (#1470): where a carry can
go, its dry run, the carry itself, the carries into a draft, and Undo.

The apply re-plans on the server from the selection and answers, never
from text the page sends, and is refused (409) when any file it reads was
not read unchanged by the plan shown, or when it would do anything other
than that plan. Neither it nor Undo runs while an agent turn is writing
a draft it would write."""

from pathlib import Path
from typing import Annotated, Literal, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field, StringConstraints

from chitragupta.core.draft.carry import ANSWERS
from chitragupta.core.draft.carry.command import CarryPayload, build_carry
from chitragupta.core.draft.carry.listing import CarryListed, carry_records
from chitragupta.core.draft.carry.targets import CarryIneligible, CarryTargets, carry_targets
from chitragupta.core.draft.carry.undo import (
    Undone,
    undo_carry,
    undo_drafts,
)
from chitragupta.core.draft.dossier._status import unfinished_carries
from chitragupta.core.policy.scope import READ, UNRESTRICTED
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused
from chitragupta.webapp._routes._reads import MAX_ITEMS, Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.draft_text import WRITING

UNDO = "webapp: undo carry"
# Every file a plan reads or writes is fingerprinted, figures included.
MAX_EXPECT = 4096

Digest = Annotated[str, StringConstraints(pattern=r"^(?:[0-9a-f]{64})?$")]
CarryId = Annotated[str, StringConstraints(pattern=r"^\d{8}-\d{6}-[0-9a-f]{4}$")]


class Carried(CarryPayload):  # pylint: disable=duplicate-bases
    # A session bound to a draft written, between turns: it has not been told.
    agent_bound: bool


class CarryUndone(Undone):
    command: str
    agent_bound: bool


class CarryList(TypedDict):
    draft: str
    carries: list[CarryListed]
    # Journals left on the draft or its dossier: reported, never recovered, here.
    unfinished: list[str]


class PlanBody(Body):
    source: DraftPath
    target: DraftPath
    section: Text | None = None
    blocks: Text | None = None
    after: Text | None = None
    before: Text | None = None
    end: bool = False
    move: bool = False
    add_to_spec: bool = False
    on_clash: Literal["rename", "reuse", "omit"] = "rename"
    on_ref: Literal["bring", "cut", "leave"] = "bring"
    on_left_ref: Literal["keep", "cut", "refuse"] = "keep"
    on_duplicate_figure: Literal["drop", "keep"] = "drop"
    on_math_conflict: Literal["target", "skip"] = "target"
    # The review step's ticks: a brought block's name and its own answer.
    refs: Annotated[dict[Text, Literal["bring", "cut", "leave"]], Field(max_length=MAX_ITEMS)] = {}


class ApplyBody(PlanBody):
    expect: Annotated[dict[Text, Digest], Field(max_length=MAX_EXPECT)]
    plan_digest: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class UndoBody(Body):
    draft: DraftPath
    carry: CarryId


def _carry(body: PlanBody, apply: bool) -> CarryPayload:
    return build_carry(
        confined(body.source, "source", DRAFTS),
        confined(body.target, "target", DRAFTS),
        body.section,
        body.blocks,
        body.after,
        body.before,
        end=body.end,
        move=body.move,
        add_to_spec=body.add_to_spec,
        apply=apply,
        **body.model_dump(include=set(ANSWERS)),
        refs=[f"{block}={answer}" for block, answer in body.refs.items()] or None,
        expect=body.expect if isinstance(body, ApplyBody) else None,
        plan_digest=body.plan_digest if isinstance(body, ApplyBody) else None,
        write_scope=UNRESTRICTED if apply else READ,
    )


def _bound(request: Request, drafts: list[str]) -> bool:
    held = [session for draft in drafts for session in request.app.state.sessions.bound_to(draft)]
    if any(session.running for session in held):
        raise Conflict(WRITING)
    return bool(held)


def _undone(draft: str, carry: str, bound: bool) -> CarryUndone:
    return CarryUndone(**undo_carry(Path(draft), carry), command=UNDO, agent_bound=bound)


def _list(draft: str, found: str) -> CarryList:
    return CarryList(
        draft=draft, carries=carry_records(Path(found)), unfinished=unfinished_carries(Path(found))
    )


def _writing(request: Request, found: CarryTargets) -> CarryTargets:
    sessions = request.app.state.sessions
    busy = [t for t in found["targets"] if any(s.running for s in sessions.bound_to(t["draft"]))]
    found["targets"] = [target for target in found["targets"] if target not in busy]
    found["ineligible"] += [CarryIneligible(draft=t["draft"], reason=WRITING) for t in busy]
    return found


async def targets(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    found = confined(draft, "draft", DRAFTS)
    return JSONResponse(
        _writing(request, await _executor.call(request, carry_targets, Path(found)))
    )


async def plan(request: Request, body: PlanBody) -> JSONResponse:
    return JSONResponse(await _executor.call(request, _carry, body, False))


async def apply(request: Request, body: ApplyBody) -> JSONResponse:
    bound = _bound(request, [body.target, body.source] if body.move else [body.target])
    found = await _executor.call(request, _carry, body, True)
    return JSONResponse(Carried(**found, agent_bound=bound))


async def undo(request: Request, body: UndoBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    written = await _executor.call(request, undo_drafts, Path(draft), body.carry)
    bound = _bound(request, written)
    return JSONResponse(await _executor.call(request, _undone, draft, body.carry, bound))


async def carries(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    found = confined(draft, "draft", DRAFTS)
    return JSONResponse(await _executor.call(request, _list, draft, found))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/carry/targets", targets, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/carry/plan", plan, methods=["POST"], response_model=None)
    app.add_api_route("/api/draft/carry/apply", apply, methods=["POST"], response_model=None)
    app.add_api_route("/api/draft/carry/undo", undo, methods=["POST"], response_model=None)
    app.add_api_route("/api/draft/carry/list", carries, methods=["GET"], response_model=None)
