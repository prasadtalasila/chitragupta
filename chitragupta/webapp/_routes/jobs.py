"""The tier-3 routes (#1271): start `corpus sync`, `enrich` or `draft book
assemble` as a child the server owns, find the job again, stream its lines,
stop it. Every argument
the child gets is built from a validated body, never from free text, and a
destructive option needs the page's confirmation."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated, Literal

from fastapi import FastAPI, Path, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import Field, model_validator

from chitragupta.core.corpus.enrich.run import STAGE_ORDER
from chitragupta.webapp import _jobs
from chitragupta.webapp._jobs_buffer import Reader
from chitragupta.webapp._jobs_events import CurrentJob, Lane
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, project_relative
from chitragupta.webapp._routes.book_authored import BookPath
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp.agent.routes import KEEPALIVE, KEEPALIVE_COMMENT, EventStream

JOB_ID = r"^[0-9a-f]{16}$"
Confirmable = Literal["reparse", "remove_stale"]
FLAGS: dict[Confirmable, str] = {"reparse": "--reparse", "remove_stale": "--remove-stale"}
Stage = Literal[tuple(STAGE_ORDER)]  # type: ignore[valid-type]


class SyncBody(Body):
    reparse: bool = False
    remove_stale: bool = False
    confirmed: Annotated[list[Confirmable], Field(max_length=len(FLAGS))] = []

    # The page confirms first, and the server refuses a body it did not.
    @model_validator(mode="after")
    def _every_flag_is_confirmed(self) -> "SyncBody":
        if len(set(self.confirmed)) != len(self.confirmed):
            raise ValueError("`confirmed` names an option twice")
        for name in FLAGS:
            if getattr(self, name) and name not in self.confirmed:
                raise ValueError(f"`{name}` changes what the ledger keeps; confirm it first")
        return self


def sync_options(body: SyncBody) -> list[str]:
    return [flag for name, flag in FLAGS.items() if getattr(body, name)]


class EnrichBody(Body):
    # None runs every stage, as the CLI's default does; an empty list is refused.
    stages: Annotated[list[Stage], Field(min_length=1, max_length=len(STAGE_ORDER))] | None = None
    for_draft: Annotated[str, Field(min_length=1, max_length=MAX_PATH)] | None = None
    target: Literal["host", "docker"] = "host"

    @model_validator(mode="after")
    def _no_stage_twice(self) -> "EnrichBody":
        if self.stages is not None and len(set(self.stages)) != len(self.stages):
            raise ValueError("`stages` names a stage twice")
        return self


# Each value joined to its flag with `=`, so a path that starts with `-` is never an option.
def enrich_options(body: EnrichBody) -> list[str]:
    options = [f"--target={body.target}"]
    if body.stages is not None:
        options.append(f"--stages={','.join(body.stages)}")
    if body.for_draft is not None:
        options.append(f"--for-draft={confined(body.for_draft, 'for_draft')}")
    return options


class AssembleBody(Body):
    book: BookPath
    author: (
        Annotated[str, Field(min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]+$")] | None
    ) = None
    pdf: bool = True
    style: bool = False
    verbatim: bool = False
    # The page's confirmation: a body without it is refused.
    confirmed: Literal[True]


# `=` joins each value to its flag and the book comes last: no value is read as an option.
def assemble_options(body: AssembleBody) -> list[str]:
    options = [f"--author={body.author}"] if body.author else []
    options += [
        flag
        for flag, on in (
            ("--no-pdf", not body.pdf),
            ("--style", body.style),
            ("--verbatim", body.verbatim),
        )
        if on
    ]
    return [*options, confined(body.book, "book", DRAFTS)]


def _runner(request: Request) -> _jobs.JobRunner:
    return request.app.state.jobs


def _reply(job: _jobs.Job | None, status: int = 200) -> JSONResponse:
    return JSONResponse(CurrentJob(job=None if job is None else job.snapshot()), status_code=status)


async def _stream(reader: Reader, keepalive: float) -> AsyncIterator[bytes]:
    while True:
        try:
            data = await asyncio.wait_for(reader.get(), keepalive)
        except TimeoutError:
            # A write to a dead connection is what ends this stream.
            yield KEEPALIVE_COMMENT
            continue
        if data is None:
            return
        yield data


JobId = Annotated[str, Path(pattern=JOB_ID)]
Lanes = Annotated[Lane, Query()]


def add(app: FastAPI) -> None:
    app.state.jobs = _jobs.JobRunner()

    async def start_sync(request: Request, body: SyncBody) -> JSONResponse:
        argv = _jobs.command_for("corpus sync", sync_options(body))
        return _reply(await _runner(request).start("corpus sync", argv), 202)

    async def start_enrich(request: Request, body: EnrichBody) -> JSONResponse:
        argv = _jobs.command_for("enrich", enrich_options(body))
        return _reply(await _runner(request).start("enrich", argv), 202)

    async def start_assemble(request: Request, body: AssembleBody) -> JSONResponse:
        options = assemble_options(body)
        argv = _jobs.command_for("draft book assemble", options)
        job = await _runner(request).start(
            "draft book assemble", argv, subject=project_relative(body.book)
        )
        return _reply(job, 202)

    async def current(request: Request, lane: Lanes = "sync") -> JSONResponse:
        return _reply(_runner(request).slots.get(lane))

    async def events(
        request: Request, job_id: JobId, after: Annotated[int, Query(ge=0)] = 0
    ) -> Response:
        runner = _runner(request)
        job = runner.job(job_id)
        reader = runner.attach(job, after)
        return EventStream(_stream(reader, KEEPALIVE), lambda: job.readers.discard(reader))

    async def cancel(request: Request, job_id: JobId) -> JSONResponse:
        runner = _runner(request)
        job = runner.job(job_id)
        return _reply(job, 202 if runner.cancel(job) else 200)

    for path, endpoint, method in (
        ("/api/corpus/sync", start_sync, "POST"),
        ("/api/enrich", start_enrich, "POST"),
        ("/api/draft/book/assemble", start_assemble, "POST"),
        ("/api/jobs/current", current, "GET"),
        ("/api/jobs/{job_id}/events", events, "GET"),
        ("/api/jobs/{job_id}/cancel", cancel, "POST"),
    ):
        app.add_api_route(path, endpoint, methods=[method], response_model=None)
