"""The review layer's tier-2 routes: each aid's report filed beside the draft, as `--write` files
it. No route takes `write` or `accept`: `review agenda --accept` is a person's sign-off, not a
regenerable output.
"""

from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field

from chitragupta.core import review
from chitragupta.core.review.authorship import build_authorship
from chitragupta.core.review.agenda import build_agenda, build_agenda_recheck
from chitragupta.core.review.citation_coverage import build_coverage
from chitragupta.core.review.citation_provenance import build_provenance
from chitragupta.core.review.citekey_union import build_union
from chitragupta.core.review.claim_support import build_support
from chitragupta.core.review.figure_layout import build_figure
from chitragupta.core.review.quotation import build_quotation
from chitragupta.core.review.synthesis import build_synthesis
from chitragupta.core.review.uncited_cards import filed_genre
from chitragupta.core.review.uncited_prose import build_uncited
from chitragupta.core.review.verbatim_check import build_verbatim_scan
from chitragupta.core.review.verbatim_digest import build_digest, build_digest_recheck
from chitragupta.webapp._paths import confined
from chitragupta.webapp._queue import Cost
from chitragupta.webapp._routes._reads import Count, Many, Text, given
from chitragupta.webapp._routes._writes import DraftBody, WriteRoute
from chitragupta.webapp._routes.review_reads import (
    REFILE,
    RECHECK,
    SCAN_WRITE,
    SUPPORT_WRITE,
    Gap,
    Genre,
    aid_draft,
)

Format = Literal[review.FORMATS]  # type: ignore[valid-type]
# A list, or `--formats`' own comma-separated text, read as the CLI reads it.
Formats = Annotated[
    tuple[Format, ...],
    BeforeValidator(
        lambda v: [f.strip() for f in v.split(",") if f.strip()] if isinstance(v, str) else v
    ),
    Field(min_length=1, max_length=len(review.FORMATS)),
]
FILED = "File the report"
FILES = ("written",)
VERBATIM_REFILE = "/api/review/verbatim/refile"
DIGEST = "/api/review/digest"
# Its baseline is usually the filed digest, which the other one rewrites.
DIGEST_RECHECK = "/api/review/digest/baseline"
Unit = Literal["paragraph", "section", "document"]


class Filed(DraftBody):
    formats: Formats | None = None


class Scan(Filed):
    min_run: Count | None = None
    gap: Gap | None = None
    limit: Count | None = None


class Coverage(Filed):
    queries: Many = ()
    k: Count | None = None


class Synthesis(Filed):
    unit: Unit | None = None


class Uncited(Filed):
    genre: Genre | None = None


class Recheck(Filed):
    baseline: Text


# The CLI always hands a builder its formats, parsed from `--formats`.
def _filed(body: Filed) -> dict[str, Any]:
    return {"draft": aid_draft(body), "formats": list(body.formats or review.FORMATS)}


def _written(extra: Callable[[Any], dict[str, Any]] = lambda _: {}) -> Callable[[Any], dict]:
    return lambda body: {**_filed(body), **extra(body), "write": True}


def _recheck(body: Recheck) -> dict[str, Any]:
    return {**_filed(body), "baseline": confined(body.baseline, "baseline")}


# The form asks for the formats last.
def _formats_last(body: type[Filed]) -> tuple[str, ...]:
    return (*(name for name in body.model_fields if name != "formats"), "formats")


# Rendering what is filed takes most of a minute: such a re-file takes a slow place.
def _refiling(aid: str) -> Callable[[Mapping[str, Any]], Cost]:
    def priced(arguments: Mapping[str, Any]) -> Cost:
        renders = len(review.filed_formats(Path(arguments["draft"]), aid)) > 1
        return Cost.SLOW if renders else Cost.QUICK

    return priced


def _write(
    path: str, row: int, builder, body=Filed, extra=lambda _: {}, cost: Cost = Cost.SLOW
) -> WriteRoute:
    return WriteRoute(
        f"/api/review/{path}/write",
        row,
        body,
        builder,
        _written(extra),
        label=FILED,
        order=_formats_last(body),
        files=FILES,
        beside=True,
        cost=cost,
    )


