"""An author profile held against the catalogue: what it names that it may not."""

from collections.abc import Callable, Iterable, Iterator

from chitragupta.core.profile import catalogue as entries
from chitragupta.core.profile._author_profile import (
    MAX_CHOICES,
    MAX_CORE,
    SECTIONS,
    AuthorProfile,
    ProfileFault,
)
from chitragupta.core.profile.catalogue import Catalogue, Technique

_KINDS = {"CS": "a chapter", "SS": "a section", "WS": "a whole work"}


def _unknown(key: str, catalogue: Catalogue) -> str:
    if key in catalogue.mistakes:
        return "is a mistake, which is a check on a draft and cannot be chosen"
    if key in catalogue.shapes:
        return "is a shape; put it under `shape`"
    if key.startswith("X-"):
        return "is not in your techniques.toml, or has a fault there"
    return "is not in the catalogue"


def _forbidden(found: Technique, genre: str) -> str | None:
    if found.fit[genre] != "must not":
        return None
    return f"is forbidden in a {genre} ({found.because})"


def _required(found: Technique, genre: str) -> str | None:
    if found.fit[genre] != "must":
        return None
    return f"cannot be avoided, because a {genre} requires it ({found.because})"


def _named(
    keys: Iterable[str],
    profile: AuthorProfile,
    catalogue: Catalogue,
    seen: set[str],
    barred: Callable[[Technique, str], str | None],
) -> Iterator[ProfileFault]:
    for key in keys:
        found = entries.technique(catalogue, key)
        if found is None:
            yield ProfileFault(key, f"{key} {_unknown(key, catalogue)}.")
            continue
        if found.id in seen:
            stands = f", which stands for {found.id}," if found.id != key else ""
            yield ProfileFault(key, f"{key}{stands} is named twice.")
            continue
        seen.add(found.id)
        for genre in profile.genres:
            if (wrong := barred(found, genre)) is not None:
                yield ProfileFault(key, f"{key} {wrong}.")


def _misplaced(key: str, kind: str, catalogue: Catalogue) -> str | None:
    if key not in catalogue.shapes:
        known = entries.technique(catalogue, key) is not None
        return "is a technique and no shape" if known else "is not in the catalogue"
    if key[:2] == "WS":
        return "is a shape of a whole work, which cannot be chosen yet"
    if key[:2] != kind:
        return f"is a shape of {_KINDS[key[:2]]}, and stands where one of {_KINDS[kind]} belongs"
    return None


def _avoided(profile: AuthorProfile, catalogue: Catalogue) -> set[str]:
    found = (entries.technique(catalogue, each.id) for each in profile.avoids)
    return {each.id for each in found if each}


def _own(
    steps: Iterable[str], genre: str, profile: AuthorProfile, catalogue: Catalogue
) -> Iterator[ProfileFault]:
    """An order that the profile combines itself."""
    alone = profile._replace(genres=(genre,))
    yield from _named(steps, alone, catalogue, set(), _forbidden)
    avoided = _avoided(profile, catalogue)
    for key in dict.fromkeys(steps):
        found = entries.technique(catalogue, key)
        if found and found.id in avoided:
            yield ProfileFault(key, f"{key} is a step of an order, and the profile avoids it.")


def _shape(
    key: str, kind: str, genre: str, profile: AuthorProfile, catalogue: Catalogue
) -> Iterator[ProfileFault]:
    if (wrong := _misplaced(key, kind, catalogue)) is not None:
        yield ProfileFault(key, f"{key} {wrong}.")
        return
    if reasons := entries.unsuited(catalogue, key, genre):
        yield ProfileFault(key, f"{key} does not suit a {genre}: {'; '.join(reasons)}.")
    avoided = _avoided(profile, catalogue)
    for step in dict.fromkeys(each.id for each in entries.steps(catalogue, key)):
        if step in avoided:
            yield ProfileFault(key, f"{key} has the step {step}, which the profile avoids.")


def _shapes(profile: AuthorProfile, catalogue: Catalogue) -> Iterator[ProfileFault]:
    for genre, order in profile.shapes.items():
        if order.chapter:
            yield from _shape(order.chapter, "CS", genre, profile, catalogue)
        for key in dict.fromkeys(order.sections):
            if order.sections.count(key) > 1:
                yield ProfileFault(key, f"{key} is named twice for a {genre}.")
            yield from _shape(key, "SS", genre, profile, catalogue)
        chapter = [key for key in order.chapter_order if key != SECTIONS]
        yield from _own(chapter, genre, profile, catalogue)
        yield from _own(order.section_order, genre, profile, catalogue)


def _counted(profile: AuthorProfile) -> Iterator[ProfileFault]:
    core = sum(each.core for each in profile.prefers)
    if core > MAX_CORE:
        yield ProfileFault("prefers", f"`prefers` has {core} core choices; at most {MAX_CORE}.")
    if len(profile.prefers) > MAX_CHOICES:
        held = len(profile.prefers)
        yield ProfileFault("prefers", f"`prefers` has {held} choices; at most {MAX_CHOICES}.")


def against(profile: AuthorProfile, catalogue: Catalogue) -> list[ProfileFault]:
    seen: set[str] = set()
    preferred = [each.id for each in profile.prefers]
    return [
        *_shapes(profile, catalogue),
        *_counted(profile),
        *_named(preferred, profile, catalogue, seen, _forbidden),
        *_named([each.id for each in profile.avoids], profile, catalogue, seen, _required),
    ]
