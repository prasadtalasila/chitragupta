"""One parsed paper's passages, summary and figures. Read-only. The key is a query parameter, never
a path one, so the router cannot decode or split it and `citekey_problem` stays its one validator.
"""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from chitragupta.core.corpus.paper_pdf import build_pdf
from chitragupta.core.draft.draft_figures import FigureRecord, build_figures
from chitragupta.core.draft.draft_figures import figures as indexed_figures
from chitragupta.core.draft.paper_passages import build_paper
from chitragupta.core.draft.tldr import NOT_YET_PRINTED, build_tldr_show
from chitragupta.core.policy import scope
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import NotFound, Refusal
from chitragupta.core.results import ENVELOPE_KEYS, printed
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import MAX_PATH, refused
from chitragupta.webapp._routes.draft_figure import MAX_BYTES, MEDIA

MAX_CITEKEY = 512

Citekey = Annotated[str, Query(min_length=1, max_length=MAX_CITEKEY)]


async def read_paper(request: Request, citekey: Citekey) -> JSONResponse:
    payload = await _executor.call(request, scope.run, READ, build_paper, citekey)
    # The page relies on this shape: no envelope.
    return JSONResponse(printed(payload, ENVELOPE_KEYS))


async def tldr_show(request: Request, citekey: Citekey) -> JSONResponse:
    payload = await _executor.call(request, build_tldr_show, citekey, write_scope=READ)
    return JSONResponse(printed(payload, NOT_YET_PRINTED))


async def figures(request: Request, citekey: Citekey) -> JSONResponse:
    return JSONResponse(await _executor.call(request, build_figures, citekey, write_scope=READ))


# The name is looked up in the paper's own index and never joined to a path here, so a request
# cannot choose a file.
def _image(citekey: str, image: str, records: list[FigureRecord]) -> Path:
    found = next((record["image_path"] for record in records if record["image"] == image), None)
    if found is None:
        raise NotFound(f"{citekey} has no figure image {image}.")
    path = Path(found)
    if not MEDIA.get(path.suffix.lower(), "").startswith("image/"):
        raise Refusal(f"`{image}` is not an image.")
    if not path.is_file():
        raise NotFound(f"The file of the figure image {image} is missing.")
    if path.stat().st_size > MAX_BYTES:
        raise Refusal(f"`{image}` is larger than 10 MB.")
    return path


async def figure_image(
    request: Request,
    citekey: Citekey,
    image: Annotated[str, Query(min_length=1, max_length=MAX_PATH + MAX_CITEKEY)],
) -> Response:
    refusal = refused(request, ("citekey", "image"))
    if refusal:
        return refusal
    try:
        records, reason = await _executor.call(request, scope.run, READ, indexed_figures, citekey)
    except KeyError as exc:
        raise NotFound(exc.args[0]) from exc
    if records is None:
        raise NotFound(str(reason))
    path = _image(citekey, image, records)
    return FileResponse(path, media_type=MEDIA[path.suffix.lower()])


async def pdf(request: Request, citekey: Citekey) -> Response:
    refusal = refused(request, ("citekey",))
    if refusal:
        return refusal
    found = await _executor.call(request, build_pdf, citekey, write_scope=READ)
    if found["path"] is None:
        raise NotFound(str(found["reason"]))
    return FileResponse(found["path"], media_type="application/pdf")


def add(app: FastAPI) -> None:
    app.add_api_route("/api/paper", read_paper, methods=["GET"], response_model=None)
    app.add_api_route("/api/paper/figure", figure_image, methods=["GET"], response_model=None)
    app.add_api_route("/api/paper/pdf", pdf, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/tldr/show", tldr_show, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/figures", figures, methods=["GET"], response_model=None)
