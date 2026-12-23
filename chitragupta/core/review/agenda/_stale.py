"""An item whose draft span is gone is dropped and reported, never relocated: `agenda-reviser` would
otherwise apply a repair aimed at text that no longer exists, overwriting the human's edit. Never
relocate by similarity.

The check is that the exact draft text the finding came from is no longer present. `Item.span` is
None for a class that carries no exact substring, which is never refused; `recorded-but-uncited`
names a citekey the draft does not cite, so a containment check would always fire. Dropping an item
lowers a bare run's `objective_class_count`, so an author's edit can read as progress there;
`--baseline` is unaffected.
"""

from chitragupta.core.review.agenda._payload import StaleSpan

REFUSAL = "the draft text this finding was derived from is no longer present"


def partition(draft_text: str, items: list) -> tuple[list, list]:
    """Order preserved."""
    live, refused = [], []
    for item in items:
        stale = item.span is not None and item.span not in draft_text
        (refused if stale else live).append(item)
    return live, refused


def stale_dicts(refused: list) -> list[StaleSpan]:
    """Narrower than `_render._item_dict` so refusals never read as worklist entries; no `detail`
    since there is no repair.
    """
    return [
        {
            "id": item.id,
            "class": item.cls,
            "section": item.section,
            "summary": item.summary,
            "refused": REFUSAL,
        }
        for item in refused
    ]


def stale_lines(refused: list) -> list[str]:
    """Nothing when there are none: an empty section would read as an assurance."""
    if not refused:
        return []
    lines = [
        "## Refused as stale",
        "",
        f"Dropped from the worklist, not repaired -- {REFUSAL}. Each is",
        "re-derived on the next run against the current text.",
        "",
    ]
    for item in refused:
        section = f" ({item.section})" if item.section else ""
        lines.append(f"- `{item.id}` [{item.cls}]{section}: {item.summary}")
    lines.append("")
    return lines
