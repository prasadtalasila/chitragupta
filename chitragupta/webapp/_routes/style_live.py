"""The typing checks of the text in the editor. It reads only, and no command prints it."""

from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import StringConstraints

from chitragupta.core.draft.style.live import build_style_live
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, confined
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.draft_text import MAX_TEXT


class LiveBody(Body):
    draft: DraftPath
    text: Annotated[str, StringConstraints(max_length=MAX_TEXT)]


async def check_live(request: Request, body: LiveBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    found = await _executor.call(request, build_style_live, draft, body.text)
    return JSONResponse({**found, "draft": body.draft})


def add(app: FastAPI) -> None:
    app.add_api_route("/api/draft/style/live", check_live, methods=["POST"], response_model=None)
