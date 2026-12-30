"""`Item`, the worklist-entry type, and the classes an item has."""

from dataclasses import dataclass, field
from typing import get_args

from chitragupta.core.review.agenda._payload import AgendaClass


# In the item-class table's own order (docs/AUTO-IMPROVEMENT.md). Not citing a surfaced paper is
# the common, correct outcome, so it is no class here; `recorded-but-uncited` is an inconsistency
# between dossier and draft.
CLASSES = get_args(AgendaClass)


@dataclass
class Item:
    id: str
    cls: str
    section: str | None
    citekey: str | None
    line: int | None
    unattended: bool
    summary: str
    detail: dict = field(default_factory=dict)
    # The exact draft text this finding came from, or None; never serialised, it lets
    # `_stale.partition` refuse rewritten passages.
    span: str | None = None
