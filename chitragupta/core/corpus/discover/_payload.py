"""`corpus discover`'s views, one shape each, every one under the envelope."""

from typing import Literal, NotRequired, TypedDict

from chitragupta.core import results
from chitragupta.core.envelope import Envelope


class TopicSummary(TypedDict):
    label: str
    provenance: Literal["seed", "emergent"]
    size: int
    terms: list[str]


class ScoredTopic(TypedDict):
    label: str
    score: float


class TopicMember(TypedDict):
    citekey: str
    score: float
    entry: str
    topics: list[str]


class OverlapLink(TypedDict):
    label: str
    jaccard: float
    overlap_coeff: float
    shared: list[str]


class SemanticLink(TypedDict):
    label: str
    similarity: float
    bridge: list[str]


class LinkedTopics(TypedDict):
    overlap: list[OverlapLink]
    semantic: list[SemanticLink]


class FamilyBrokerage(TypedDict):
    degree: int
    ego_density: float | None
    effective_size: float
    constraint: float | None


class Brokerage(TypedDict):
    overlap: FamilyBrokerage
    semantic: FamilyBrokerage


class SearchHit(TypedDict):
    citekey: str
    title: str | None
    score: float
    snippet: str
    topics: list[ScoredTopic]


class TopicGroup(TypedDict):
    label: str
    members: list[str]


class RingTopic(TypedDict):
    label: str
    via: NotRequired[str]


class HopRing(TypedDict):
    hop: int
    topics: list[RingTopic]


class ClusterPair(TypedDict):
    a: str
    b: str
    shared: int


class PathHop(TypedDict):
    a: str
    b: str
    family: str
    strength: float
    index: int
    evidence: list[str]


class SharedPair(TypedDict):
    a: str
    b: str
    shared: list[str]


class BridgePaper(TypedDict):
    citekey: str
    topics: list[str]
    entry: str


class OverlapEdge(TypedDict):
    a: str
    b: str
    jaccard: float
    overlap_coeff: float
    p_value: float
    shared: list[str]


class SemanticEdge(TypedDict):
    a: str
    b: str
    similarity: float
    bridge: list[str]


class MutualEdges(TypedDict):
    overlap: list[OverlapEdge]
    semantic: list[SemanticEdge]


class DiscoverList(Envelope, results.Noted):
    view: Literal["list"]
    n_docs: int
    topics: list[TopicSummary]
    uncovered: list[str]


class DiscoverTopic(Envelope, results.Noted):
    view: Literal["topic"]
    topic: TopicSummary
    members: list[TopicMember]
    linked: LinkedTopics
    brokerage: NotRequired[Brokerage]
    resolved_via: str
    neighbourhood: NotRequired[list[ScoredTopic]]
    note: NotRequired[str]
    out_error: NotRequired[str]


class DiscoverSearch(Envelope, results.Noted):
    view: Literal["search"]
    resolved_via: Literal["search"]
    query: str
    results: list[SearchHit]
    note: NotRequired[str]


class DiscoverPaper(Envelope, results.Noted):
    view: Literal["paper"]
    citekey: str
    entry: str
    topics: list[ScoredTopic]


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
    says: str
    resolved_via: dict[str, str]


class DiscoverGroups(Envelope, results.Noted):
    view: Literal["groups"]
    target: int
    reached: int
    threshold: float
    groups: list[TopicGroup]


class DiscoverHops(Envelope, results.Noted):
    view: Literal["hops"]
    topic: str
    max_hops: int | Literal["all"]
    families: list[str]
    rings: list[HopRing]
    unreached: int
    resolved_via: str


class DiscoverClusters(Envelope, results.Noted):
    view: Literal["clusters"]
    inflation: float
    overlap: dict[str, list[str]]
    semantic: dict[str, list[str]]
    semantic_only: list[ClusterPair]
    overlap_only: list[ClusterPair]
    dropped: int


class DiscoverPath(Envelope, results.Noted):
    view: Literal["path"]
    labels: list[str] | None
    hops: list[PathHop]
    family: str
    resolved_via: dict[str, str]


class NearTopic(TypedDict):
    label: str
    step: int  # 0 for a chosen topic
    shared: int  # papers shared with the topics one step nearer, added up


class DiscoverAround(Envelope, results.Noted):
    view: Literal["around"]
    chosen: list[str]  # as the graph writes them, in the order asked
    missing: list[str]
    steps: int | Literal["all"]
    families: list[str]
    topics: list[NearTopic]  # the chosen, then nearest first, then most shared, then by label
    total: int  # before the limit
    corpus: int  # topics the filters leave in the whole graph


class DiscoverCompare(Envelope, results.Noted):
    view: Literal["compare"]
    topics: list[str]
    pairs: list[SharedPair]
    intersection: list[str]
    union: int
    bridges: list[BridgePaper]
    edges: MutualEdges
    resolved_via: dict[str, str]
