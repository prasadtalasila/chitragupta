"""`corpus discover`: read the topic artefacts.

The reader half of topic discovery (docs/TOPIC-DISCOVERY.md): one verb,
many views (a topic, a paper's topics, groups, clusters, paths,
comparisons, hop rings, and an extractive overview behind `--out`).
It computes no topic and no edge: `chitragupta enrich` did that, and
`_data`'s refusals name the stage to run when an artefact is missing.
"""

from collections.abc import Sequence
from types import SimpleNamespace
from typing import Literal, NotRequired, TypedDict

from chitragupta.core.draft import retrieval, retrieval_added
from chitragupta.core.draft.retrieval_added import SPELLING
from chitragupta.core.corpus.discover import (
    _data,
    _export,
    _origin,
    _overview,
    _render,
    _resolve,
    _walk,
)
from chitragupta.core.corpus.discover._views import hops_view, note, own_view, show
from chitragupta.core.refusals import NotFound, UsageRefused

# Kept off --json's stdout until slice J prints them (plans/1280-core-split.md,
# F Q2). The search view printed its `note` before the split; the topic view
# did not.
NOT_YET_PRINTED = ("view", "out_error")
NOT_YET_PRINTED_TOPIC = ("note",)


class DiscoverList(TypedDict):
    view: Literal["list"]
    n_docs: int
    topics: list[dict]
    uncovered: list[str]


class DiscoverTopic(TypedDict):
    view: Literal["topic"]
    topic: dict
    members: list[dict]
    linked: dict
    brokerage: NotRequired[dict]
    resolved_via: str
    neighbourhood: NotRequired[list[dict]]
    note: NotRequired[str]
    out_error: NotRequired[str]


class DiscoverSearch(TypedDict):
    view: Literal["search"]
    resolved_via: Literal["search"]
    query: str
    results: list[dict]
    note: NotRequired[str]


class DiscoverPaper(TypedDict):
    view: Literal["paper"]
    citekey: str
    entry: str
    topics: list[dict]


class DiscoverWhy(TypedDict):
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


class DiscoverGroups(TypedDict):
    view: Literal["groups"]
    target: int
    reached: int
    threshold: float
    groups: list[dict]


class DiscoverHops(TypedDict):
    view: Literal["hops"]
    topic: str
    max_hops: int | Literal["all"]
    families: list[str]
    rings: list[dict]
    unreached: int
    resolved_via: str


class DiscoverClusters(TypedDict):
    view: Literal["clusters"]
    inflation: float
    overlap: list
    semantic: list
    semantic_only: list[dict]
    overlap_only: list[dict]
    dropped: int


class DiscoverPath(TypedDict):
    view: Literal["path"]
    labels: list[str] | None
    hops: list[dict]
    family: str
    resolved_via: dict[str, str]


class DiscoverCompare(TypedDict):
    view: Literal["compare"]
    topics: list[str]
    pairs: list[dict]
    intersection: list[str]
    union: int
    bridges: list[dict]
    edges: dict
    resolved_via: dict[str, str]


class DiscoverWritten(TypedDict):
    view: Literal["written"]
    written: str


DiscoverPayload = (
    DiscoverList
    | DiscoverTopic
    | DiscoverSearch
    | DiscoverPaper
    | DiscoverWhy
    | DiscoverGroups
    | DiscoverHops
    | DiscoverClusters
    | DiscoverPath
    | DiscoverCompare
    | DiscoverWritten
)


def build_discover(
    phrase: Sequence[str] = (),
    *,
    paper: str | None = None,
    why: Sequence[str] | None = None,
    groups: int | None = None,
    compare: Sequence[str] | None = None,
    hops: str | None = None,
    clusters: bool = False,
    inflation: float = 2.0,
    path: Sequence[str] | None = None,
    family: str | None = None,
    out: str | None = None,
    k: int = 5,
    html: str | None = None,
    origins: str | None = None,
    app: str | None = None,
) -> DiscoverPayload:
    """`phrase` is the words as given. Emits each `note:` line and then
    the view as events, where they printed before the split. Raises
    `NotFound` (an artefact missing, nothing matched), `UsageRefused` and
    `ExportFailed`; a failed `--out` write is `out_error`, a verdict."""
    args = SimpleNamespace(
        phrase=list(phrase),
        paper=paper,
        why=why,
        groups=groups,
        compare=compare,
        hops=hops,
        clusters=clusters,
        inflation=inflation,
        path=path,
        family=family,
        out=out,
        k=k,
        html=html,
        origins=origins,
        app=app,
    )
    try:
        chosen = _origin.parse(origins)
    except ValueError as bad:
        raise UsageRefused(str(bad), exit_code=1) from bad
    if path and chosen != set(_origin.CLASSES):
        # --path walks stored next-hop matrices indexed over the *whole*
        # graph; a subset cannot be answered without recomputing.
        raise UsageRefused(
            "--path walks the stored next-hop matrices, which are indexed over the "
            "whole graph -- it does not compose with --origins."
        )
    return _run(args, chosen)


