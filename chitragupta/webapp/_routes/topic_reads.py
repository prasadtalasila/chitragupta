"""`corpus discover`'s read views: every view but the three that write a file."""

from typing import Annotated, Literal

from pydantic import Field

from chitragupta.core.corpus.discover import NOT_YET_PRINTED, build_discover
from chitragupta.webapp._routes._reads import Count, Many, Query, ReadRoute, Text, given

MAX_INFLATION = 100.0

Pair = Annotated[tuple[Text, ...], Field(min_length=2, max_length=2)]
Family = Literal["overlap", "semantic"]


class Discover(Query):
    phrase: Many = ()
    paper: Text | None = None
    why: Pair = ()
    groups: Count | None = None
    compare: Many = ()
    hops: Text | None = None
    clusters: bool = False
    inflation: Annotated[float, Field(gt=0, le=MAX_INFLATION)] | None = None
    path: Pair = ()
    family: Family | None = None
    k: Count | None = None
    origins: Text | None = None
    min_papers: int | None = None
    around: Many = ()
    steps: Text | None = None
    limit: int | None = None


def _arguments(q: Discover) -> dict:
    return {
        "phrase": q.phrase,
        "clusters": q.clusters,
        **given(
            paper=q.paper,
            why=q.why or None,
            groups=q.groups,
            compare=q.compare or None,
            hops=q.hops,
            inflation=q.inflation,
            path=q.path or None,
            family=q.family,
            k=q.k,
            origins=q.origins,
            min_papers=q.min_papers,
            around=q.around or None,
            steps=q.steps,
            limit=q.limit,
        ),
    }


ROUTES = (ReadRoute("/api/corpus/discover", Discover, build_discover, _arguments, NOT_YET_PRINTED),)
