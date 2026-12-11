"""`GET /api/draft/rendered`: a draft's rendered files and which of them are
older than the draft, and `GET /api/draft/rendered/markdown`: its rendered
Markdown for the viewer. Read only: `POST /api/draft/render` writes them."""

from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core import config
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.rendered_markdown import with_math
from chitragupta.core.refusals import NotFound
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused
from chitragupta.webapp._routes._mtime import iso_at

FORMATS = ("pdf", "md", "tex", "docx")


class RenderedFile(TypedDict):
    format: str
    path: str | None
    size: int | None
    modified: str | None
    stale: bool


class RenderedFiles(TypedDict):
    draft: str
    folder: str
    draft_modified: str
    files: list[RenderedFile]
    stale: bool


class RenderedMarkdown(TypedDict):
    path: str
    text: str


def rendered_folder(draft: Path) -> Path:
    return config.mirrored_dir(draft, config.DRAFTS_DIR, config.RENDERED_DIR) or config.RENDERED_DIR


def _draft(draft: str) -> Path:
    path = Path(confined(draft, "draft", DRAFTS))
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    return path


# Nanoseconds, not the ISO second the page shows: a render in the same second
# as the save is not stale.
def _file(path: Path, fmt: str, draft_ns: int) -> RenderedFile:
    if not path.is_file():
        return RenderedFile(format=fmt, path=None, size=None, modified=None, stale=False)
    stat = path.stat()
    return RenderedFile(
        format=fmt,
        path=draft_relpath(path),
        size=stat.st_size,
        modified=iso_at(path),
        stale=stat.st_mtime_ns < draft_ns,
    )


def _files(draft: str) -> RenderedFiles:
    path = _draft(draft)
    folder = rendered_folder(path)
    draft_ns = path.stat().st_mtime_ns
    files = [_file(folder / f"{path.stem}.{fmt}", fmt, draft_ns) for fmt in FORMATS]
    return RenderedFiles(
        draft=draft,
        folder=draft_relpath(folder),
        draft_modified=iso_at(path),
        files=files,
        stale=any(entry["stale"] for entry in files),
    )


def _markdown(draft: str) -> RenderedMarkdown:
    path = _draft(draft)
    found = rendered_folder(path) / f"{path.stem}.md"
    if not found.is_file():
        raise NotFound(f"No rendered Markdown for {draft}.")
    text = with_math(path, found.read_text(encoding="utf-8"))
    return RenderedMarkdown(path=draft_relpath(found), text=text)


async def rendered_files(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _files, draft))


async def rendered_markdown(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _markdown, draft))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/rendered", rendered_files, methods=["GET"], response_model=None)
    app.add_api_route(
        "/api/draft/rendered/markdown", rendered_markdown, methods=["GET"], response_model=None
    )
