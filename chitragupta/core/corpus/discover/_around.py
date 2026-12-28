"""`discover --around TOPIC...`: the topics within some steps of the chosen ones, nearest first."""

from collections.abc import Sequence

from chitragupta.core.corpus.discover import _hops
from chitragupta.core.refusals import UsageRefused


def bound_of(steps: str) -> int | None:
    """None is every step."""
    if steps == "all":
        return None
    if steps.isdecimal() and int(steps) >= 1:
        return int(steps)
    raise UsageRefused("--steps takes a positive number, or 'all'.")


def known(graph: dict, names: Sequence[str]) -> tuple[list[str], list[str]]:
    """The labels asked for that the graph has, each once and as it writes them, and the rest."""
    labels = {topic["label"].casefold(): topic["label"] for topic in graph["topics"]}
    found = [labels[name.casefold()] for name in names if name.casefold() in labels]
    missing = [name for name in names if name.casefold() not in labels]
    return list(dict.fromkeys(found)), list(dict.fromkeys(missing))


def build_around(  # pylint: disable=too-many-arguments
    graph: dict,
    chosen: Sequence[str],
    missing: Sequence[str],
    *,
    bound: int | None,
    families: list | None,
    limit: int | None,
) -> dict:
    depth = _hops.hops_from(graph, list(chosen), families)
    reached = {label: at for label, at in depth.items() if bound is None or at <= bound}
    shared = _shared(graph, reached)
    linked = sorted(
        set(reached) - set(chosen), key=lambda each: (reached[each], -shared[each], each)
    )
    topics = [
        {"label": label, "step": reached[label], "shared": shared[label]}
        for label in [*chosen, *linked]
    ]
    return {
        "chosen": list(chosen),
        "missing": list(missing),
        "steps": "all" if bound is None else bound,
        "families": families or list(_hops.BOTH),
        "topics": topics if limit is None else topics[: max(limit, len(chosen))],
        "total": len(topics),
        "corpus": len(graph["topics"]),
    }


def _shared(graph: dict, reached: dict[str, int]) -> dict[str, int]:
    counts = dict.fromkeys(reached, 0)
    for edge in graph["edges_overlap"]:
        for label, nearer in ((edge["a"], edge["b"]), (edge["b"], edge["a"])):
            if label in reached and reached.get(nearer) == reached[label] - 1:
                counts[label] += len(edge["shared"])
    return counts


def render_around(data: dict) -> str:
    lines = []
    if data["chosen"]:
        width = max(len(topic["label"]) for topic in data["topics"])
        for topic in data["topics"]:
            shared = f"  {topic['shared']} shared" if topic["step"] else ""
            label = f"{topic['label']:<{width}}" if shared else topic["label"]
            lines.append(f"{topic['step']}  {label}{shared}")
        lines += [
            "",
            f"{len(data['topics'])} of {data['total']} topics around "
            f"{', '.join(data['chosen'])}; {data['corpus']} in the corpus.",
        ]
    if data["missing"]:
        lines.append(f"Not in the graph: {', '.join(data['missing'])}.")
    return "\n".join(lines)
