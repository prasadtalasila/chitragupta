"""A pick from a paper's passages: `GET /api/draft/dossier/pick-targets`, where
a pick on a draft can go, and `POST /api/draft/dossier/pick`, which files
one. The page files a pick at once into the outline's cursor section; its
`expect` covers the outline and the draft, so a change since the page read
them is 409."""

from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field

from chitragupta.core.draft.dossier._pick_command import build_dossier_pick
from chitragupta.core.draft.dossier._picks import PickAdded, PickTargets
from chitragupta.core.draft.dossier._skeleton import outline_of
from chitragupta.core.policy.scope import READ, UNRESTRICTED
from chitragupta.core.refusals import Conflict
from chitragupta.core.results import printed
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused
from chitragupta.webapp._routes._authored import CHANGED, Expect, fingerprint
from chitragupta.webapp._routes._reads import Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath

MAX_DIGEST = 64
MAX_PASSAGE = 1_000_000


class PickTargetsAnswer(TypedDict):
    targets: PickTargets | None
    expect: str | None
    undossiered: list[str]


class Picked(PickAdded):
    command: str
    notes: list[str]
    expect: str


class PickBody(Body):
    draft: DraftPath
    heading: Text
    citekey: Text
    passage: Annotated[int, Field(ge=0, le=MAX_PASSAGE)]
    digest: Expect
    expect: Expect


def _watched(draft: Path) -> list[Path]:
    return [outline_of(draft), draft]


def _targets(draft: str | None) -> PickTargetsAnswer:
    found = build_dossier_pick(draft, write_scope=READ)
    return PickTargetsAnswer(
        targets=found["targets"],
        expect=None if draft is None else fingerprint(_watched(Path(draft))),
        undossiered=found["undossiered"],
    )


def _pick(body: PickBody, draft: str) -> Picked:
    path = Path(draft)
    if fingerprint(_watched(path)) != body.expect:
        raise Conflict(CHANGED)
    added = build_dossier_pick(
        draft,
        body.heading,
        body.citekey,
        body.passage,
        body.digest,
        apply=True,
        write_scope=UNRESTRICTED,
    )
    return Picked(**printed(added, ("verb", "version", "view")), expect=fingerprint(_watched(path)))


async def targets(
    request: Request,
    draft: Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)] = None,
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    found = None if draft is None else confined(draft, "draft", DRAFTS)
    return JSONResponse(await _executor.call(request, _targets, found))


async def pick(request: Request, body: PickBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    return JSONResponse(await _executor.call(request, _pick, body, draft))


def add(app: FastAPI) -> None:
    app.add_api_route(
        "/api/draft/dossier/pick-targets", targets, methods=["GET"], response_model=None
    )
    app.add_api_route("/api/draft/dossier/pick", pick, methods=["POST"], response_model=None)
