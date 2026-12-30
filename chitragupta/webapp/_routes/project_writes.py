"""The project's tier-2 routes."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from chitragupta.core.corpus.discover import build_discover
from chitragupta.core.figure._look_command import build_figure_look
from chitragupta.webapp._paths import OUTPUTS, confined
from chitragupta.webapp._routes._reads import Count, Many, Some, Text, given
from chitragupta.webapp._routes._writes import Body, WriteRoute

MAX_INFLATION = 100.0
LOOK_FILES = ("look.pdf", "look.png", "page.png", "pdf")

Pair = Annotated[tuple[Text, ...], Field(min_length=2, max_length=2)]


class Look(Body):
    figure: Text


class LookInDraft(Look):
    draft: Text


class Discover(Body):
    out: Text
    phrase: Many = ()
    paper: Text | None = None
    why: Pair | None = None
    groups: Count | None = None
    compare: Some | None = None
    hops: Text | None = None
    clusters: bool = False
    inflation: Annotated[float, Field(gt=0, le=MAX_INFLATION)] | None = None
    path: Pair | None = None
    family: Literal["overlap", "semantic"] | None = None
    k: Count | None = None
    origins: Text | None = None
    min_papers: int | None = None
    around: Some | None = None
    steps: Text | None = None
    limit: int | None = None


def _listed(value: tuple[str, ...] | None) -> list[str] | None:
    return None if value is None else list(value)


def _discover(body: Discover) -> dict:
    out = confined(body.out, "out", OUTPUTS)
    # The core opens the file and makes no folder; a project never rendered has none.
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    return {
        "phrase": list(body.phrase),
        "out": out,
        "clusters": body.clusters,
        **given(
            paper=body.paper,
            why=_listed(body.why),
            groups=body.groups,
            compare=_listed(body.compare),
            hops=body.hops,
            inflation=body.inflation,
            path=_listed(body.path),
            family=body.family,
            k=body.k,
            origins=body.origins,
            min_papers=body.min_papers,
            around=_listed(body.around),
            steps=body.steps,
            limit=body.limit,
        ),
    }


def _figure(body: Look) -> Path:
    return Path(confined(body.figure, "figure"))


ROUTES = (
    WriteRoute(
        "/api/corpus/discover/out",
        7,
        Discover,
        build_discover,
        _discover,
        label="Write the overview",
    ),
    WriteRoute(
        "/api/figure/look",
        94,
        Look,
        build_figure_look,
        lambda b: {"figure": _figure(b)},
        label="Look",
        files=LOOK_FILES,
    ),
    WriteRoute(
        "/api/figure/look/draft",
        95,
        LookInDraft,
        build_figure_look,
        lambda b: {"figure": _figure(b), "draft": Path(confined(b.draft, "draft"))},
        label="Look in the draft",
        files=LOOK_FILES,
    ),
)
