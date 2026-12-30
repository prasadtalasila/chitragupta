"""A dossier's files, listed and read, and the human's own four saved. A save is refused when the
file moved since it was read or while the agent bound to the draft is still working, snapshots
first when the bytes on disk are not the ones this server last saved, and never creates a file.
"""

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import StringConstraints

from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.journal import read_held, refuse_in_flight
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.failures import as_read_text
from chitragupta.core.refusals import NotFound
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DOSSIERS, DRAFTS, MAX_PATH, confined, refused, unlinked
from chitragupta.webapp._routes._authored import Changed, Expect, fingerprint, refuse_held
from chitragupta.webapp._routes._draft_reads import answered
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.draft_text import MAX_TEXT

NEW_DRAFT = "New draft on Home (`draft dossier init`)"
# The files a person may edit, and the action that creates each.
CREATED_BY = {
    "scope.md": NEW_DRAFT,
    "outline.md": "Write the outline (`draft dossier skeleton`)",
    "sections.md": "Write it from the draft (`draft dossier sections`)",
    "steering.md": NEW_DRAFT,
}
Name = Literal["scope.md", "outline.md", "sections.md", "steering.md"]
ORDER = (
    "scope.md",
    "sections.md",
    "outline.md",
    "evidence.md",
    "rejected.md",
    "retrieval.md",
    "steering.md",
    "revisions.md",
    "figure-conventions.md",
    "README.md",
)
Readable = Literal[
    "scope.md",
    "sections.md",
    "outline.md",
    "evidence.md",
    "rejected.md",
    "retrieval.md",
    "steering.md",
    "revisions.md",
    "figure-conventions.md",
    "README.md",
]
MOVED = "This file changed on disk since you opened it, perhaps by the agent or in a terminal."


class DossierFile(TypedDict):
    draft: str
    name: str
    text: str
    expect: str
    editable: bool


class DossierFileEntry(TypedDict):
    name: str
    editable: bool
    # The file's mtime, ISO 8601 UTC.
    modified: str


class DossierFiles(TypedDict):
    draft: str
    dossier: str
    files: list[DossierFileEntry]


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
        made = CREATED_BY.get(name, "The pipeline")
        raise NotFound(f"`{name}` does not exist yet. {made} creates it.")
    return found, Path(path)


def _read(draft: str, name: str) -> DossierFile:
    _, path = _located(draft, name)
    raw = path.read_bytes()
    return DossierFile(
        draft=draft,
        name=name,
        text=as_read_text(raw, path),
        # One read for both: an edit between two would pass for text the page has shown.
        expect=fingerprint([path], {path: raw}),
        editable=name in CREATED_BY,
    )


def _modified(path: Path) -> str:
    when = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _list(draft: str) -> DossierFiles:
    found = confined(draft, "draft", DRAFTS)
    folder = confined(dossier_dir(Path(found)).as_posix(), "draft", DOSSIERS)
    unlinked(folder, "draft")
    if not Path(folder).is_dir():
        raise NotFound("This draft has no dossier.")
    paths = [Path(folder) / name for name in ORDER]
    files = [
        DossierFileEntry(name=path.name, editable=path.name in CREATED_BY, modified=_modified(path))
        for path in paths
        if path.is_file() and not path.is_symlink()
    ]
    return DossierFiles(draft=draft, dossier=draft_relpath(Path(folder)), files=files)


def _save(saved: dict, body: SaveBody, bound: bool) -> DossierSaved:
    found, path = _located(body.draft, body.name)
    held, after = read_held(path), body.text.encode("utf-8")
    if fingerprint([path]) != body.expect:
        raise Changed(MOVED)
    # Before the snapshot: a save refused here leaves none behind.
    refuse_in_flight("The save", [path])
    key = (found, body.name)
    label = None
    if saved.get(key) != hashlib.sha256(path.read_bytes()).hexdigest() and Path(found).is_file():
        label = take_webapp_snapshot(Path(found), "edit").label
    # Again: the snapshot took a while, and an edit made meanwhile would be lost.
    if read_held(path) != held:
        raise Changed(MOVED)
    write_atomically(path, after)
    # From the bytes written: an edit made since would pass for this save.
    saved[key] = hashlib.sha256(after).hexdigest()
    return DossierSaved(
        draft=body.draft,
        name=body.name,
        expect=fingerprint([path], {path: after}),
        snapshot=label,
        agent_bound=bound,
    )


async def list_files(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    return await answered(request, _list, draft)


async def read_file(
    request: Request,
    draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)],
    name: Readable,
) -> JSONResponse:
    refusal = refused(request, ("draft", "name"), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _read, draft, name))


async def save_file(request: Request, body: SaveBody) -> JSONResponse:
    held = refuse_held(request, [body.draft])
    saved = request.app.state.saved
    return JSONResponse(await _executor.call(request, _save, saved, body, bool(held)))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/dossier/files", list_files, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/dossier/file", read_file, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/dossier/file", save_file, methods=["POST"], response_model=None)
