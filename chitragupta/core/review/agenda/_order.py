"""Ordering: class first (the item-class table's own fixed order), then the severity bucket within
that class, then position in the draft. The aids share no severity vocabulary, so ranking within a
class is a per-class lookup.
"""

from chitragupta.core.review.agenda._items import CLASSES, Item

# Worse first.
_VERBATIM_RANK = {"long": 0, "short": 1}

# Worse first.
_PROVENANCE_RANK = {"no support found": 0, "weak": 1}

# Bare-first.
_UNCITED_CLAIM_RANK = {False: 0, True: 1}


def severity_rank(item: Item) -> int | float:
    """Classes with no severity notion rank 0; Vale's `severity` is no documented urgency scale.
    `claim-support` ranks on its raw score, since a bucket would reintroduce the threshold `support`
    refuses to draw.
    """
    if item.cls == "verbatim-run":
        return _VERBATIM_RANK.get(item.detail.get("severity"), 2)
    if item.cls == "unsupported-claim":
        return _PROVENANCE_RANK.get(item.detail.get("band"), 2)
    if item.cls == "claim-support":
        return item.detail.get("score", 1.0)
    if item.cls == "uncited-claim":
        return _UNCITED_CLAIM_RANK.get(item.detail.get("block_cites"), 1)
    return 0


def sort_key(item: Item) -> tuple:
    """Must be a total order, hence `id` last: the earlier keys tie. Lineless items follow the
    positioned ones.
    """
    line = item.line if item.line is not None else 10**9
    return (CLASSES.index(item.cls), severity_rank(item), line, item.citekey or "", item.id)


def sort(items: list[Item]) -> list[Item]:
    return sorted(items, key=sort_key)
