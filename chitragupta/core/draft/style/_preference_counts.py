"""Which style choices a person keeps making, counted from the live dossiers' records each time."""

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Iterator
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import _dismissed, fixed as style_fixed
from chitragupta.core.draft._one_line import is_one_line
from chitragupta.core.draft.style._preference_rules import REPORTED, SILENCEABLE

Kind = Literal["silence", "write"]

THRESHOLD = 5
DRAFTS = 2
MATCHES = 3


class Key(NamedTuple):
    kind: Kind
    rule: str
    # Case-folded; None for a whole rule.
    match: str | None
    # None for silence, "" for a removal.
    replacement: str | None


class Place(TypedDict):
    draft: str
    date: str
    sentence: str
    reason: str | None


class Counted(NamedTuple):
    key: Key
    # The net, so it can be lower than `len(places)`.
    count: int
    places: list[Place]


class _Choice(NamedTuple):
    rule: str
    match: str
    # None for a dismissal.
    replacement: str | None
    place: Place


def id_of(key: Key) -> str:
    """Kept in `preferences.json`, so it must not change between versions."""
    return "p" + hashlib.sha256(json.dumps(key).encode("utf-8")).hexdigest()[:7]


def _choices_in(directory: Path) -> Iterator[_Choice]:
    draft = directory.relative_to(config.DOSSIERS_DIR).as_posix()
    for row in _dismissed.read_in(directory).values():
        if row["by"] == "person":
            place = Place(
                draft=draft, date=row["date"], sentence=row["sentence"], reason=row["reason"]
            )
            yield _Choice(row["rule"], row["match"].casefold(), None, place)
    for fix in style_fixed.read_in(directory).values():
        if fix["by"] == "person":
            place = Place(draft=draft, date=fix["date"], sentence=fix["sentence"], reason=None)
            yield _Choice(fix["rule"], fix["match"].casefold(), fix["replacement"], place)


def _fits(choice: _Choice) -> bool:
    """Asked of the case-folded match, which is what is kept and can be the longer."""
    replaced = choice.replacement is None or is_one_line(choice.replacement, 0)
    return is_one_line(choice.rule) and is_one_line(choice.match) and replaced


def _choices() -> list[_Choice]:
    """A dossier with an unreadable table is skipped whole: one table alone lacks the choices that
    cancel the other's.
    """
    found: list[_Choice] = []
    for directory in dossier.all_dossiers():
        if dossier.find_draft(directory) is None:
            continue
        try:
            found += [choice for choice in _choices_in(directory) if _fits(choice)]
        except (OSError, UnicodeDecodeError):
            continue
    return found


def _ordered(places: Iterable[Place]) -> list[Place]:
    by_draft = sorted(places, key=lambda place: place["draft"])
    return sorted(by_draft, key=lambda place: place["date"], reverse=True)


def _key(choice: _Choice) -> Key | None:
    """None for a choice that can teach nothing, though it still counts against the others."""
    if choice.replacement is None:
        taught = choice.rule in SILENCEABLE
        return Key("silence", choice.rule, choice.match, None) if taught else None
    # `scope.md` sets the dialect.
    if choice.replacement in REPORTED or choice.rule.startswith("chitragupta.Dialect"):
        return None
    return Key("write", choice.rule, choice.match, choice.replacement)


def counted() -> dict[Key, Counted]:
    """Words only; `tally` counts a whole rule."""
    choices = _choices()
    made = Counter((choice.rule, choice.match) for choice in choices)
    places: defaultdict[Key, list[Place]] = defaultdict(list)
    for choice in choices:
        key = _key(choice)
        if key is not None:
            places[key].append(choice.place)
    return {
        # Every other choice about the word is an opposite one.
        key: Counted(key, 2 * len(own) - made[key.rule, key.match], _ordered(own))
        for key, own in places.items()
    }


def _reached(one: Counted) -> bool:
    return one.count >= THRESHOLD and len({place["draft"] for place in one.places}) >= DRAFTS


def _whole(rule: str) -> Key:
    return Key("silence", rule, None, None)


def _words(rule: str, found: dict[Key, Counted], held: Collection[Key]) -> list[Counted]:
    """The words a whole rule counts."""
    return [
        one
        for key, one in found.items()
        if key.kind == "silence"
        and key.rule == rule
        and key not in held
        and one.count > 0
        and not _reached(one)
    ]


def tally(key: Key, found: dict[Key, Counted], held: Collection[Key]) -> Counted:
    """A whole rule's own key in `held` changes nothing, so one in force can still be counted."""
    if key.match is not None:
        return found.get(key, Counted(key, 0, []))
    words = _words(key.rule, found, held)
    places = _ordered(place for one in words for place in one.places)
    return Counted(key, sum(one.count for one in words), places)


def _is_held(key: Key, held: Collection[Key]) -> bool:
    return key in held or (key.kind == "silence" and _whole(key.rule) in held)


def recurring(found: dict[Key, Counted], held: Collection[Key]) -> list[Counted]:
    rules = {key.rule for key in found if key.kind == "silence"}
    wide = {_whole(rule) for rule in rules if len(_words(rule, found, held)) >= MATCHES}
    every = [tally(key, found, held) for key in (*found, *wide) if not _is_held(key, held)]
    return sorted(
        (one for one in every if _reached(one)), key=lambda one: (-one.count, id_of(one.key))
    )
