"""A writer's mistake as a TOML table: a check on a draft, which no profile can choose."""

import re
from collections.abc import Mapping
from typing import NamedTuple, cast

from chitragupta.core.profile._fields import TIERS, Fault, line, one_of, sorted_out, table

MISTAKE_ID = re.compile(r"PF[1-9]\d*")

_form = table(
    {"name": line, "compared": line, "unmet": line, "tier": one_of(*TIERS), "today": line}, {}
)


class Mistake(NamedTuple):
    id: str
    name: str
    compared: str
    unmet: str
    tier: str
    today: str


def _wrong(key: str, entry: object) -> str | None:
    if not MISTAKE_ID.fullmatch(key):
        return "must have an id of PF and a number"
    return _form(entry)


def _built(key: str, entry: object) -> Mistake:
    return Mistake(id=key, **cast(dict, entry))


def mistakes(raw: Mapping[str, object]) -> tuple[dict[str, Mistake], list[Fault]]:
    return sorted_out(raw, _wrong, _built)
