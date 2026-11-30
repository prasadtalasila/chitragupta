"""The self-contained `discover` views: --why, --groups, --compare.

Pair or set questions that cannot fall back to paper search. `__init__`
owns the dispatch; this module owns what each view does.
"""

from typing import Literal, TypedDict

from chitragupta.core import events
from chitragupta.core.corpus.discover import (
    _absence,
    _clusters,
    _compare,
    _groups,
    _hops,
    _paths,
    _resolve,
)
from chitragupta.core.refusals import NotFound, UsageRefused

NOTED = "discover_note"
SHOWN = "discover_shown"


class DiscoverNote(TypedDict):
    kind: Literal["discover_note"]
    text: str


class DiscoverShown(TypedDict):
    kind: Literal["discover_shown"]
    payload: dict


def note(text: str) -> None:
    # `cli/` prints it as a `note:` line on stdout, and never under --json.
    events.emit(DiscoverNote(kind=NOTED, text=text))


def show(payload: dict) -> dict:
    # Where the view printed before the split: `--out` writes after it.
    events.emit(DiscoverShown(kind=SHOWN, payload=payload))
    return payload


def _resolve_names(phrases, graph, topic_set, terms) -> "tuple[list, list]":
    """Every phrase through the same ladder every view uses; raises
    NotFound when any name resolves nowhere."""
    labels, vias, noted = [], [], set()
    for phrase in phrases:
        resolution = _resolve.resolve(phrase, graph, topic_set, terms)
        # Each note part once (#1023): a failed model degrades every phrase
        # alike. By part, since `resolve` joins notes with "; ".
        parts = resolution.note.split("; ") if resolution.note else []
        fresh = [part for part in parts if part not in noted]
        noted.update(fresh)
        if fresh:
            note("; ".join(fresh))
        if resolution.label is None:
            raise NotFound(f"No topic matched {phrase!r} -- this view needs topics that exist.")
        labels.append(resolution.label)
        vias.append(resolution.via)
    return labels, vias


def own_view(args, graph, topic_set, terms) -> "dict | None":
    """Dispatch to whichever self-contained view was asked for; None
    when none was, so `_run` can carry on to the phrase views."""
    if args.groups is not None:
        return groups_view(args, graph)
    if args.why:
        return why_view(args, graph, topic_set, terms)
    if args.compare:
        return compare_view(args, graph, topic_set, terms)
    if args.clusters:
        return clusters_view(args, graph, topic_set)
    if args.path:
        return path_view(args, graph, topic_set, terms)
    return None


def why_view(args, graph, topic_set, terms) -> dict:
    """The absence verdict's terminal twin (#708)."""
    if args.phrase or args.paper or args.compare:
        raise UsageRefused("--why is its own view: give it two topics and nothing else.")
    labels, vias = _resolve_names(args.why, graph, topic_set, terms)
    if labels[0] == labels[1]:
        raise UsageRefused(
            f"Both phrases resolve to the same topic ({labels[0]}) -- "
            "--why compares two different ones.",
            exit_code=1,
        )
    data = _absence.explain(graph, topic_set, labels[0], labels[1])
    data["resolved_via"] = {"a": vias[0], "b": vias[1]}
    return show({"view": "why", **data})


def groups_view(args, graph) -> dict:
    """The resolution slider as a view (#709): cut the stored tree at
    the distance nearest the target."""
    if args.phrase or args.paper or args.why or args.compare:
        raise UsageRefused("--groups is its own view: give it a target count and nothing else.")
    if args.groups < 1:
        raise UsageRefused("--groups needs a target of at least one group.")
    if not graph["hierarchy"]:
        # As the app hides the slider: no stored hierarchy, nothing to cut.
        raise NotFound(
            "The artefact stores no merge hierarchy, so there is no tree to "
            "cut -- re-run `chitragupta enrich --stages topic-graph`."
        )
    data = _groups.build_groups(graph, args.groups)
    return show({"view": "groups", **data})


def hops_view(args, resolution, graph) -> dict:
    """The ego view's rings as text (#716), riding on a resolved phrase."""
    if args.hops == "all":
        bound = None
    elif args.hops.isdigit() and int(args.hops) >= 1:
        bound = int(args.hops)
    else:
        raise UsageRefused("--hops takes a positive hop count, or 'all'.")
    # `--family` was once silently ignored here, walking the union.
    # None still means both.
    families = [args.family] if args.family else None
    data = _hops.build_hops(graph, resolution.label, bound, families)
    data["resolved_via"] = resolution.via
    return show({"view": "hops", **data})


def clusters_view(args, graph, topic_set) -> dict:
    """The disagreement grid as a view (#712), read from the stored
    partitions; an artefact without them is refused, never recomputed."""
    if args.phrase or args.paper or args.why or args.groups is not None or args.compare:
        raise UsageRefused(
            "--clusters is its own view: give it an --inflation at most and nothing else."
        )
    data = _clusters.build_clusters(graph, topic_set, args.inflation)
    if data is None:
        raise NotFound(
            f"The artefact stores no partition at inflation {args.inflation:g}. "
            "Stored steps run 1.2 to 4.0 by 0.1; an artefact from an older run "
            "stores none at all -- re-run `chitragupta enrich --stages topic-graph`."
        )
    return show({"view": "clusters", **data})


def path_view(args, graph, topic_set, terms) -> dict:
    """One family's path between two topics (#714), walked from the
    stored next-hop matrices. The family flag is required: a fused
    distance over both families is uninterpretable."""
    if args.phrase or args.paper or args.why or args.groups is not None or args.compare:
        raise UsageRefused(
            "--path is its own view: give it two topics, --family, and nothing else."
        )
    if args.family is None:
        raise UsageRefused(
            "--path needs --family overlap or --family semantic -- never one fused weight."
        )
    labels, vias = _resolve_names(args.path, graph, topic_set, terms)
    if labels[0] == labels[1]:
        raise UsageRefused(
            f"Both phrases resolve to the same topic ({labels[0]}) -- "
            "--path walks between two different ones.",
            exit_code=1,
        )
    result = _paths.walk_path(graph, args.family, labels[0], labels[1])
    if result is None:
        raise NotFound(
            "The artefact stores no path matrices -- it predates them; "
            "re-run `chitragupta enrich --stages topic-graph`."
        )
    result["resolved_via"] = {"a": vias[0], "b": vias[1]}
    return show({"view": "path", **result})


def compare_view(args, graph, topic_set, terms) -> dict:
    """Set comparison across named topics (#715), capped honestly."""
    if args.phrase or args.paper or args.why or args.groups is not None:
        raise UsageRefused("--compare is its own view: give it topics and nothing else.")
    if len(args.compare) > _compare.CAP:
        raise UsageRefused(
            f"--compare reads best under {_compare.CAP + 1} topics; "
            f"{len(args.compare)} were given. Ask in smaller sets."
        )
    labels, vias = _resolve_names(args.compare, graph, topic_set, terms)
    distinct = list(dict.fromkeys(labels))
    if len(distinct) < 2:
        raise UsageRefused(
            "The phrases resolve to fewer than two distinct topics -- "
            "--compare needs at least two.",
            exit_code=1,
        )
    data = _compare.build_compare(distinct, graph, topic_set)
    data["resolved_via"] = dict(zip(labels, vias))
    return show({"view": "compare", **data})
