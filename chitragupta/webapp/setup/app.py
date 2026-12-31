"""The setup server's three routes and its page, behind the webapp's own middleware."""

import threading
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from chitragupta.core.doctor import DoctorCheck
from chitragupta.core.settings import SETTINGS, checks, doctor_report, file, save
from chitragupta.core.settings.commands import ChangeRow, SettingRow, change_rows, row
from chitragupta.webapp import _refusals
from chitragupta.webapp._middleware import NONCE, PAGES, GuardMiddleware

PAGE = "setup.html"
NONCE_SLOT = "__CSP_NONCE__"


class SetupState(TypedDict):
    stamp: str
    settings: list[SettingRow]
    unknown: list[str]


class SetupDoctor(TypedDict):
    checks: list[DoctorCheck]


class SetupReview(TypedDict):
    changes: list[ChangeRow]
    errors: dict[str, str]
    warnings: list[str]
    saved: bool


class Edits(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    edits: dict[str, str]


class Save(Edits):
    stamp: str


def _answer(review: checks.Review, saved: bool) -> SetupReview:
    return SetupReview(
        changes=change_rows(review),
        errors=review.errors,
        warnings=list(review.warnings),
        saved=saved,
    )


def _routes(app: FastAPI, root: Path, done: Callable[[], None]) -> None:
    # Routes run on a thread pool: two saves must not both pass the changed-file check.
    saving = threading.Lock()

    def state() -> SetupState:
        current = file.read(root)
        return SetupState(
            stamp=current.stamp,
            settings=[row(setting, current) for setting in SETTINGS],
            unknown=list(current.unknown),
        )

    def doctor() -> SetupDoctor:
        return SetupDoctor(checks=doctor_report.run(root))

    def review(body: Edits) -> SetupReview:
        return _answer(checks.review(root, file.read(root), body.edits), False)

    def write(body: Save) -> SetupReview:
        with saving:
            written = save.save(root, body.edits, body.stamp)
        done()
        return _answer(written, True)

    app.add_api_route("/api/setup", state, methods=["GET"], response_model=None)
    app.add_api_route("/api/setup/doctor", doctor, methods=["GET"], response_model=None)
    app.add_api_route("/api/setup/review", review, methods=["POST"], response_model=None)
    app.add_api_route("/api/setup/save", write, methods=["POST"], response_model=None)


def build_setup_app(
    *, port: int, token: str, static_dir: Path, root: Path, done: Callable[[], None]
) -> GuardMiddleware:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, debug=False)
    _routes(app, root, done)

    def page(request: Request) -> HTMLResponse:
        html = (static_dir / PAGE).read_text(encoding="utf-8")
        return HTMLResponse(html.replace(NONCE_SLOT, request.scope[NONCE]))

    for path in PAGES:
        app.add_route(path, page, methods=["GET"])
    _refusals.install(app)
    app.mount("/", StaticFiles(directory=static_dir))
    return GuardMiddleware(app, port=port, token=token)
