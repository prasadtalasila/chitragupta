"""The self-contained `discover` views: pair or set questions that cannot fall back to paper
search.
"""

from typing import Literal, TypedDict

from chitragupta.core import events
from chitragupta.core.corpus.discover import (
    _absence,
    _around,
    _clusters,
    _compare,
    _data,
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
    # Before `--out` writes.
    events.emit(DiscoverShown(kind=SHOWN, payload=payload))
    return payload


def _resolve_names(phrases, graph, topic_set, terms) -> "tuple[list, list]":
    """Raises NotFound when any name resolves nowhere."""
    labels, vias, noted = [], [], set()
    for phrase in phrases:
        resolution = _resolve.resolve(phrase, graph, topic_set, terms)
        # Each note part once, since a failed model degrades every phrase alike. By part, since
        # `resolve` joins notes with "; ".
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


# In dispatch order; the first one given names itself in the refusal.
_VIEWS = (
    ("groups", "--groups", "give it a target count"),
    ("why", "--why", "give it two topics"),
    ("compare", "--compare", "give it topics"),
    ("clusters", "--clusters", "give it an --inflation at most"),
    ("path", "--path", "give it two topics, --family,"),
    ("around", "--around", "give it topics"),
    ("paper", "--paper", "give it a citekey"),
)


def _given(value) -> bool:
    return value is not None and value is not False


def check_one_view(args) -> None:
    """Before any artefact is read: a flag no view reads would otherwise be dropped in silence."""
    phrase = bool(" ".join(args.phrase).strip())
    given = [(flag, how) for name, flag, how in _VIEWS if _given(getattr(args, name))]
    if len(given) + phrase > 1:
        flag, how = given[0]
        raise UsageRefused(f"{flag} is its own view: {how} and nothing else.")
    if args.hops is not None and not phrase:
        raise UsageRefused("--hops needs a phrase: it rings one topic's neighbourhood.")
    if args.family is not None and not (args.hops or args.path or args.around):
        raise UsageRefused(
            "--family chooses the edges of --hops, --path or --around; give one of them."
        )
    if not args.around and (args.steps != "1" or args.limit is not None):
        raise UsageRefused("--steps and --limit need --around.")
    if args.limit is not None and args.limit < 1:
        raise UsageRefused("--limit must be 1 or more.")
    if args.out is not None and not phrase:
        raise UsageRefused("--out writes a topic's overview; give it a phrase and no other view.")
    if args.k < 1:
        raise UsageRefused("--k must be 1 or more.")


def own_view(args, graph, topic_set, terms) -> "dict | None":
    """None when no such view was asked for."""
    if any(_given(getattr(args, name)) for name, _flag, _how in _VIEWS[:6]):
        _data.check_fresh(graph, topic_set)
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
    if args.around:
        return around_view(args, graph)
    return None


def why_view(args, graph, topic_set, terms) -> dict:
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
    if args.groups < 1:
        raise UsageRefused("--groups needs a target of at least one group.")
    if not graph["hierarchy"]:
        raise NotFound(
            "The artefact stores no merge hierarchy, so there is no tree to "
            "cut -- re-run `chitragupta enrich --stages topic-graph`."
        )
    data = _groups.build_groups(graph, args.groups)
    return show({"view": "groups", **data})


def hops_view(args, resolution, graph) -> dict:
    if args.hops == "all":
        bound = None
    elif args.hops.isdecimal() and int(args.hops) >= 1:
        bound = int(args.hops)
    else:
        raise UsageRefused("--hops takes a positive hop count, or 'all'.")
    families = [args.family] if args.family else None
    data = _hops.build_hops(graph, resolution.label, bound, families)
    data["resolved_via"] = resolution.via
    return show({"view": "hops", **data})


def around_view(args, graph) -> dict:
    data = _around.build_around(
        graph,
        args.chosen,
        args.missing,
        bound=_around.bound_of(args.steps),
        families=[args.family] if args.family else None,
        limit=args.limit,
    )
    return show({"view": "around", **data})


def clusters_view(args, graph, topic_set) -> dict:
    """Read from the stored partitions; an artefact without them is refused, never recomputed."""
    data = _clusters.build_clusters(graph, topic_set, args.inflation)
    if data is None:
        raise NotFound(
            f"The artefact stores no partition at inflation {args.inflation:g}. "
            "Stored steps run 1.2 to 4.0 by 0.1; an artefact from an older run "
            "stores none at all -- re-run `chitragupta enrich --stages topic-graph`."
        )
    return show({"view": "clusters", **data})


def path_view(args, graph, topic_set, terms) -> dict:
    """The family flag is required: a fused distance over both families is uninterpretable."""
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
