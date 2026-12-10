"""A draft's review reports, as paths `GET /api/output` serves, and how many
of them each draft in the dossier list has. Read only: every review run
rewrites its report, so the page never edits one."""

import glob
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.draft.dossier import build_dossier_list, draft_relpath
from chitragupta.core.refusals import NotFound
from chitragupta.core.review._paths import report_dir
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused

KINDS = (
    "agenda",
    "coverage",
    "provenance",
    "support",
    "synthesis",
    "uncited",
    "verbatim",
    "quotation",
)


class ReviewReport(TypedDict):
    kind: str
    md: str | None
    json: str | None
    # The newer of the two files' mtimes, ISO 8601 UTC.
    modified: str | None


class ReviewFiles(TypedDict):
    draft: str
    folder: str
    reports: list[ReviewReport]


class ReviewCount(TypedDict):
    draft: str
    reports: int


class ReviewIndex(TypedDict):
    drafts: list[ReviewCount]


def _modified(paths: list[Path]) -> str | None:
    if not paths:
        return None
    newest = max(path.stat().st_mtime for path in paths)
    return datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _report(folder: Path, draft: str, kind: str) -> ReviewReport:
    md, data = folder / f"{draft}.{kind}.md", folder / f"{draft}.{kind}.json"
    found = [path for path in (md, data) if path.is_file()]
    return ReviewReport(
        kind=kind,
        md=draft_relpath(md) if md in found else None,
        json=draft_relpath(data) if data in found else None,
        modified=_modified(found),
    )


def _kinds(folder: Path, stem: str) -> list[str]:
    pattern = re.compile(rf"{re.escape(stem)}\.([^.]+)\.(?:md|json)")
    found = {
        m.group(1)
        for p in folder.glob(f"{glob.escape(stem)}.*")
        if (m := pattern.fullmatch(p.name))
    }
    return [*KINDS, *sorted(found - set(KINDS))]


def _files(draft: str) -> ReviewFiles:
    path = Path(confined(draft, "draft", DRAFTS))
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    folder = report_dir(path)
    reports = [_report(folder, path.stem, kind) for kind in _kinds(folder, path.stem)]
    return ReviewFiles(draft=draft, folder=draft_relpath(folder), reports=reports)


def _index() -> ReviewIndex:
    drafts = [entry["draft"] for entry in build_dossier_list()["dossiers"] if entry["draft"]]
    counted = [(d, _files(d)["reports"]) for d in drafts]
    return ReviewIndex(
        drafts=[
            ReviewCount(draft=d, reports=sum(1 for r in reports if r["md"] or r["json"]))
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
