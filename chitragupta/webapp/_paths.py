"""Bounds on a route's path and query, checked before the core runs: a
route holds no other logic (#1269)."""

from collections.abc import Collection

from fastapi import Request
from fastapi.responses import JSONResponse

from chitragupta.core.policy.scope import draft_problem

MAX_PATH = 512


def book_problem(path: str) -> str | None:
    parts = path.split("/")
    if "\\" in path or parts[:2] != ["content", "drafts"] or len(parts) < 3:
        return f"`{path}` is not a book under `content/drafts/`."
    if {"", ".", ".."} & set(parts):
        return f"`{path}` has an empty, `.` or `..` part."
    return None


# FastAPI drops a query parameter a route does not declare; these refuse it,
# so `write` or `formats` can never reach a builder that would write.
def refused(
    request: Request,
    allowed: Collection[str],
    *,
    draft: str | None = None,
    book: str | None = None,
) -> JSONResponse | None:
    extra = sorted(set(request.query_params) - set(allowed))
    problem = (
        f"`{extra[0]}` is not a parameter of this route."
        if extra
        else (draft is not None and draft_problem(draft))
        or (book is not None and book_problem(book))
    )
    return JSONResponse({"detail": problem}, status_code=422) if problem else None
