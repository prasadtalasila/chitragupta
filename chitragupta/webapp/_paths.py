"""Bounds on a route's path and query, checked before the core runs: a
route holds no other logic (#1269)."""

import os
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import Path

from fastapi import Request
from fastapi.responses import JSONResponse

from chitragupta.core import config
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.refusals import OutsideProject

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


@dataclass(frozen=True)
class Area:
    name: str
    roots: Callable[[], tuple[Path, ...]]


PROJECT = Area("the project", lambda: (config.PROJECT_ROOT,))
# Tier 2 writes only files rebuilt from inputs the person owns, so an output
# path from the browser can never name a draft, a dossier or the config.
OUTPUTS = Area("the rendered and review folders", lambda: (config.RENDERED_DIR, config.REVIEW_DIR))
RENDERED = Area("the rendered folder", lambda: (config.RENDERED_DIR,))
DOSSIERS = Area("the dossiers folder", lambda: (config.DOSSIERS_DIR,))
DRAFTS = Area("the drafts folder", lambda: (config.DRAFTS_DIR,))


def _inside(joined: str, within: Area) -> bool:
    try:
        return any(config.resolves_inside(Path(joined), root) for root in within.roots())
    except (OSError, ValueError):
        return False


# The core resolves a relative path against the working directory, which the
# server never moves: the check is made on the root-joined path, and the
# builder gets that same path as seen from where it will resolve it.
def confined(value: str, field: str, within: Area = PROJECT) -> str:
    joined = os.path.normpath(config.PROJECT_ROOT / value)
    if not _inside(joined, within):
        raise OutsideProject(f"`{field}` resolves outside {within.name}.")
    try:
        return Path(os.path.relpath(joined, os.getcwd())).as_posix()
    except ValueError:  # another Windows drive: no relative path exists
        return joined


# A job's subject is what the page knows the book by, so it is read from the
# project root and not from the directory the server happens to run in.
def project_relative(value: str) -> str:
    joined = os.path.normpath(config.PROJECT_ROOT / value)
    return Path(os.path.relpath(joined, config.PROJECT_ROOT)).as_posix()


# Only the parts below the root are looked at, so a project whose root sits
# behind a symlink still works; `value` is as `confined` returns it.
def unlinked(value: str, field: str) -> None:
    joined = Path(os.path.abspath(value))
    found = config.PROJECT_ROOT
    for root in (Path(os.path.abspath(found)), Path(os.path.realpath(found))):
        if joined.is_relative_to(root):
            break
    else:
        raise OutsideProject(f"`{field}` resolves outside the project.")
    for count in range(len(joined.relative_to(root).parts)):
        if Path(root, *joined.relative_to(root).parts[: count + 1]).is_symlink():
            raise OutsideProject(f"`{field}` passes through a symlink below the project root.")
