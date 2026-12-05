"""The whole topic graph as one payload: the webapp's topic view draws it,
and `--app` ships it as `data.js`. `_page.build_payload` does the join,
so it cannot disagree with `--json`."""

from typing import Literal, NotRequired, TypedDict

from chitragupta.core.corpus.discover import _data, _origin, _page, _render
from chitragupta.core.corpus.discover._payload import (
    Brokerage,
    LinkedTopics,
    OverlapEdge,
    SemanticEdge,
)
from chitragupta.core.refusals import UsageRefused

Origin = Literal["seed", "keyword", "corroborated", "emergent"]
Role = Literal["none", "single", "theme", "bridge"]


class Roles(TypedDict):
    overlap: Role
    semantic: Role


class GraphMember(TypedDict):
    citekey: str
    title: str
    score: float


class GraphTopic(TypedDict):
    label: str
    provenance: Literal["seed", "emergent"]
    analysis: NotRequired[Brokerage]
    roles: NotRequired[Roles]
    terms: list[str]
    members: list[GraphMember]
    linked: LinkedTopics
    origin: Origin


class Merge(TypedDict):
    id: str
    a: str
    b: str
    distance: float


class TopicGraph(TypedDict):
    n_docs: int
    topics: list[GraphTopic]
    edges_overlap: list[OverlapEdge]
    edges_semantic: list[SemanticEdge]
    hierarchy: list[Merge]
    uncovered: list[str]
    origins: list[Origin]


# The stored fields only the standalone app reads: the webapp asks a route instead.
APP_ONLY = ("edges_withheld", "communities", "paths")


def build_topic_graph(graph: dict, topic_set: dict, terms: dict) -> dict:
    """`_page.build_payload` (the join, and its drift refusal) with each
    topic annotated by `origin` from `_origin` (#742)."""
    payload = _page.build_payload(graph, topic_set, terms)
    _origin.annotate(payload["topics"])
    return payload


def topic_graph_of(origins: set) -> dict:
    """The joined graph of the topics `origins` selects. `origins` in the
    payload names the classes that can appear, so a view can disable a
    picker row and say why."""
    graph, topic_set = _origin.keep(_data.load_graph(), _data.load_topic_set(), origins)
    payload = build_topic_graph(graph, topic_set, _data.top_terms(topic_set))
    payload["origins"] = [name for name in _origin.CLASSES if name in _origin.selected(origins)]
    return payload


def read_topic_graph(origins: str | None = None) -> TopicGraph:
    """`GET /api/corpus/discover/graph`: refuses an `origins` the CLI's
    `--origins` refuses, in the same words."""
    try:
        chosen = _origin.parse(origins)
    except ValueError as bad:
        raise UsageRefused(str(bad), exit_code=1) from bad
    payload = topic_graph_of(chosen)
    served = {key: value for key, value in payload.items() if key not in APP_ONLY}
    for topic in served["topics"]:
        if "analysis" in topic:
            analysis = topic["analysis"]
            topic["roles"] = {name: _render.role(stats) for name, stats in analysis.items()}
    return TopicGraph(**served)