_ROUTES = (
    WriteRoute(
        "/api/review/provenance",
        61,
        Filed,
        build_provenance,
        _filed,
        label=FILED,
        files=FILES,
        beside=True,
        cost=Cost.QUICK,
    ),
    WriteRoute(
        RECHECK,
        61,
        DraftBody,
        build_provenance,
        lambda body: {"draft": aid_draft(body), "recheck": True},
        label="Check the changed sentences",
        files=FILES,
        beside=True,
        cost=Cost.QUICK,
        priced=_refiling("provenance"),
    ),
    WriteRoute(
        SCAN_WRITE,
        64,
        Scan,
        build_verbatim_scan,
        _written(lambda b: given(min_run=b.min_run, gap=b.gap, limit=b.limit)),
        excludes=(VERBATIM_REFILE,),
        label=FILED,
        order=_formats_last(Scan),
        files=FILES,
        beside=True,
        cost=Cost.SLOW,
    ),
    WriteRoute(
        VERBATIM_REFILE,
        64,
        DraftBody,
        build_verbatim_scan,
        lambda body: {"draft": aid_draft(body), "write": True, "lexical": True},
        excludes=(SCAN_WRITE,),
        label="Re-file the verbatim report",
        files=FILES,
        beside=True,
        cost=Cost.QUICK,
        priced=_refiling("verbatim"),
    ),
    _write(
        "coverage",
        68,
        build_coverage,
        Coverage,
        lambda b: {"queries": list(b.queries or ()), **given(k=b.k)},
    ),
    _write(
        "synthesis",
        70,
        build_synthesis,
        Synthesis,
        lambda b: {"unit": b.unit},
        cost=Cost.QUICK,
    ),
    _write("figure", 72, build_figure),
    _write("uncited", 74, build_uncited, Uncited, lambda b: {"genre": b.genre}, cost=Cost.QUICK),
    WriteRoute(
        REFILE,
        74,
        DraftBody,
        build_uncited,
        lambda body: {
            "draft": aid_draft(body),
            "write": True,
            "genre": filed_genre(aid_draft(body)),
            "formats": review.filed_formats(aid_draft(body), "uncited"),
        },
        label="Re-file the uncited report",
        files=FILES,
        beside=True,
        cost=Cost.QUICK,
        priced=_refiling("uncited"),
    ),
    _write("quotation", 76, build_quotation, cost=Cost.QUICK),
    WriteRoute(
        SUPPORT_WRITE,
        78,
        Filed,
        build_support,
        _written(),
        label=FILED,
        files=FILES,
        beside=True,
        cost=Cost.SLOW,
    ),
    _write("union", 80, build_union),
    _write("authorship", 122, build_authorship, cost=Cost.QUICK),
    WriteRoute(
        "/api/review/agenda",
        81,
        Filed,
        build_agenda,
        _filed,
        label=FILED,
        files=FILES,
        beside=True,
        cost=Cost.SLOW,
    ),
    WriteRoute(
        "/api/review/agenda/baseline",
        82,
        Recheck,
        build_agenda_recheck,
        _recheck,
        label="Recheck against a baseline",
        order=_formats_last(Recheck),
        files=FILES,
        cost=Cost.SLOW,
    ),
    WriteRoute(
        DIGEST,
        84,
        Filed,
        build_digest,
        _filed,
        excludes=(DIGEST_RECHECK,),
        label=FILED,
        files=FILES,
        beside=True,
        cost=Cost.SLOW,
    ),
    WriteRoute(
        DIGEST_RECHECK,
        85,
        Recheck,
        build_digest_recheck,
        _recheck,
        excludes=(DIGEST,),
        label="Recheck against a baseline",
        order=_formats_last(Recheck),
        files=FILES,
        cost=Cost.SLOW,
    ),
)
# Two calls with other options would write the same report at once, now that none shares a thread.
ROUTES = tuple(replace(route, excludes=(*route.excludes, route.path)) for route in _ROUTES)
