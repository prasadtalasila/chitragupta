"""A shape as a TOML table: an order of techniques, and the genres it does not suit."""

import re
from collections.abc import Mapping
from typing import NamedTuple, cast

from chitragupta.core.profile._fields import (
    SHIPPED_ID,
    Fault,
    by_genre,
    every,
    filled,
    line,
    matching,
    sorted_out,
    table,
)

SHAPE_ID = re.compile(r"(CS|SS|WS)[1-9]\d*")

_form = table(
    {
        "name": line,
        "says": line,
        "steps": filled(every(matching(SHIPPED_ID, 'an id such as "CA1"'))),
        "when": line,
        "costs": line,
    },
    {"unsuited": by_genre(line)},
)


class Shape(NamedTuple):
    """`unsuited` gives a genre its reason, beyond what the steps already forbid."""

    id: str
    name: str
    says: str
    steps: tuple[str, ...]
    when: str
    costs: str
    unsuited: Mapping[str, str]


def _wrong(key: str, entry: object) -> str | None:
    if not SHAPE_ID.fullmatch(key):
        return "must have an id of CS, SS or WS and a number"
    return _form(entry)


def _built(key: str, entry: object) -> Shape:
    given = cast(dict, entry)
    return Shape(**{"unsuited": {}} | given | {"id": key, "steps": tuple(given["steps"])})


def shapes(raw: Mapping[str, object]) -> tuple[dict[str, Shape], list[Fault]]:
    return sorted_out(raw, _wrong, _built)
