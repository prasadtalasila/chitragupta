"""`corpus citations`: every view of the optional citation network."""

from typing import Annotated

from pydantic import Field

from chitragupta.core.corpus.citations import build_citations
from chitragupta.webapp._routes._reads import Many, Query, ReadRoute, Text, given

# Above `Many`'s bound: one field's tick list alone can hold 100 values.
MAX_FILTERS = 200


class Citations(Query):
    filter: Annotated[tuple[Text, ...], Field(max_length=MAX_FILTERS)] = ()
    find: Text | None = None
    missing: bool = False
    influential: bool = False
    fields: bool = False
    paper: Text | None = None
    sort: Text | None = None
    desc: bool = False
    around: Many = ()
    direction: Text | None = None
    min_cited_by: int | None = None
    min_cites: int | None = None
    limit: int | None = None


def _arguments(q: Citations) -> dict:
    return {
        "filters": q.filter,
        "missing": q.missing,
        "influential": q.influential,
        "fields": q.fields,
        "desc": q.desc,
        "around": q.around,
        **given(find=q.find, paper=q.paper, sort=q.sort),
        **given(direction=q.direction, limit=q.limit),
        **given(min_cited_by=q.min_cited_by, min_cites=q.min_cites),
    }


ROUTES = (
    ReadRoute(
        "/api/corpus/citations",
        Citations,
        build_citations,
        _arguments,
        renamed={"filter": "filters"},
    ),
)
