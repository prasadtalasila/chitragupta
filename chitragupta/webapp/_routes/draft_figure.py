"""`GET /api/draft/figure`: one image a draft references, or a TikZ
figure's ASCII twin, behind the token. `path` is as the draft names it,
relative to the draft's own folder, and the file must lie inside it."""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, Response

from chitragupta.core import config
from chitragupta.core.refusals import NotFound, Refusal
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, Area, confined, refused, unlinked

MAX_BYTES = 10 * 1024 * 1024
MEDIA = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".txt": "text/plain; charset=utf-8",
}


def _figure(draft: str, path: str) -> Path:
    confined(draft, "draft", DRAFTS)
    folder = config.PROJECT_ROOT / Path(draft).parent
    joined = (Path(draft).parent / path).as_posix()
    found = confined(joined, "path", Area("the draft's folder", lambda: (folder,)))
    unlinked(found, "path")
    suffix = Path(found).suffix.lower()
    if suffix not in MEDIA:
        raise Refusal(f"`{path}` is not a figure: a figure is {', '.join(MEDIA)}.")
    if not Path(found).is_file():
        raise NotFound(f"No figure at {path}.")
    if Path(found).stat().st_size > MAX_BYTES:
        raise Refusal(f"`{path}` is larger than 10 MB.")
    return Path(found)


async def figure(
    request: Request,
    draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)],
    path: Annotated[str, Query(min_length=1, max_length=MAX_PATH)],
) -> Response:
    refusal = refused(request, ("draft", "path"), draft=draft)
    if refusal:
        return refusal
    found = _figure(draft, path)
    return FileResponse(found, media_type=MEDIA[found.suffix.lower()])


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/figure", figure, methods=["GET"], response_model=None)
