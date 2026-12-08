"""One of the human's own dossier files, read and saved like the draft's
text: refused when it moved since it was read or while the agent bound to
the draft has a turn running, snapshotted first when the bytes on disk are
not the ones this server last saved, never gated and never created."""

import hashlib
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import StringConstraints

from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DOSSIERS, DRAFTS, MAX_PATH, confined, refused, unlinked
from chitragupta.webapp._routes._authored import Expect, fingerprint
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.draft_text import MAX_TEXT, WRITING

NEW_DRAFT = "New draft on Home (`draft dossier init`)"
# The human's files a person may edit as in a text editor, and the action that creates each.
CREATED_BY = {
    "scope.md": NEW_DRAFT,
    "outline.md": "Write the outline (`draft dossier skeleton`)",
    "sections.md": "Write sections.md (`draft dossier sections`)",
    "steering.md": NEW_DRAFT,
}
Name = Literal["scope.md", "outline.md", "sections.md", "steering.md"]
MOVED = "This file changed on disk since you opened it, perhaps by the agent or in a terminal."


class DossierFile(TypedDict):
    draft: str
    name: str
    text: str
    expect: str


class DossierSaved(TypedDict):
    draft: str
    name: str
    expect: str
    snapshot: str | None
    agent_bound: bool


class SaveBody(Body):
    draft: DraftPath
    name: Name
    text: Annotated[str, StringConstraints(max_length=MAX_TEXT)]
    expect: Expect


def _located(draft: str, name: str) -> tuple[str, Path]:
    found = confined(draft, "draft", DRAFTS)
    path = confined((dossier_dir(Path(found)) / name).as_posix(), "name", DOSSIERS)
    unlinked(path, "name")
    if not Path(path).is_file():
        raise NotFound(f"`{name}` does not exist yet. {CREATED_BY[name]} creates it.")
    return found, Path(path)


def _read(draft: str, name: str) -> DossierFile:
    _, path = _located(draft, name)
    text = path.read_text(encoding="utf-8")
    return DossierFile(draft=draft, name=name, text=text, expect=fingerprint([path]))


def _save(saved: dict, body: SaveBody, bound: bool) -> DossierSaved:
    found, path = _located(body.draft, body.name)
    if fingerprint([path]) != body.expect:
        raise Conflict(MOVED)
    key = (found, body.name)
    label = None
    if saved.get(key) != hashlib.sha256(path.read_bytes()).hexdigest() and Path(found).is_file():
        label = take_webapp_snapshot(Path(found), "edit").label
    write_atomically(path, body.text.encode("utf-8"))
    saved[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return DossierSaved(
        draft=body.draft,
        name=body.name,
        expect=fingerprint([path]),
        snapshot=label,
        agent_bound=bound,
    )


async def read_file(
    request: Request,
    draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)],
    name: Name,
) -> JSONResponse:
    refusal = refused(request, ("draft", "name"), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _read, draft, name))


async def save_file(request: Request, body: SaveBody) -> JSONResponse:
    held = request.app.state.sessions.bound_to(body.draft)
    if any(session.running for session in held):
        raise Conflict(WRITING)
    saved = request.app.state.saved
    return JSONResponse(await _executor.call(request, _save, saved, body, bool(held)))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/dossier/file", read_file, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/dossier/file", save_file, methods=["POST"], response_model=None)
