"""The retrieval the read views run, logged in a draft's dossier, which is the write."""

from typing import Annotated, Literal

from pydantic import Field

from chitragupta.core.draft.retrieve import build_retrieve_evidence, build_retrieve_search
from chitragupta.webapp._paths import DRAFTS, confined
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, dossier_files
from chitragupta.webapp._routes._reads import Count, Text, given
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath

MAX_CHARS = 20_000

Chars = Annotated[int, Field(ge=1, le=MAX_CHARS)]


class Logged(Body):
    query: Text
    log: DraftPath
    chars: Chars | None = None
    origin: Text | None = None


class Search(Logged):
    k: Count | None = None
    unit: Literal["document", "passage"] | None = None
    collection: Text | None = None
    y_prev: Text | None = None
    section: Text | None = None


class Evidence(Logged):
    citekey: Text
    windows: Count | None = None


def _log(body: Logged) -> str:
    return confined(body.log, "log", DRAFTS)


def _said(arguments: dict) -> Confirmation:
    return Confirmation(
        "Log this retrieval?",
        f"This runs the retrieval for {arguments['query']!r} and logs it in "
        f"`{arguments['log']}`'s retrieval.md.",
    )


def _watched(arguments: dict) -> list:
    return dossier_files(arguments["log"])


ROUTES = (
    AuthoredRoute(
        "/api/draft/retrieve/search/log",
        34,
        Search,
        build_retrieve_search,
        lambda b: {
            "query": b.query,
            "log": _log(b),
            **given(
                k=b.k,
                chars=b.chars,
                unit=b.unit,
                collection=b.collection,
                y_prev=b.y_prev,
                origin=b.origin,
                section=b.section,
            ),
        },
        _said,
        _watched,
        label="Search and log",
        order=("query", "log", "k", "chars", "unit", "collection", "y_prev", "origin", "section"),
    ),
    AuthoredRoute(
        "/api/draft/retrieve/evidence/log",
        36,
        Evidence,
        build_retrieve_evidence,
        lambda b: {
            "query": b.query,
            "citekey": b.citekey,
            "log": _log(b),
            **given(chars=b.chars, windows=b.windows, origin=b.origin),
        },
        _said,
        _watched,
        label="Read evidence and log",
        order=("query", "citekey", "log", "chars", "windows", "origin"),
    ),
)
