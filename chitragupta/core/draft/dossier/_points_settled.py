"""The author's answers about possible rewordings, in `skeleton-settled.json`.

An answer is keyed by both texts, so it stops applying when either changes.
"""

import json
from collections.abc import Collection
from pathlib import Path
from typing import get_args

from chitragupta.core._journal_steps import write_draft_file
from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.draft.dossier._points_compare import Settled
from chitragupta.core.refusals import NotFound, UsageRefused

SETTLED_JSON = "skeleton-settled.json"
ANSWERS = get_args(Settled)


def read_settled(dossier: Path) -> dict[str, Settled]:
    path = dossier / SETTLED_JSON
    if not path.is_file():
        return {}
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
        if any(answer not in ANSWERS for answer in held.values()):
            raise ValueError("an answer is neither `same` nor `cut`")
    except (ValueError, AttributeError, TypeError) as error:
        raise DossierError(f"{path} does not hold the author's answers: {error}") from error
    return held


def answers(given: list[str]) -> dict[str, Settled]:
    """`given` alternates an id and its answer."""
    found = dict(zip(given[::2], given[1::2]))
    if len(given) % 2 or any(answer not in ANSWERS for answer in found.values()):
        raise UsageRefused("--settle takes an id, then `same` or `cut`.")
    return found


def record(dossier: Path, given: dict[str, Settled], asked: Collection[str]) -> None:
    unknown = [one for one in given if one not in asked]
    if unknown:
        raise NotFound(
            f"No possible rewording has the id {unknown[0]}: `dossier points` lists each with its "
            "own, which changes when either text does. Nothing was settled."
        )
    held = read_settled(dossier) | given
    text = json.dumps(held, indent=2, sort_keys=True) + "\n"
    write_draft_file("The settled rewording", dossier / SETTLED_JSON, text)