def discover_verdict(payload: DiscoverPayload) -> int:
    """1 when `--out` could not be written: the view printed regardless."""
    return 1 if payload.get("out_error") else 0


def _topic_view(args, resolution, graph, topic_set, terms) -> DiscoverTopic:
    label = resolution.label
    data = _render.build_topic(label, graph, topic_set, terms)
    data["resolved_via"] = resolution.via
    # Only a plural hybrid resolution gets a PageRank-ranked
    # neighbourhood; a singular one already has its linked-topics lists.
    if resolution.via == "hybrid" and len(resolution.ranked) > 1:
        data["neighbourhood"] = [
            {"label": node, "score": score}
            for node, score in _walk.personalised_pagerank(graph, resolution.ranked)
        ]
    if resolution.note:
        data["note"] = resolution.note
    payload = show({"view": "topic", **data})
    if args.out:
        quoted = _overview.snippets(_data.members_of(topic_set)[label], graph, label)
        try:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(_overview.build_markdown(data, quoted))
        except OSError as failure:
            # The view already showed; exit 1 naming the path beats a
            # traceback. `cli/` prints it on stderr in both modes.
            payload["out_error"] = f"Could not write the overview to {args.out}: {failure}"
    return payload


def _search_view(args, phrase: str, resolved_note, topic_set) -> DiscoverSearch:
    results = retrieval.search(phrase, k=args.k)
    # Stderr, as `retrieve` does: a hit on a word the caller never typed
    # must say so (#1232). Corrections only, no acronym expansion note.
    added = retrieval.query_terms(phrase)[1]
    retrieval_added.announce([entry for entry in added if entry.source == SPELLING])
    if not results:
        labels = ", ".join(t["label"] for t in topic_set["topics"])
        # A refusal in both modes: a --json caller gets an empty document
        # and a nonzero exit, never English in the payload.
        raise NotFound(
            f"No topic matched {phrase!r} and paper search returned nothing.\n"
            f"Known topics: {labels}"
        )
    data = _render.build_search(phrase, results, topic_set)
    if resolved_note:
        data["note"] = resolved_note
    return show({"view": "search", **data})


def _paper_view(args, topic_set) -> DiscoverPaper:
    data = _render.build_paper(args.paper, topic_set)
    if data is None:
        # With --origins, "in no topic" is usually the filter's doing, so
        # don't send the reader off to re-run enrich.
        why = (
            f"none of its topics are of the origins you asked for ({args.origins})"
            if args.origins
            else "is the citekey right, and has the enrich pipeline run since it was synced?"
        )
        raise NotFound(f"{args.paper} is in no topic -- {why}")
    return show({"view": "paper", **data})


def _run(args, origins: set) -> DiscoverPayload:
    if args.app:
        return _export.app_view(args, origins)

    if args.html:
        return _export.html_view(args, origins)

    # Filters the artefacts, not one view, so every view agrees and a
    # filtered-out topic resolves like an unknown phrase.
    graph, topic_set = _origin.keep(_data.load_graph(), _data.load_topic_set(), origins)
    terms = _data.top_terms(topic_set)

    own = own_view(args, graph, topic_set, terms)
    if own is not None:
        return own

    if args.paper:
        return _paper_view(args, topic_set)

    phrase = " ".join(args.phrase).strip()
    if not phrase:
        return show({"view": "list", **_render.build_list(graph, topic_set, terms)})

    resolution = _resolve.resolve(phrase, graph, topic_set, terms)
    if resolution.note:
        note(resolution.note)
    if resolution.label is None:
        return _search_view(args, phrase, resolution.note, topic_set)
    if args.hops:
        return hops_view(args, resolution, graph)
    return _topic_view(args, resolution, graph, topic_set, terms)
