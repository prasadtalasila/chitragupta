"""`corpus discover`'s views, one shape each, every one under the envelope."""

from typing import Literal, NotRequired

from chitragupta.core import results
from chitragupta.core.envelope import Envelope


class DiscoverList(Envelope, results.Noted):
    view: Literal["list"]
    n_docs: int
    topics: list[dict]
    uncovered: list[str]


class DiscoverTopic(Envelope, results.Noted):
    view: Literal["topic"]
    topic: dict
    members: list[dict]
    linked: dict
    brokerage: NotRequired[dict]
    resolved_via: str
    neighbourhood: NotRequired[list[dict]]
    note: NotRequired[str]
    out_error: NotRequired[str]


class DiscoverSearch(Envelope, results.Noted):
    view: Literal["search"]
    resolved_via: Literal["search"]
    query: str
    results: list[dict]
    note: NotRequired[str]


class DiscoverPaper(Envelope, results.Noted):
    view: Literal["paper"]
    citekey: str
    entry: str
    topics: list[dict]


class DiscoverWhy(Envelope, results.Noted):
    view: Literal["why"]
    a: str
    b: str
    shared: list[str]
    p: float | None
    sizes: dict[str, int]
    docs: int
    drawn: bool
    threshold: float
    verdict: str
    resolved_via: dict[str, str]


class DiscoverGroups(Envelope, results.Noted):
    view: Literal["groups"]
    target: int
    reached: int
    threshold: float
    groups: list[dict]


class DiscoverHops(Envelope, results.Noted):
    view: Literal["hops"]
    topic: str
    max_hops: int | Literal["all"]
    families: list[str]
    rings: list[dict]
    unreached: int
    resolved_via: str


class DiscoverClusters(Envelope, results.Noted):
    view: Literal["clusters"]
    inflation: float
    overlap: list
    semantic: list
    semantic_only: list[dict]
    overlap_only: list[dict]
    dropped: int


class DiscoverPath(Envelope, results.Noted):
    view: Literal["path"]
    labels: list[str] | None
    hops: list[dict]
    family: str
    resolved_via: dict[str, str]


class DiscoverCompare(Envelope, results.Noted):
    view: Literal["compare"]
    topics: list[str]
    pairs: list[dict]
    intersection: list[str]
    union: int
    bridges: list[dict]
    edges: dict
    resolved_via: dict[str, str]


class DiscoverWritten(Envelope, results.Noted):
    view: Literal["written"]
    written: str
