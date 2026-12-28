"""The filter over how many papers a topic has."""

from collections.abc import Collection

from chitragupta.core.corpus.discover import _origin
from chitragupta.core.refusals import UsageRefused


def check(minimum: int | None) -> int:
    if minimum is not None and minimum < 1:
        raise UsageRefused("--min-papers must be 1 or more.")
    return minimum or 1


def keep_sized(
    graph: dict, topic_set: dict, minimum: int, always: Collection[str] = ()
) -> tuple[dict, dict]:
    """The labels in `always` stay whatever their size."""
    small = {t["label"] for t in topic_set["topics"] if len(t["members"]) < minimum} - set(always)
    return _origin.without(graph, topic_set, small) if small else (graph, topic_set)
