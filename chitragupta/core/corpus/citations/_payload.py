"""The four views of `corpus citations`, as `--json` and the webapp carry them."""

from typing import Annotated, Literal, TypedDict

from chitragupta.core import results
from chitragupta.core.corpus.citations._around import Around
from chitragupta.core.corpus.citations._fields import Field
from chitragupta.core.corpus.citations._filters import Hidden
from chitragupta.core.corpus.citations._papers import Paper
from chitragupta.core.corpus.citations._presets import Preset
from chitragupta.core.corpus.citations._years import YearRange
from chitragupta.core.envelope import Envelope


class Edge(TypedDict):
    citing: str
    cited: str


class CitationsAbsent(Envelope, results.Noted):
    view: Literal["no_network"]
    path: str
    build: str
    message: str


class CitationsNetwork(Envelope, results.Noted):
    view: Literal["network"]
    papers: list[Paper]
    edges: list[Edge]  # both ends kept
    around: Around | None
    total: int
    hidden_unknown: list[Hidden]
    hidden_unknown_total: int
    fields: list[Field]
    filters: list[str]
    find: str | None
    sort: str
    desc: bool
    presets: list[Preset]
    built: str | None
    stale: bool
    build: str


class CitationsFields(Envelope, results.Noted):
    view: Literal["fields"]
    total: int
    fields: list[Field]
    presets: list[Preset]


class CitationsPaper(Envelope, results.Noted):
    view: Literal["paper"]
    paper: Paper
    cites: list[Paper]
    cited_by: list[Paper]
    estimated_year: YearRange | None
    fields: list[Field]
    advice: list[Annotated[str, results.PRE_RENDERED]]


CitationsPayload = CitationsAbsent | CitationsNetwork | CitationsFields | CitationsPaper
