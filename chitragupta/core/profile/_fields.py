"""Checks on the values of one TOML table. Each says what is wrong, or None."""

import re
from collections.abc import Callable, Mapping
from typing import NamedTuple

GENRES = ("survey", "thesis-chapter", "textbook-chapter", "tutorial", "deep-research", "digest")
TIERS = ("validator", "sensor")
BREAKS = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
SHIPPED_ID = re.compile(r"[A-Z]{2}[1-9]\d*")

Check = Callable[[object], str | None]


class Fault(NamedTuple):
    """`id` is "" when the whole file is at fault."""

    id: str
    text: str


def line(value: object) -> str | None:
    if isinstance(value, str) and value.strip() and not BREAKS.search(value):
        return None
    return "must be one line of text"


def one_of(*allowed: str) -> Check:
    said = "must be one of " + ", ".join(f'"{each}"' for each in allowed)
    return lambda value: None if isinstance(value, str) and value in allowed else said


def matching(pattern: re.Pattern[str], what: str) -> Check:
    def check(value: object) -> str | None:
        return None if isinstance(value, str) and pattern.fullmatch(value) else f"must be {what}"

    return check


def every(check: Check) -> Check:
    def checked(value: object) -> str | None:
        if not isinstance(value, list):
            return "must be a list"
        return next((f"entry {at} {wrong}" for at, wrong in _wrongs(value, check)), None)

    return checked


def _wrongs(value: list[object], check: Check) -> list[tuple[int, str]]:
    said = [(at, check(each)) for at, each in enumerate(value, 1)]
    return [(at, wrong) for at, wrong in said if wrong is not None]


def by_genre(check: Check) -> Check:
    def checked(value: object) -> str | None:
        if not isinstance(value, dict):
            return "must be a table of genres"
        for genre, given in value.items():
            if genre not in GENRES:
                return f'names "{genre}", which is not a genre here; use {", ".join(GENRES)}'
            if (wrong := check(given)) is not None:
                return f'for "{genre}" {wrong}'
        return None

    return checked


def table(required: Mapping[str, Check], optional: Mapping[str, Check]) -> Check:
    known = {**required, **optional}

    def checked(value: object) -> str | None:
        if not isinstance(value, dict):
            return "must be a table"
        for key, given in value.items():
            if key not in known:
                return f"has a key that is not known, `{key}`"
            if (wrong := known[key](given)) is not None:
                return f"`{key}` {wrong}"
        missing = [key for key in required if key not in value]
        return f"has no `{missing[0]}`" if missing else None

    return checked


def filled(check: Check) -> Check:
    return lambda value: "must not be empty" if value == [] else check(value)


def sorted_out[Entry](
    raw: Mapping[str, object],
    wrong: Callable[[str, object], str | None],
    built: Callable[[str, object], Entry],
) -> tuple[dict[str, Entry], list[Fault]]:
    found: dict[str, Entry] = {}
    faults: list[Fault] = []
    for key, entry in raw.items():
        if (said := wrong(key, entry)) is not None:
            faults.append(Fault(key, f"[{key}] {said}."))
        else:
            found[key] = built(key, entry)
    return found, faults
