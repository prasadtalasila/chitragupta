"""The whole topic graph as one payload, which the webapp's topic view
draws. One join of the artefacts the terminal views read, so it cannot
disagree with `--json`."""

from typing import Literal, NotRequired, TypedDict

from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.discover import _data, _origin, _render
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


def build_topic_graph(graph: dict, topic_set: dict, terms: dict) -> dict:
    """Each graph node with its members (citekey, ledger title, score),
    its terms, its linked topics and its `origin` (#742), plus both edge
    lists, the stored hierarchy and the uncovered papers."""
    titles = _titles(topic_set)
    members_by_label = _data.members_of(topic_set)
    # A node the topic set does not know is artefact drift: refuse, as the
    # terminal views do, rather than draw a plausible empty graph.
    strays = [n["label"] for n in graph["topics"] if n["label"] not in members_by_label]
    if strays:
        raise _data.MissingArtefact(
            f"topic_set.json does not know the topics {', '.join(sorted(strays))} -- "
            "the artefacts have drifted; re-run `python -m chitragupta.enrich "
            "--stages converge,topic-graph`."
        )
    topics = [
        {
            "label": node["label"],
            "provenance": node["provenance"],
            **({"analysis": node["analysis"]} if "analysis" in node else {}),
            "terms": terms.get(node["label"], []),
            "members": [
                {
                    "citekey": m["citekey"],
                    "title": titles.get(m["citekey"], ""),
                    "score": m["score"],
                }
                for m in members_by_label[node["label"]]
            ],
            "linked": _render._linked(graph, node["label"]),
        }
        for node in graph["topics"]
    ]
    _origin.annotate(topics)
    return {
        "n_docs": graph["n_docs"],
        "topics": topics,
        "edges_overlap": graph["edges_overlap"],
        "edges_semantic": graph["edges_semantic"],
        "hierarchy": graph["hierarchy"],
        # Papers no topic holds (#717). .get for older artefacts.
        "uncovered": topic_set.get("uncovered", []),
    }


def _titles(topic_set: dict) -> dict:
    citekeys = sorted({m["citekey"] for topic in topic_set["topics"] for m in topic["members"]})
    if not citekeys:
        return {}
    con = _data.read_only_connection()
    try:
        return dict(ledger.rows_for_citekeys(con, "citekey, title", citekeys))
    finally:
        con.close()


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
    served = topic_graph_of(chosen)
    for topic in served["topics"]:
        if "analysis" in topic:
            analysis = topic["analysis"]
            topic["roles"] = {name: _render.role(stats) for name, stats in analysis.items()}
    return TopicGraph(**served)
