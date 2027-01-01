"""The author profiles of a project beside the shipped samples."""

import tomllib
from collections.abc import Mapping, Sequence
from typing import NamedTuple, TypedDict

from chitragupta.core import config, events, results
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.profile import catalogue as entries
from chitragupta.core.profile._author_card import card
from chitragupta.core.profile._author_profile import AuthorProfile, ProfileFault, parsed
from chitragupta.core.profile._profile_check import against
from chitragupta.core.profile._store import NOT_UTF8, Held, Store
from chitragupta.core.profile.catalogue import Catalogue
from chitragupta.core.refusals import OutsideProject, UsageRefused
from chitragupta.core.text_digest import file_digest

STORE = Store(
    noun="author profile",
    verb="profile author",
    suffix=".toml",
    folder=lambda: config.AUTHOR_PROFILES_DIR,
    samples=lambda: config.SAMPLE_PROFILES_DIR,
    reserved={"techniques": "`techniques.toml` holds your own techniques, and is no profile."},
    others=frozenset({"techniques.toml"}),
)


class Usable(NamedTuple):
    name: str
    profile: AuthorProfile
    catalogue: Catalogue


class AuthorRow(TypedDict):
    name: str
    title: str
    summary: str
    genres: list[str]
    sample: bool
    hides_sample: bool
    problems: int


class AuthorProblem(TypedDict):
    """`key` is a key or an id of the file, and "" for the whole file."""

    key: str
    text: str


class AuthorListPayload(Envelope, results.Noted):
    profiles: list[AuthorRow]


class AuthorShowPayload(Envelope, results.Noted):
    row: AuthorRow
    text: str
    path: str
    expect: str


class AuthorCheckPayload(Envelope, results.Noted):
    name: str
    problems: list[AuthorProblem]


class AuthorWritten(Envelope, results.Noted):
    name: str
    path: str
    expect: str


class AuthorCardPayload(Envelope, results.Noted):
    name: str
    genre: str
    text: str


def everything() -> Catalogue:
    """The shipped catalogue with the author's own techniques; what is wrong in those is noted."""
    found, faults = entries.with_own(entries.load())
    for fault in faults:
        events.note(f"techniques.toml: {fault.text}" if fault.id else fault.text)
    return found


def _read(found: Held, catalogue: Catalogue) -> tuple[AuthorProfile | None, Sequence[ProfileFault]]:
    if found.lossy:
        return None, [ProfileFault("", f"The file {NOT_UTF8}")]
    try:
        raw = tomllib.loads(found.text.removeprefix("﻿"))
    # tomllib lets a plain ValueError or a RecursionError out of a freak value.
    except (ValueError, RecursionError) as exc:
        return None, [ProfileFault("", f"The file could not be read as TOML: {exc}.")]
    profile, faults = parsed(raw)
    return profile, faults if profile is None else against(profile, catalogue)


def usable(name: str) -> Usable:
    catalogue = everything()
    profile, faults = _read(STORE.held(name), catalogue)
    if profile is None or faults:
        said = " ".join(each.text for each in faults)
        raise UsageRefused(
            f"The author profile `{name}` has {len(faults)} problem(s) and cannot be used: {said} "
            f"Mend it, then run `profile author check {name}`."
        )
    return Usable(name, profile, catalogue)


def _row(found: Held, catalogue: Catalogue) -> AuthorRow:
    profile, faults = _read(found, catalogue)
    return AuthorRow(
        name=found.name,
        title=profile.title if profile else found.name,
        summary=profile.summary if profile else "",
        genres=list(profile.genres) if profile else [],
        sample=found.sample,
        hides_sample=STORE.hides_sample(found),
        problems=len(faults),
    )


def _rows(catalogue: Catalogue) -> list[AuthorRow]:
    rows = []
    for name in STORE.names():
        try:
            rows.append(_row(STORE.held(name), catalogue))
        except OutsideProject as refused:
            events.note(f"{name}: {refused}")
    return rows


@results.command(Invocation("profile author list"))
def build_author_list() -> AuthorListPayload:
    return AuthorListPayload(profiles=_rows(everything()))


@results.command(Invocation("profile author show", Positional("name")))
def build_author_show(name: str) -> AuthorShowPayload:
    found = STORE.held(name)
    return AuthorShowPayload(
        row=_row(found, everything()),
        text=found.text,
        path=str(found.path),
        expect=file_digest(found.path),
    )


def author_check_verdict(payload: Mapping[str, object]) -> int:
    return int(bool(payload["problems"]))


@results.command(Invocation("profile author check", Positional("name")))
def build_author_check(name: str) -> AuthorCheckPayload:
    faults = _read(STORE.held(name), everything())[1]
    return AuthorCheckPayload(
        name=name, problems=[AuthorProblem(key=each.key, text=each.text) for each in faults]
    )


@results.command(Invocation("profile author copy", Positional("name"), Positional("new_name")))
def build_author_copy(name: str, new_name: str) -> AuthorWritten:
    return AuthorWritten(**STORE.copy(name, new_name)._asdict())


@results.command(Invocation("profile author delete", Positional("name")))
def build_author_delete(name: str) -> AuthorWritten:
    return AuthorWritten(**STORE.delete(name)._asdict())


@results.command(Invocation("profile author card", Positional("name"), Option("genre", "--genre")))
def build_author_card(name: str, *, genre: str) -> AuthorCardPayload:
    found = usable(name)
    return AuthorCardPayload(
        name=name, genre=genre, text=card(found.profile, genre, found.catalogue)
    )
