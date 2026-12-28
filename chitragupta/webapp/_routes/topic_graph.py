"""The whole topic graph the topic view draws, which no CLI leaf prints. Read-only."""

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from chitragupta.core.corpus.discover._graph import read_topic_graph
from chitragupta.core.policy import scope
from chitragupta.core.policy.scope import READ
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import MAX_PATH, refused

PATH = "/api/corpus/discover/graph"

Origins = Annotated[str | None, Query(min_length=1, max_length=MAX_PATH)]


async def topic_graph(
    request: Request, origins: Origins = None, min_papers: int | None = None
) -> JSONResponse:
    refusal = refused(request, ("origins", "min_papers"))
    if refusal:
        return refusal
    return JSONResponse(
        await _executor.call(request, scope.run, READ, read_topic_graph, origins, min_papers)
    )


def add(app: FastAPI) -> None:
    app.add_api_route(PATH, topic_graph, methods=["GET"], response_model=None)
