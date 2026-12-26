"""A backup file from the author's computer, kept in the project folder once it is checked. It
restores nothing: that asks first, in a route of its own.

The body is counted as it arrives, into a file only this request knows, which is gone however the
request ends.
"""

import asyncio
import contextlib
import functools
from collections.abc import Iterator
from concurrent.futures import Future
from pathlib import Path
from typing import ClassVar, TypedDict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from chitragupta.core.draft.dossier._archive_name import keep_upload, upload_holder
from chitragupta.core.draft.dossier._backups import check_upload
from chitragupta.core.refusals import Conflict, EnvironmentRefused, Refusal
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._guards import BODY_LIMITS, UPLOAD
from chitragupta.webapp._paths import DRAFTS, confined, refused
from chitragupta.webapp._routes._reads import Query, Text, validated
from chitragupta.webapp._routes.draft_authored import DraftPath

LARGE = (
    "The file is larger than 200 MB, the most the webapp takes. In a terminal, "
    "`chitragupta draft dossier restore` takes a file of any size."
)
UNSAVED = "The file could not be saved in the project folder: {why}. Nothing was kept."


class TooLarge(Refusal):
    http_status: ClassVar[int] = 413


class UploadedBackup(TypedDict):
    archive: str


class Sent(Query):
    name: Text
    draft: DraftPath | None = None


@contextlib.contextmanager
def _saving() -> Iterator[None]:
    try:
        yield
    except OSError as error:
        raise EnvironmentRefused(UNSAVED.format(why=error.strerror or error)) from error


async def _receive(request: Request, held: Path) -> None:
    size = 0
    with held.open("xb") as file:
        try:
            async for chunk in request.stream():
                size += len(chunk)
                if size > BODY_LIMITS[UPLOAD]:
                    raise TooLarge(LARGE)
                await asyncio.to_thread(file.write, chunk)
        except ClientDisconnect:
            raise Conflict(_spare.LEFT) from None


def _drop(held: Path, _checked: Future | None = None) -> None:
    held.unlink(missing_ok=True)


async def upload(request: Request) -> JSONResponse:
    refusal = refused(request, Sent.model_fields)
    if refusal:
        return refusal
    sent = validated(request, Sent)
    draft = None if sent.draft is None else confined(sent.draft, "draft", DRAFTS)
    # Here too, though the check asks again: not after 200 MB have been sent.
    _executor.refuse_if_moved(request.app.state.core)
    held = upload_holder()
    check = None
    try:
        with _saving():
            await _receive(request, held)
        check = _spare.begin(request, "upload", check_upload, archive=str(held), draft=draft)
        await _spare.waited(request, check, asyncio.wrap_future(check))
        with _saving():
            kept = await _executor.call(request, keep_upload, str(held), sent.name)
    finally:
        # Windows removes no open file, and a check outlives a page that leaves.
        if check is None:
            _drop(held)
        else:
            check.add_done_callback(functools.partial(_drop, held))
    return JSONResponse(UploadedBackup(archive=kept))


def add(app: FastAPI) -> None:
    app.add_api_route(UPLOAD, upload, methods=["POST"], response_model=None)
