"""Where an agent's comments now are in the saved draft (#1483): the page holds
them, and asks after each load and Save. Reads the draft and writes nothing."""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import Field, StringConstraints

from chitragupta.core.refusals import NotFound
from chitragupta.core.review import feedback
from chitragupta.webapp import _executor
from chitragupta.webapp._paths import DRAFTS, confined
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath

# Several rounds of comments can be held at once; one command prints at most 20.
MAX_HELD = 200

CommentId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}$")]
# The draft's own words, whose line breaks and indents a round's limit does not count.
Quote = Annotated[str, StringConstraints(min_length=1, max_length=2 * feedback.MAX_TEXT)]


class PlaceBody(Body):
    draft: DraftPath
    quotes: Annotated[dict[CommentId, Quote], Field(max_length=MAX_HELD)]


def _place(draft: str, quotes: dict[str, str]) -> feedback.FeedbackPlaced:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No draft at {draft}.")
    return feedback.place(path, quotes)


async def place(request: Request, body: PlaceBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    return JSONResponse(await _executor.call(request, _place, draft, body.quotes))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/review/feedback/place", place, methods=["POST"], response_model=None)
