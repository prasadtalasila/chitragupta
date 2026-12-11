"""`GET /api/output`: one file a write route produced, behind the token.
Never the static mount, which serves without one, and never any other
project file: the drafts, dossiers and ledger have their own read routes."""

import fnmatch
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, Response

from chitragupta.core import config
from chitragupta.core.refusals import NotFound, OutsideProject
from chitragupta.webapp._paths import MAX_PATH, OUTPUTS, confined, refused

ARCHIVE = "drafts-*.tar.gz"
TEXT = "text/plain; charset=utf-8"
MEDIA = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".tex": TEXT,
    ".md": TEXT,
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".gz": "application/gzip",
}


# `dossier export` lands its archive in the root, outside both mirrors.
def root_archive(value: str) -> str | None:
    found = confined(value, "path")
    whole = Path(found).resolve()
    if whole.parent == config.PROJECT_ROOT.resolve() and fnmatch.fnmatch(whole.name, ARCHIVE):
        return found
    return None


def _served(value: str) -> str:
    try:
        return confined(value, "path", OUTPUTS)
    except OutsideProject:
        found = root_archive(value)
        if found is None:
            raise
        return found


async def output(
    request: Request, path: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> Response:
    refusal = refused(request, ("path",))
    if refusal:
        return refusal
    found = Path(_served(path))
    if not found.is_file():
        raise NotFound(f"No output file at {path}.")
    media = MEDIA.get(found.suffix.lower(), "application/octet-stream")
    return FileResponse(found, media_type=media, filename=found.name)


def add(app: FastAPI) -> None:
    app.add_api_route("/api/output", output, methods=["GET"], response_model=None)
