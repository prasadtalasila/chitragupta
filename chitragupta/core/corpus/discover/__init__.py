"""`corpus discover`: read the topic artefacts (docs/TOPIC-DISCOVERY.md). It computes no topic and
no edge: `chitragupta enrich` did that, and `_data`'s refusals name the stage to run when an
artefact is missing.
"""

from collections.abc import Sequence
from types import SimpleNamespace

from chitragupta.core.corpus import retrieval
from chitragupta.core.corpus.retrieval import added as retrieval_added
from chitragupta.core.corpus.retrieval.added import SPELLING
from chitragupta.core.corpus.discover import (
    _around,
    _data,
    _origin,
    _overview,
    _render,
    _resolve,
    _size,
    _walk,
)
from chitragupta.core.corpus.discover._payload import (
    DiscoverAround,
    DiscoverClusters,
    DiscoverCompare,
    DiscoverGroups,
    DiscoverHops,
    DiscoverList,
    DiscoverPaper,
    DiscoverPath,
    DiscoverSearch,
    DiscoverTopic,
    DiscoverWhy,
)
from chitragupta.core.corpus.discover._views import (
    check_one_view,
    hops_view,
    note,
    own_view,
    show,
)
from chitragupta.core import results
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, UsageRefused

NOT_YET_PRINTED = ("out_error",)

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
    | DiscoverAround
)


INVOCATION = Invocation(
    "corpus discover",
    Positional("phrase"),
    Option("paper", "--paper"),
    Option("why", "--why", kind="words"),
    Option("groups", "--groups", kind="int"),
    Option("compare", "--compare", kind="words"),
    Option("hops", "--hops"),
    Flag("clusters", "--clusters"),
    Option("inflation", "--inflation", kind="float", default=2.0),
    Option("path", "--path", kind="words"),
    Option("family", "--family"),
    Option("out", "--out", kind="path"),
    Option("k", "--k", kind="int", default=5),
    Option("origins", "--origins"),
    Option("around", "--around", kind="words"),
    Option("steps", "--steps", default="1"),
    Option("limit", "--limit", kind="int"),
    Option("min_papers", "--min-papers", kind="int"),
)


@results.command(INVOCATION)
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
    origins: str | None = None,
    min_papers: int | None = None,
    around: Sequence[str] | None = None,
    steps: str = "1",
    limit: int | None = None,
) -> DiscoverPayload:
    """Raises `NotFound` (an artefact missing, nothing matched) and `UsageRefused`; a failed `--out`
    write is `out_error`, a verdict.
    """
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
        origins=origins,
        min_papers=_size.check(min_papers),
        around=around or None,
        steps=steps,
        limit=limit,
    )
    check_one_view(args)
    try:
        chosen = _origin.parse(origins)
    except ValueError as bad:
        raise UsageRefused(str(bad), exit_code=1) from bad
    if path and (chosen != set(_origin.CLASSES) or args.min_papers > 1):
        # --path walks stored next-hop matrices indexed over the *whole* graph; a subset cannot be
        # answered without recomputing.
        raise UsageRefused(
            "--path walks the stored next-hop matrices, which are indexed over the "
            "whole graph -- it does not compose with --origins or --min-papers."
        )
    return _run(args, chosen)


def discover_verdict(payload: DiscoverPayload) -> int:
    return 1 if payload.get("out_error") else 0


def _topic_view(args, resolution, graph, topic_set, terms) -> DiscoverTopic:
    label = resolution.label
    data = _render.build_topic(label, graph, topic_set, terms)
    data["resolved_via"] = resolution.via
    # Only a plural hybrid resolution gets a PageRank-ranked neighbourhood; a singular one already
    # has its linked-topics lists.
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
            payload["out_error"] = f"Could not write the overview to {args.out}: {failure}"
    return payload


def _search_view(args, phrase: str, resolved_note, topic_set) -> DiscoverSearch:
    results = retrieval.search(phrase, k=args.k)
    # A hit on a word the caller never typed must say so (#1232).
    added = retrieval.query_terms(phrase)[1]
    retrieval_added.announce([entry for entry in added if entry.source == SPELLING])
    if not results:
        labels = ", ".join(t["label"] for t in topic_set["topics"])
        # A refusal in both modes: a --json caller gets a nonzero exit, never English in the
        # payload.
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
        # With --origins, "in no topic" is usually the filter's doing, so don't send the reader off
        # to re-run enrich.
        if args.origins:
            why = f"none of its topics are of the origins you asked for ({args.origins})"
        elif args.min_papers > 1:
            why = f"each of its topics has fewer than {args.min_papers} papers"
        else:
            why = "is the citekey right, and has the enrich pipeline run since it was synced?"
        raise NotFound(f"{args.paper} is in no topic -- {why}")
    return show({"view": "paper", **data})


def _run(args, origins: set) -> DiscoverPayload:
    # Filters the artefacts, not one view, so every view agrees and a filtered-out topic resolves
    # like an unknown phrase.
    graph, topic_set = _data.load_graph(), _data.load_topic_set()
    args.chosen, args.missing = _around.known(graph, args.around or ())
    graph, topic_set = _origin.keep(graph, topic_set, origins, args.chosen)
    graph, topic_set = _size.keep_sized(graph, topic_set, args.min_papers, args.chosen)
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
        _data.check_fresh(graph, topic_set)
        return hops_view(args, resolution, graph)
    return _topic_view(args, resolution, graph, topic_set, terms)
