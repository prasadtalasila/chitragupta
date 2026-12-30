"""A technique as a TOML table: its form, and what is wrong with one."""

import re
from collections.abc import Mapping
from typing import NamedTuple, cast

from chitragupta.core.profile._fields import (
    GENRES,
    SHIPPED_ID,
    TIERS,
    Check,
    Fault,
    by_genre,
    every,
    line,
    matching,
    one_of,
    table,
)

READERS = ("new to them", "one they know of", "one they work with", "any")
NEEDS = ("nothing", "true material", "standing", "open fiction allowed")
OWN_ID = re.compile(r"X-[a-z0-9]+(-[a-z0-9]+)*")
RULE = re.compile(r"§\d+(\.\d+)?|[TC]\d+")

_WORDS: dict[str, Check] = {"name": line, "does": line, "check": line}
_KINDS: dict[str, Check] = {
    "tier": one_of(*TIERS),
    "reader": one_of(*READERS),
    "needs": one_of(*NEEDS),
}
_RULE = matching(RULE, 'a rule number such as "§4.8" or "T5"')
_REST: dict[str, Check] = {
    "rules": every(_RULE),
    "rules_note": line,
    "strains": every(table({"rule": _RULE}, {"when": line})),
    "fit": by_genre(one_of("must", "may", "must not")),
    "because": line,
}
_SHIPPED = table(_WORDS | _KINDS, _REST)
_OWN = table(_WORDS, _KINDS | _REST)
_ALIAS = table({"name": line, "alias": matching(SHIPPED_ID, 'an id such as "EG1"')}, {})


class Strain(NamedTuple):
    """`when` is "" where the technique always strains the rule."""

    rule: str
    when: str


class Technique(NamedTuple):
    """`fit` holds every genre."""

    id: str
    name: str
    does: str
    check: str
    tier: str
    reader: str
    needs: str
    rules: tuple[str, ...]
    rules_note: str
    strains: tuple[Strain, ...]
    fit: Mapping[str, str]
    because: str


class Alias(NamedTuple):
    id: str
    name: str
    target: str


def _wrong_shipped(id: str, entry: object) -> str | None:
    if not SHIPPED_ID.fullmatch(id):
        return "must have an id of two capital letters and a number"
    if isinstance(entry, dict) and "alias" in entry:
        return _ALIAS(entry)
    return _SHIPPED(entry)


def _wrong_own(id: str, entry: object) -> str | None:
    if not OWN_ID.fullmatch(id):
        return "must start with X-, then small letters, digits and single hyphens"
    wrong = _OWN(entry)
    if wrong is None and "must" in cast(dict, entry).get("fit", {}).values():
        return '`fit` says "must", and only the project\'s rules can demand a technique'
    return wrong


def _wrong(id: str, entry: object, own: bool) -> str | None:
    wrong = (_wrong_own if own else _wrong_shipped)(id, entry)
    if wrong is None and cast(dict, entry).get("fit") and "because" not in cast(dict, entry):
        return "has a `fit` and no `because`"
    return wrong


def _built(id: str, entry: dict) -> Technique | Alias:
    if "alias" in entry:
        return Alias(id, entry["name"], entry["alias"])
    return Technique(
        id=id,
        name=entry["name"],
        does=entry["does"],
        check=entry["check"],
        tier=entry.get("tier", "sensor"),
        reader=entry.get("reader", "any"),
        needs=entry.get("needs", "nothing"),
        rules=tuple(entry.get("rules", ())),
        rules_note=entry.get("rules_note", ""),
        strains=tuple(Strain(s["rule"], s.get("when", "")) for s in entry.get("strains", ())),
        fit=dict.fromkeys(GENRES, "may") | entry.get("fit", {}),
        because=entry.get("because", ""),
    )


def techniques(
    raw: Mapping[str, object], *, own: bool = False
) -> tuple[dict[str, Technique | Alias], list[Fault]]:
    found: dict[str, Technique | Alias] = {}
    faults: list[Fault] = []
    for id, entry in raw.items():
        if (wrong := _wrong(id, entry, own)) is not None:
            faults.append(Fault(id, f"[{id}] {wrong}."))
        else:
            found[id] = _built(id, cast(dict, entry))
    return found, faults
