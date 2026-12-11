"""A draft's review reports, as paths `GET /api/output` serves, and how many
of them each draft in the dossier list has. Read only: every review run
rewrites its report, so the page never edits one."""

from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.dossier import build_dossier_list, draft_relpath
from chitragupta.core.refusals import NotFound
from chitragupta.core.review._paths import report_dir
from chitragupta.core.review._report_files import ReportFile, filed, report_files
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused


class ReviewReport(ReportFile):
    pass


class ReviewFiles(TypedDict):
    draft: str
    folder: str
    reports: list[ReviewReport]


class ReviewCount(TypedDict):
    draft: str
    reports: int
    stale: int


class ReviewIndex(TypedDict):
    drafts: list[ReviewCount]


def _files(draft: str) -> ReviewFiles:
    path = Path(confined(draft, "draft", DRAFTS))
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    return ReviewFiles(
        draft=draft, folder=draft_relpath(report_dir(path)), reports=report_files(path)
    )


def _index() -> ReviewIndex:
    drafts = [entry["draft"] for entry in build_dossier_list()["dossiers"] if entry["draft"]]
    counted = [(d, _files(d)["reports"]) for d in drafts]
    return ReviewIndex(
        drafts=[
            ReviewCount(
                draft=d,
                reports=sum(1 for r in reports if filed(r)),
                stale=sum(1 for r in reports if r["stale"]),
            )
            for d, reports in counted
        ]
    )


async def review_files(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _files, draft))


async def review_index(request: Request) -> JSONResponse:
    refusal = refused(request, ())
    if refusal:
        return refusal
    return JSONResponse(await _executor.call(request, _index))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/review/files", review_files, methods=["GET"], response_model=None)
    app.add_api_route("/api/review/index", review_index, methods=["GET"], response_model=None)
