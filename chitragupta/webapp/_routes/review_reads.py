"""The review layer's read views: the aids' reports, never filed. None takes `write`, `formats`,
`accept` or `baseline`; under the read scope the three aids that always file (`provenance`,
`agenda`, `digest`) run with filing off.
"""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import Request
from pydantic import Field

from chitragupta.core.review import _units
from chitragupta.core.review.authorship import build_authorship
from chitragupta.core.review.activity import build_activity
from chitragupta.core.review.agenda import build_agenda
from chitragupta.core.review.citation_coverage import build_coverage
from chitragupta.core.review.citation_provenance import build_provenance
from chitragupta.core.review.citekey_union import build_union
from chitragupta.core.review.candidates import build_candidates
from chitragupta.core.review.results_view import build_results
from chitragupta.core.review.sources import build_sources
from chitragupta.core.review.claim_support import build_support
from chitragupta.core.review.figure_layout import NOT_YET_PRINTED as FIGURE_HIDDEN
from chitragupta.core.review.figure_layout import build_figure
from chitragupta.core.review.quotation import build_quotation
from chitragupta.core.review.reader import build_reader, build_reader_brief
from chitragupta.core.review.uncited_cards import build_uncited_cards
from chitragupta.core.review.uncited_prose import build_uncited
from chitragupta.core.review.verbatim_check._overlap import (
    build_verbatim_locate,
    build_verbatim_overlap,
)
from chitragupta.core.review.verbatim_check._recheck import build_verbatim_recheck
from chitragupta.core.review.verbatim_check._scan_cmd import NOT_YET_PRINTED as SCAN_HIDDEN
from chitragupta.core.review.verbatim_check._scan_cmd import build_verbatim_scan
from chitragupta.core.review.verbatim_cards import build_verbatim_cards
from chitragupta.core.review.verbatim_digest import build_digest
from chitragupta.webapp._paths import confined
from chitragupta.webapp._routes._reads import (
    MAX_COUNT,
    Count,
    Draft,
    Query,
    ReadRoute,
    Many,
    Some,
    Text,
    draft,
    given,
)
from chitragupta.webapp._routes._writes import in_flight
from chitragupta.webapp._routes.profile_cards import CardName

Genre = Literal[tuple(sorted(_units.UNCITED_PROSE))]  # type: ignore[valid-type]
Gap = Annotated[int, Field(ge=0, le=MAX_COUNT)]


# Every review aid's CLI hands its builder `Path(draft)`, which Windows prints with backslashes; a
# route must hand it the same.
def aid_draft(model: Draft) -> Path:
    return Path(draft(model))


class Activity(Query):
    since: Text | None = None
    draft: Text | None = None
    stale: bool = False
    limit: Count | None = None


class Results(Draft):
    aid: Text | None = None


class Overlap(Draft):
    citekey: Text
    n: Count | None = None


class Scan(Draft):
    min_run: Count | None = None
    gap: Gap | None = None
    limit: Count | None = None


class Recheck(Draft):
    baseline: Text


class Locate(Query):
    citekey: Text
    phrases: Some


class Brief(Draft):
    card: CardName
    alone: bool = False


class Coverage(Draft):
    queries: Many = ()
    k: Count | None = None


class Uncited(Draft):
    genre: Genre | None = None


def _drafted(path: str, builder) -> ReadRoute:
    return ReadRoute(path, Draft, builder, lambda q: {"draft": aid_draft(q)})


RECHECK = "/api/review/provenance/recheck"
SUPPORT_WRITE = "/api/review/support/write"
COVERAGE_WRITE = "/api/review/coverage/write"
REFILE = "/api/review/uncited/refile"
SCAN_WRITE = "/api/review/verbatim/scan/write"


# A page must not send one of these again while it runs: the write route drops a duplicate with a
# 503.
def _running(request: Request, arguments: dict) -> dict[str, bool]:
    draft = arguments["draft"]
    return {
        "recheck_running": in_flight(request, RECHECK, draft),
        "support_running": in_flight(request, SUPPORT_WRITE, draft),
    }


