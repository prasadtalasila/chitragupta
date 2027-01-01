"""An author profile as TOML: a named way of writing, chosen from the catalogue."""

from collections.abc import Mapping
from typing import NamedTuple, cast

from chitragupta.core.profile._fields import GENRES, Check, every, filled, line, one_of, table

PROFILE_GENRES = tuple(genre for genre in GENRES if genre != "digest")
PLACES = ("chapter", "section", "anywhere")
SECTIONS = "sections"
MAX_CORE, MAX_CHOICES, MAX_SECTIONS = 5, 25, 2

_UNSUITED = {
    "digest": "a digest's body is the sources' own words, so no profile can shape it",
    "research-paper": "the catalogue has no column for a research paper",
}


class Prefers(NamedTuple):
    id: str
    where: str
    core: bool
    note: str


class Avoids(NamedTuple):
    """`note` says what to do instead."""

    id: str
    note: str


class Order(NamedTuple):
    """Shapes of the catalogue, or steps that the profile combines itself. Empty where it sets none.
    In `chapter_order`, SECTIONS stands for the chapter's sections.
    """

    chapter: str
    sections: tuple[str, ...]
    chapter_order: tuple[str, ...] = ()
    section_order: tuple[str, ...] = ()


class AuthorProfile(NamedTuple):
    title: str
    summary: str
    basis: str
    genres: tuple[str, ...]
    never_say: tuple[str, ...]
    shapes: Mapping[str, Order]
    prefers: tuple[Prefers, ...]
    avoids: tuple[Avoids, ...]


class ProfileFault(NamedTuple):
    """`key` is a key of the file or an id in it, and "" for the whole file."""

    key: str
    text: str


def _genres(value: object) -> str | None:
    if not isinstance(value, list):
        return "must be a list"
    if not value:
        return "must not be empty"
    for genre in value:
        if genre in _UNSUITED:
            return f'names "{genre}": {_UNSUITED[genre]}'
        if genre not in PROFILE_GENRES:
            return f'names "{genre}", which is not a genre here; use {", ".join(PROFILE_GENRES)}'
    return None if len(set(value)) == len(value) else "names a genre twice"


def _flag(value: object) -> str | None:
    return None if isinstance(value, bool) else "must be true or false"


def _few(value: object) -> str | None:
    wrong = filled(every(line))(value)
    if wrong is None and len(cast(list, value)) > MAX_SECTIONS:
        return f"holds at most {MAX_SECTIONS}"
    return wrong


_steps = filled(every(line))
_order = table(
    {}, {"chapter": line, "sections": _few, "chapter_order": _steps, "section_order": _steps}
)
_EITHER = (("chapter", "chapter_order"), ("sections", "section_order"))


def _ordered(given: object) -> str | None:
    if given == {}:
        return "has no order; give `chapter`, `sections`, `chapter_order` or `section_order`"
    if (wrong := _order(given)) is not None:
        return wrong
    both = [pair for pair in _EITHER if set(pair) <= set(cast(dict, given))]
    return f"has `{both[0][0]}` or `{both[0][1]}`, not both" if both else None


def _shapes(value: object) -> str | None:
    if not isinstance(value, dict):
        return "must be a table of genres"
    for genre, given in value.items():
        if (wrong := _ordered(given)) is not None:
            return f'for "{genre}" {wrong}'
    return None


_NEEDED: dict[str, Check] = {
    "title": line,
    "summary": line,
    "genres": _genres,
    "prefers": filled(
        every(table({"id": line}, {"where": one_of(*PLACES), "core": _flag, "note": line}))
    ),
}
_KNOWN: dict[str, Check] = {
    **_NEEDED,
    "basis": line,
    "never_say": every(line),
    "shape": _shapes,
    "avoids": every(table({"id": line}, {"note": line})),
}


def _stray(raw: Mapping[str, object]) -> ProfileFault | None:
    """An order for a genre that the profile does not list."""
    for genre in cast(dict, raw.get("shape", {})):
        if genre not in cast(list, raw["genres"]):
            return ProfileFault("shape", f"`shape` orders {genre}, which `genres` does not list.")
    return None


def _faults(raw: Mapping[str, object]) -> list[ProfileFault]:
    found = []
    for key, value in raw.items():
        if key not in _KNOWN:
            found.append(ProfileFault(key, f"`{key}` is a key that is not known."))
        elif (wrong := _KNOWN[key](value)) is not None:
            found.append(ProfileFault(key, f"`{key}` {wrong}."))
    found += [ProfileFault(key, f"`{key}` is missing.") for key in _NEEDED if key not in raw]
    stray = None if found else _stray(raw)
    return found if stray is None else [stray]


def _prefers(entry: dict) -> Prefers:
    where, core = entry.get("where", "anywhere"), entry.get("core", False)
    return Prefers(entry["id"], where, core, entry.get("note", ""))


def _shape(given: dict) -> Order:
    return Order(
        given.get("chapter", ""),
        tuple(given.get("sections", ())),
        tuple(given.get("chapter_order", ())),
        tuple(given.get("section_order", ())),
    )


def parsed(raw: Mapping[str, object]) -> tuple[AuthorProfile | None, list[ProfileFault]]:
    faults = _faults(raw)
    if faults:
        return None, faults
    given = cast(dict, raw)
    return AuthorProfile(
        title=given["title"],
        summary=given["summary"],
        basis=given.get("basis", ""),
        genres=tuple(given["genres"]),
        never_say=tuple(given.get("never_say", ())),
        shapes={genre: _shape(order) for genre, order in given.get("shape", {}).items()},
        prefers=tuple(_prefers(each) for each in given["prefers"]),
        avoids=tuple(Avoids(each["id"], each.get("note", "")) for each in given.get("avoids", ())),
    ), []
