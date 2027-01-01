"""The author's reader cards beside the shipped samples: list, show, check, copy, edit, delete."""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import TypedDict

from chitragupta.core import config, events, results
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.profile import _store
from chitragupta.core.profile._card import Card, Problem, parse
from chitragupta.core.profile._store import NOT_UTF8, Held, Store
from chitragupta.core.refusals import OutsideProject, UsageRefused
from chitragupta.core.text_digest import file_digest

NAME, MAX_NAME = _store.NAME, _store.MAX_NAME
# The reader a draft's own `scope.md` describes, which no card may be taken for.
DRAFT_READER = "draft-reader"
OWN_TITLE = "This draft's reader"

STORE = Store(
    noun="card",
    verb="profile card",
    suffix=".md",
    folder=lambda: config.READER_CARDS_DIR,
    samples=lambda: config.SAMPLE_CARDS_DIR,
    reserved={
        DRAFT_READER: f"`{DRAFT_READER}` stands for the reader a draft's own scope.md describes, "
        "so no card has that name."
    },
)
named = STORE.named
held = STORE.held
exact = STORE.exact
own = STORE.own
free = STORE.free


class CardRow(TypedDict):
    name: str
    title: str
    reader: str
    sample: bool
    hides_sample: bool
    problems: int


class ProblemRow(TypedDict):
    line: int
    text: str


class CardListPayload(Envelope, results.Noted):
    cards: list[CardRow]


class CardShowPayload(Envelope, results.Noted):
    row: CardRow
    text: str
    path: str
    expect: str


class CardCheckPayload(Envelope, results.Noted):
    name: str
    problems: list[ProblemRow]


class CardWritten(Envelope, results.Noted):
    name: str
    path: str
    expect: str


def reader_named(name: str) -> str:
    """Whom a draft may be read as: a card, or the draft's own reader."""
    return name if name == DRAFT_READER else named(name)


def may_be_read_as(name: str) -> bool:
    """Whether `reader_named` takes it; a card that is gone counts too."""
    return name == DRAFT_READER or STORE.can_name(name)


def stands(name: str) -> bool:
    """Whether there is such a reader now; `name` is one `may_be_read_as` takes."""
    return name == DRAFT_READER or STORE.stands(name)


def _said(problems: Sequence[Problem]) -> str:
    return "; ".join(f"line {each.line}: {each.text}" for each in problems)


def _problems(found: Held) -> tuple[Card, list[Problem]]:
    card, problems = parse(found.text)
    if found.lossy:
        problems = sorted([*problems, Problem(1, NOT_UTF8)])
    return card, problems


def usable(name: str) -> tuple[Held, Card]:
    found = held(name)
    card, problems = _problems(found)
    if problems:
        raise UsageRefused(
            f"The card `{name}` has {len(problems)} problem(s) and cannot be used: "
            f"{_said(problems)}. Mend it, then run `profile card check {name}`."
        )
    return found, card


def _row(found: Held) -> CardRow:
    card, problems = _problems(found)
    return CardRow(
        name=found.name,
        title=card.title or found.name,
        reader=card.reader,
        sample=found.sample,
        hides_sample=STORE.hides_sample(found),
        problems=len(problems),
    )


def _listed(name: str) -> CardRow | None:
    try:
        return _row(held(name))
    except OutsideProject as refused:
        events.note(f"{name}: {refused}")
        return None


def _rows() -> list[CardRow]:
    return [row for name in STORE.listed() if (row := _listed(name))]


@results.command(Invocation("profile card list"))
def build_card_list() -> CardListPayload:
    STORE.names()
    return CardListPayload(cards=_rows())


def labels() -> dict[str, str]:
    """Each reader's title, and its name too while another has that title, as a copy and its sample
    do at first. The webapp's `labelOf` says the same.
    """
    titles = {DRAFT_READER: OWN_TITLE, **{row["name"]: row["title"] for row in _rows()}}
    held_by = Counter(titles.values())
    return {
        name: f"{title} ({name})" if held_by[title] > 1 else title for name, title in titles.items()
    }


@results.command(Invocation("profile card show", Positional("name")))
def build_card_show(name: str) -> CardShowPayload:
    found = held(name)
    return CardShowPayload(
        row=_row(found), text=found.text, path=str(found.path), expect=file_digest(found.path)
    )


def card_check_verdict(payload: Mapping[str, object]) -> int:
    return int(bool(payload["problems"]))


@results.command(Invocation("profile card check", Positional("name")))
def build_card_check(name: str) -> CardCheckPayload:
    problems = _problems(held(name))[1]
    return CardCheckPayload(
        name=name, problems=[ProblemRow(line=each.line, text=each.text) for each in problems]
    )


@results.command(Invocation("profile card copy", Positional("name"), Positional("new_name")))
def build_card_copy(name: str, new_name: str) -> CardWritten:
    return CardWritten(**STORE.copy(name, new_name)._asdict())


@results.command(Invocation("profile card delete", Positional("name")))
def build_card_delete(name: str) -> CardWritten:
    return CardWritten(**STORE.delete(name)._asdict())


def save(name: str, text: str, expect: str | None) -> CardWritten:
    STORE.may_save(name, text, expect)
    problems = parse(text)[1]
    if problems:
        raise UsageRefused(f"The card `{name}` has problems and was not saved: {_said(problems)}.")
    return CardWritten(**STORE.put(name, text)._asdict())
