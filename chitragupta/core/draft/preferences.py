"""The style preferences a person accepted, and the ones their recurring choices propose."""

import datetime
from typing import NamedTuple, TypedDict

from chitragupta.core import results
from chitragupta.core.draft._preference_counts import (
    Counted,
    Key,
    Kind,
    Place,
    counted,
    id_of,
    recurring,
    tally,
)
from chitragupta.core.draft._preference_rules import SILENCEABLE
from chitragupta.core.draft._preference_store import Declined, Held, Lists, change, read
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound

# How many more choices bring a declined proposal back.
AGAIN = 5


class ProposalRow(TypedDict):
    id: str
    kind: Kind
    rule: str
    match: str | None
    replacement: str | None
    count: int
    drafts: int
    says: str
    asks: str
    done: str
    places: list[Place]


class PreferenceRow(TypedDict):
    id: str
    kind: Kind
    rule: str
    match: str | None
    replacement: str | None
    count: int
    drafts: int
    date: str
    says: str
    # False for a silence the reports ignore, as its rule is always reported.
    applies: bool


class PreferencesPayload(Envelope, results.Noted):
    proposals: list[ProposalRow]
    preferences: list[PreferenceRow]


class _Words(NamedTuple):
    says: str
    asks: str
    done: str


def _many(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _named(key: Key) -> str:
    return SILENCEABLE[key.rule] if key.match is None else f"“{key.match}”"


def _drafts(one: Counted) -> int:
    return len({place["draft"] for place in one.places})


def _asked(one: Counted) -> _Words:
    key, named = one.key, _named(one.key)
    drafts = _many(_drafts(one), "draft")
    # The choices made: `one.count` is less the opposite ones.
    made = len(one.places)
    times = f"{_many(made, 'time')} in {drafts}."
    if key.match is None:
        return _Words(
            f"You dismissed {_many(made, 'finding')} about {named} in {drafts}.",
            f"Stop reporting {named}?",
            f"No longer reported: {named}.",
        )
    if key.kind == "silence":
        return _Words(
            f"You dismissed {named} {times}",
            f"Stop reporting {named}?",
            f"{named} is no longer reported.",
        )
    if key.replacement:
        return _Words(
            f"You fixed {named} → “{key.replacement}” {times}",
            f"Tell the skills to write “{key.replacement}”?",
            f"The skills will write “{key.replacement}”.",
        )
    return _Words(
        f"You removed {named} {times}",
        f"Tell the skills to leave out {named}?",
        f"The skills will leave out {named}.",
    )


def _applies(key: Key) -> bool:
    return key.kind == "write" or key.rule in SILENCEABLE


def _in_force(key: Key) -> str:
    if not _applies(key):
        return f"No effect: {key.rule} is always reported"
    if key.kind == "silence":
        return f"Not reported: {_named(key)}"
    if key.replacement:
        return f"Write “{key.replacement}”, not {_named(key)}"
    return f"Leave out {_named(key)}"


def _key(held: Held) -> Key:
    match = held.get("match")
    return Key(
        held["kind"],
        held["rule"],
        None if match is None else match.casefold(),
        held.get("replacement", "") if held["kind"] == "write" else None,
    )


def _held(one: Counted) -> Held:
    key = one.key
    held = Held(
        id=id_of(key),
        kind=key.kind,
        rule=key.rule,
        date=datetime.date.today().isoformat(),
        # The choices made, as it is shown; what decides when to ask again is the net.
        count=len(one.places),
        drafts=_drafts(one),
    )
    if key.match is not None:
        held["match"] = key.match
    if key.replacement is not None:
        held["replacement"] = key.replacement
    return held


def _proposals(
    found: dict[Key, Counted], held: list[Held], declined: list[Declined]
) -> list[Counted]:
    back_at = {each["id"]: each["count"] + AGAIN for each in declined}
    every = recurring(found, {_key(each) for each in held})
    return [one for one in every if one.count >= back_at.get(id_of(one.key), 0)]


def _proposed(ident: str, proposals: list[Counted]) -> Counted:
    for one in proposals:
        if id_of(one.key) == ident:
            return one
    raise NotFound(f"There is no proposal {ident}.")


def _declining(ident: str, count: int, declined: list[Declined]) -> list[Declined]:
    now = Declined(id=ident, date=datetime.date.today().isoformat(), count=max(count, 0))
    return [*(each for each in declined if each["id"] != ident), now]


def _replaces(new: Key, old: Key) -> bool:
    return (old.rule, old.match) == (new.rule, new.match)


def _proposal_row(one: Counted) -> ProposalRow:
    words = _asked(one)
    return ProposalRow(
        id=id_of(one.key),
        **one.key._asdict(),
        count=one.count,
        drafts=_drafts(one),
        **words._asdict(),
        places=one.places,
    )


def _preference_row(held: Held) -> PreferenceRow:
    key = _key(held)
    return PreferenceRow(
        id=held["id"],
        **key._asdict(),
        count=held["count"],
        drafts=held["drafts"],
        date=held["date"],
        says=_in_force(key),
        applies=_applies(key),
    )


def _payload(found: dict[Key, Counted]) -> PreferencesPayload:
    held, declined = read()
    return PreferencesPayload(
        proposals=[_proposal_row(one) for one in _proposals(found, held, declined)],
        preferences=[_preference_row(each) for each in held],
    )


@results.command(Invocation("draft preferences list"))
def build_preferences_list() -> PreferencesPayload:
    return _payload(counted())


@results.command(Invocation("draft preferences accept", Positional("id")))
def build_preferences_accept(id: str) -> PreferencesPayload:  # pylint: disable=redefined-builtin
    found = counted()

    def accept(held: list[Held], declined: list[Declined]) -> Lists:
        one = _proposed(id, _proposals(found, held, declined))
        kept = [each for each in held if not _replaces(one.key, _key(each))]
        return [*kept, _held(one)], [each for each in declined if each["id"] != id]

    change(accept)
    return _payload(found)


@results.command(Invocation("draft preferences decline", Positional("id")))
def build_preferences_decline(id: str) -> PreferencesPayload:  # pylint: disable=redefined-builtin
    found = counted()

    def decline(held: list[Held], declined: list[Declined]) -> Lists:
        one = _proposed(id, _proposals(found, held, declined))
        return held, _declining(id, one.count, declined)

    change(decline)
    return _payload(found)


@results.command(Invocation("draft preferences remove", Positional("id")))
def build_preferences_remove(id: str) -> PreferencesPayload:  # pylint: disable=redefined-builtin
    found = counted()

    def remove(held: list[Held], declined: list[Declined]) -> Lists:
        gone = next((each for each in held if each["id"] == id), None)
        if gone is None:
            raise NotFound(f"There is no preference {id}.")
        count = tally(_key(gone), found, {_key(each) for each in held}).count
        return [each for each in held if each["id"] != id], _declining(id, count, declined)

    change(remove)
    return _payload(found)


def wording() -> list[str]:
    """What the skills are told; the writing standards win over each."""
    return [_in_force(_key(each)) for each in read()[0] if each["kind"] == "write"]
