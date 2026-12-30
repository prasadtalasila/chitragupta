"""The reads that keep the answers they gave before they were rows. A new read never goes here: it
is a `ReadRoute` in its layer's module.
"""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from chitragupta.core.draft.book._status_command import build_book_status
from chitragupta.core.draft.dossier import build_dossier_list
from chitragupta.core.draft.dossier._outline import build_dossier_outline
from chitragupta.core.draft.draft_figures import build_figures
from chitragupta.core.draft.retrieve import build_retrieve_search
from chitragupta.core.draft.spec._commands import build_spec_show, build_spec_status
from chitragupta.core.draft.tldr import NOT_YET_PRINTED, build_tldr_show
from chitragupta.core.draft.unit._commands import build_unit_status
from chitragupta.core.review.synthesis import build_synthesis
from chitragupta.webapp._paths import MAX_PATH, confined
from chitragupta.webapp._routes._reads import (
    Book,
    Count,
    Draft,
    LegacyReadRoute,
    Query,
    Text,
    book,
    draft,
)

MAX_CHARS = 2_000


class Search(Query):
    q: Text
    k: Count = 5
    chars: Annotated[int, Field(ge=1, le=MAX_CHARS)] = 500
    unit: Literal["document", "passage"] = "document"
    collection: Annotated[str, StringConstraints(max_length=MAX_PATH)] | None = None


class Citekey(Query):
    citekey: Text


class Outline(Draft):
    check: bool = False


class Synthesis(Draft):
    unit: Literal["paragraph", "section", "document"] | None = None


class SpecStatus(Query):
    book: Text | None = None
    pipeline: bool = False
    all: bool = False


class SpecShow(Book):
    unit: Text | None = None
    text: bool = False


ROUTES = (
    # It never takes `log`, `y_prev` or `origin`: `log` writes a dossier, and without them its only
    # writes are its two index caches.
    LegacyReadRoute(
        "/api/draft/retrieve/search",
        Search,
        build_retrieve_search,
        lambda q: {
            "query": q.q,
            "k": q.k,
            "chars": q.chars,
            "unit": q.unit,
            "collection": q.collection,
        },
        ignores_unknown=True,
        renamed={"q": "query"},
    ),
    LegacyReadRoute(
        "/api/draft/tldr/show",
        Citekey,
        build_tldr_show,
        lambda q: {"citekey": q.citekey},
        NOT_YET_PRINTED,
        ignores_unknown=True,
    ),
    LegacyReadRoute(
        "/api/draft/figures",
        Citekey,
        build_figures,
        lambda q: {"citekey": q.citekey},
        ignores_unknown=True,
    ),
    LegacyReadRoute(
        "/api/draft/dossier/list", Query, build_dossier_list, lambda _: {}, ignores_unknown=True
    ),
    LegacyReadRoute(
        "/api/draft/dossier/outline",
        Outline,
        build_dossier_outline,
        lambda q: {"draft": draft(q), "check": q.check},
    ),
    LegacyReadRoute(
        "/api/review/synthesis",
        Synthesis,
        build_synthesis,
        lambda q: {"draft": Path(draft(q)), "unit": q.unit},
    ),
    LegacyReadRoute(
        "/api/draft/spec/status",
        SpecStatus,
        build_spec_status,
        lambda q: {
            "book": None if q.book is None else confined(q.book, "book"),
            "pipeline": q.pipeline,
            "all_books": q.all,
        },
    ),
    LegacyReadRoute(
        "/api/draft/spec/show",
        SpecShow,
        build_spec_show,
        lambda q: {"book": book(q), "unit": q.unit, "text": q.text},
    ),
    LegacyReadRoute("/api/draft/unit/status", Book, build_unit_status, lambda q: {"book": book(q)}),
    LegacyReadRoute("/api/draft/book/status", Book, build_book_status, lambda q: {"book": book(q)}),
)
