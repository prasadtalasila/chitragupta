"""Who wrote each unit of a draft: a journal of steps and a label sidecar.

docs/AUTHORSHIP.md owns the formats and the rules. Nothing here is
written into the draft, and nothing here decides or gates anything.
"""

from chitragupta.core.draft.authorship._carry import Carried, carrying, undoing
from chitragupta.core.draft.authorship._read import Labelled, labelled
from chitragupta.core.draft.authorship._record import (
    Run,
    at_snapshot,
    drain,
    finish,
    joined,
    person_step,
    saved,
    start,
)
from chitragupta.core.draft.authorship._store import PERSON

__all__ = [
    "PERSON",
    "Carried",
    "Labelled",
    "Run",
    "at_snapshot",
    "carrying",
    "drain",
    "finish",
    "joined",
    "labelled",
    "person_step",
    "saved",
    "start",
    "undoing",
]