def _coverage_running(request: Request, arguments: dict) -> dict[str, bool]:
    return {"coverage_running": in_flight(request, COVERAGE_WRITE, arguments["draft"])}


def _refiling(request: Request, arguments: dict) -> dict[str, bool]:
    return {"refile_running": in_flight(request, REFILE, arguments["draft"])}


def _scanning(request: Request, arguments: dict) -> dict[str, bool]:
    return {"scan_running": in_flight(request, SCAN_WRITE, arguments["draft"])}


ROUTES = (
    ReadRoute(
        "/api/review/activity",
        Activity,
        build_activity,
        lambda q: {"since": q.since, "draft": q.draft, "stale": q.stale, **given(limit=q.limit)},
    ),
    ReadRoute(
        "/api/review/results",
        Results,
        build_results,
        lambda q: {"draft": aid_draft(q), "aid": q.aid},
    ),
    _drafted("/api/review/provenance", build_provenance),
    ReadRoute(
        "/api/review/sources",
        Draft,
        build_sources,
        lambda q: {"draft": aid_draft(q)},
        extra=_running,
    ),
    ReadRoute(
        "/api/review/candidates",
        Draft,
        build_candidates,
        lambda q: {"draft": aid_draft(q)},
        extra=_coverage_running,
    ),
    ReadRoute(
        "/api/review/verbatim/overlap",
        Overlap,
        build_verbatim_overlap,
        lambda q: {"draft": aid_draft(q), "citekey": q.citekey, **given(n=q.n)},
    ),
    ReadRoute(
        "/api/review/verbatim/scan",
        Scan,
        build_verbatim_scan,
        lambda q: {"draft": aid_draft(q), **given(min_run=q.min_run, gap=q.gap, limit=q.limit)},
        SCAN_HIDDEN,
    ),
    ReadRoute(
        "/api/review/verbatim/recheck",
        Recheck,
        build_verbatim_recheck,
        lambda q: {"draft": aid_draft(q), "baseline": confined(q.baseline, "baseline")},
    ),
    ReadRoute(
        "/api/review/verbatim/locate",
        Locate,
        build_verbatim_locate,
        lambda q: {"citekey": q.citekey, "phrases": list(q.phrases)},
    ),
    ReadRoute(
        "/api/review/coverage",
        Coverage,
        build_coverage,
        lambda q: {"draft": aid_draft(q), "queries": list(q.queries or ()), **given(k=q.k)},
    ),
    ReadRoute(
        "/api/review/figure",
        Draft,
        build_figure,
        lambda q: {"draft": aid_draft(q)},
        FIGURE_HIDDEN,
    ),
    ReadRoute(
        "/api/review/uncited",
        Uncited,
        build_uncited,
        lambda q: {"draft": aid_draft(q), "genre": q.genre},
    ),
    ReadRoute(
        "/api/review/uncited-cards",
        Uncited,
        build_uncited_cards,
        lambda q: {"draft": aid_draft(q), "genre": q.genre},
        extra=_refiling,
    ),
    ReadRoute(
        "/api/review/verbatim-cards",
        Draft,
        build_verbatim_cards,
        lambda q: {"draft": aid_draft(q)},
        extra=_scanning,
    ),
    _drafted("/api/review/quotation", build_quotation),
    _drafted("/api/review/support", build_support),
    _drafted("/api/review/union", build_union),
    _drafted("/api/review/authorship", build_authorship),
    _drafted("/api/review/agenda", build_agenda),
    _drafted("/api/review/digest", build_digest),
    _drafted("/api/review/reader", build_reader),
    ReadRoute(
        "/api/review/reader/brief",
        Brief,
        build_reader_brief,
        lambda q: {"draft": aid_draft(q), "card": q.card, "alone": q.alone},
    ),
)
