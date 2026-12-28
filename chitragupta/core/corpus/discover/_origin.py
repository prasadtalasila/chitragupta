"""Where a topic's phrase came from, and the filter over it (#742). The artefacts record only `seed`
or `emergent`, so the phrase files are read again for four origins: `seed` (human only), `keyword`
(extractor only), `corroborated` (both) and `emergent` (neither).

Selection is a union of predicates, not a partition: `--origins seed` still shows a corroborated
topic, so agreement never hides a hand-written one.
"""

import copy
from collections.abc import Collection

from chitragupta.core import config
from chitragupta.core.corpus import seed_topics

# Most human first; `--help`, the docs table and the Nodes picker follow it.
CLASSES = ("seed", "keyword", "corroborated", "emergent")

# Which selected classes show each origin; the corroborated row is the whole "union of predicates"
# rule.
SHOWN_BY = {
    "seed": {"seed"},
    "keyword": {"keyword"},
    "corroborated": {"seed", "keyword", "corroborated"},
    "emergent": {"emergent"},
}


def parse(value: "str | None") -> set:
    """`None` (no flag) is every class. An empty selection raises, since an empty graph reads as an
    empty corpus rather than a filter.
    """
    if value is None:
        return set(CLASSES)
    chosen = {part.strip().casefold() for part in value.split(",")}
    chosen.discard("")
    unknown = sorted(chosen - set(CLASSES))
    if unknown:
        raise ValueError(
            f"unknown topic origin {', '.join(unknown)} -- "
            f"--origins takes any of: {', '.join(CLASSES)}"
        )
    if not chosen:
        raise ValueError(f"--origins names no class -- give one or more of: {', '.join(CLASSES)}")
    return chosen


def classify(topic: dict, hand: set, extracted: set) -> str:
    """An emergent topic stays emergent: a label colliding with a keyword is coincidence. A seed
    topic in neither file degrades to "seed" rather than refusing. `.get`, since a node with no
    provenance must not crash views that never asked.
    """
    if topic.get("provenance") != "seed":
        return "emergent"
    key = topic["label"].casefold()
    if key in hand:
        return "corroborated" if key in extracted else "seed"
    return "keyword" if key in extracted else "seed"


def annotate(topics: list) -> list:
    """In place; the files are read once per run."""
    hand = {phrase.casefold() for phrase in seed_topics.load()}
    extracted = {phrase.casefold() for phrase in seed_topics.load(config.KEYWORDS_PATH)}
    for topic in topics:
        topic["origin"] = classify(topic, hand, extracted)
    return topics


def selected(origins: set) -> set:
    return {origin for origin in CLASSES if SHOWN_BY[origin] & origins}


def keep(
    graph: dict, topic_set: dict, origins: set, always: Collection[str] = ()
) -> tuple[dict, dict]:
    """The labels in `always` stay whatever their origin."""
    shown = selected(origins)
    topics = annotate(copy.deepcopy(graph["topics"]))
    dropped = {topic["label"] for topic in topics if topic["origin"] not in shown}
    return without(graph, topic_set, dropped - set(always))


def without(graph: dict, topic_set: dict, dropped: Collection[str]) -> tuple[dict, dict]:
    """Both artefacts are filtered in step, since views refuse on drift between them. `uncovered`,
    `edges_withheld` and the hierarchy are left as written: rescaling or recutting would publish
    numbers no stage produced. Copies, so the loaded artefacts are left as read.
    """
    graph = copy.deepcopy(graph)
    topic_set = copy.deepcopy(topic_set)
    dropped = set(dropped)
    # Subtractive: a label the graph does not know is drift the views must still see and refuse on.
    kept = [i for i, t in enumerate(graph["topics"]) if t["label"] not in dropped]
    graph["topics"] = [t for t in graph["topics"] if t["label"] not in dropped]
    for family in ("edges_overlap", "edges_semantic"):
        graph[family] = [e for e in graph[family] if not {e["a"], e["b"]} & dropped]
    topic_set["topics"] = [t for t in topic_set["topics"] if t["label"] not in dropped]
    if dropped:
        _refile_positional(graph, kept)
    return graph, topic_set


def _refile_positional(graph: dict, kept: list) -> None:
    """`communities` is positional, so it is filtered to the kept positions, or every topic would
    silently take another's cluster id. `paths` (next-hop indices whose routes may cross removed
    topics) cannot be repaired without recomputing, so it is dropped.
    """
    for family in graph.get("communities", {}).values():
        for inflation, assignments in family.get("partitions", {}).items():
            family["partitions"][inflation] = [assignments[i] for i in kept]
    graph.pop("paths", None)
