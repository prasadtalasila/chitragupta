"""Reader cards. A card's name and text come from the browser: a name is checked before anything
reads or names a file, and a text that could not be written whole is refused, not cut.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, TypedDict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, Field

from chitragupta.core import config
from chitragupta.core.profile import Card, Section, parse, sections
from chitragupta.core.profile.cards import (
    held,
    ProblemRow,
    build_card_copy,
    build_card_delete,
    build_card_knows,
    save,
)
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused
from chitragupta.core.review import report_path
from chitragupta.core.review.reader import build_reader
from chitragupta.webapp import _executor
from chitragupta.webapp._routes._reads import CardName
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, Expect, said
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import OnDraft, dossier_files, draft_of, the_draft

MAX_CARD = 100_000
MAX_TERM = 512
MAX_TERMS = 64
MAX_SHOWN = 500


def _written(limit: int, least: int = 0) -> Callable[[str], str]:
    # No pydantic length constraint: it cannot read a lone surrogate, and its refusal would echo
    # the text it could not.
    def check(text: str) -> str:
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            raise UsageRefused("The text holds a character that cannot be written.") from None
        if "\x00" in text:
            raise UsageRefused("The text holds a NUL character, which a card cannot.")
        if len(text) > limit:
            raise UsageRefused(f"The text is longer than {limit} characters.")
        if len(text.strip()) < least:
            raise UsageRefused("The text is empty.")
        return text

    return check


CardText = Annotated[str, AfterValidator(_written(MAX_CARD))]
Term = Annotated[str, AfterValidator(_written(MAX_TERM, 1))]


class TermView(TypedDict):
    term: str
    group: str | None
    line: int


class CardView(TypedDict):
    title: str
    reader: str
    free: list[TermView]
    remind: list[TermView]
    explain: list[TermView]
    meanings: list[str]
    start: list[str]
    beliefs: list[str]
    chapters: str


class SectionRange(TypedDict):
    """A `## ` heading's line and the last line it holds, counted from 1 in the text split at each
    newline; the lines before the first section's are the part before every section.
    """

    heading: str
    line: int
    end: int


class CardProblems(TypedDict):
    card: CardView
    problems: list[ProblemRow]
    sections: list[SectionRange]


class CardSaved(TypedDict):
    name: str
    path: str
    expect: str


class Named(Body):
    name: CardName


class Copy(Named):
    new_name: CardName


class Knows(Named):
    terms: Annotated[tuple[Term, ...], Field(min_length=1, max_length=MAX_TERMS)]


class Moved(OnDraft):
    card: CardName
    move_to: CardName


class SaveBody(Named):
    text: CardText
    expect: Expect | None = None


class ProblemsBody(Body):
    text: CardText


def _files(arguments: dict[str, Any]) -> list[Path]:
    names = [arguments[key] for key in ("name", "new_name", "card", "move_to") if key in arguments]
    return [
        folder / f"{name}.md"
        for name in names
        for folder in (config.READER_CARDS_DIR, config.SAMPLE_CARDS_DIR)
    ]


def _moving(arguments: dict[str, Any]) -> list[Path]:
    draft = Path(arguments["draft"])
    return [
        *dossier_files(arguments["draft"]),
        report_path(draft, "reader", "json"),
        *_files(arguments),
    ]


def _taken(name: str) -> str | None:
    try:
        held(name)
    except NotFound:
        return None
    except Refusal as refused:
        return str(refused)
    return f"`{name}` is already the name of a card. Choose another name."


def _why_not(arguments: dict[str, Any], *, own: bool) -> str | None:
    """What would make the write fail, so its confirmation says so first."""
    try:
        found = held(arguments["name"])
    except Refusal as refused:
        return str(refused)
    if found.lossy:
        return (
            f"The card `{found.name}` is not UTF-8 text, so nothing is changed or copied from it."
        )
    if own and found.sample:
        return f"`{found.name}` is a sample and is never changed; copy it first."
    return _taken(arguments["new_name"]) if "new_name" in arguments else None


def _checked(
    said_when_ready: Callable[[dict[str, Any]], Confirmation], *, own: bool
) -> Callable[[dict[str, Any]], Confirmation]:
    def confirm(arguments: dict[str, Any]) -> Confirmation:
        ready = said_when_ready(arguments)
        why = _why_not(arguments, own=own)
        return ready if why is None else Confirmation(ready.title, why, blocked=True)

    return confirm


def _knows_said(arguments: dict[str, Any]) -> Confirmation:
    terms = ", ".join(f"`{term}`" for term in arguments["terms"])
    return Confirmation(
        "Mark the terms as known?",
        f"This puts {terms} under Use freely in `{arguments['name']}`, and takes each out of "
        "the list it was in.",
    )


def _moved_said(arguments: dict[str, Any]) -> Confirmation:
    return Confirmation(
        "Move the findings to the copy?",
        f"This gives `{arguments['draft']}`'s findings for `{arguments['card']}`, with their "
        f"dismissals, to `{arguments['move_to']}`. Other drafts' findings stay with "
        f"`{arguments['card']}`.",
    )


def _by_name(*extra: str) -> Callable[[Any], dict[str, Any]]:
    return lambda body: {"name": body.name, **{key: getattr(body, key) for key in extra}}


ROUTES = (
    AuthoredRoute(
        "/api/profile/card/copy",
        173,
        Copy,
        build_card_copy,
        _by_name("new_name"),
        _checked(
            said("Copy the card?", "This makes a card named `{new_name}` from `{name}`."), own=False
        ),
        _files,
    ),
    AuthoredRoute(
        "/api/profile/card/knows",
        174,
        Knows,
        build_card_knows,
        lambda body: {"name": body.name, "terms": list(body.terms)},
        _checked(_knows_said, own=True),
        _files,
    ),
    AuthoredRoute(
        "/api/profile/card/delete",
        175,
        Named,
        build_card_delete,
        _by_name(),
        _checked(
            said("Delete the card?", "This deletes `{name}`, which cannot be undone."), own=True
        ),
        _files,
    ),
    AuthoredRoute(
        "/api/review/reader/move",
        177,
        Moved,
        build_reader,
        lambda body: {"draft": draft_of(body), "card": body.card, "move_to": body.move_to},
        _moved_said,
        _moving,
        writes=the_draft,
    ),
)


def _terms(found: tuple[Any, ...]) -> list[TermView]:
    return [
        TermView(term=each.term, group=each.group, line=each.line) for each in found[:MAX_SHOWN]
    ]


def _view(card: Card) -> CardView:
    return CardView(
        title=card.title,
        reader=card.reader,
        free=_terms(card.free),
        remind=_terms(card.remind),
        explain=_terms(card.explain),
        meanings=list(card.meanings),
        start=list(card.start),
        beliefs=list(card.beliefs),
        chapters=card.chapters,
    )


def _range(each: Section) -> SectionRange:
    return SectionRange(heading=each.heading, line=each.line, end=each.end)


def _problems(text: str) -> CardProblems:
    card, problems = parse(text)
    return CardProblems(
        card=_view(card),
        problems=[ProblemRow(line=each.line, text=each.text) for each in problems],
        sections=[_range(each) for each in sections(text)],
    )


def _saved(body: SaveBody) -> CardSaved:
    written = save(body.name, body.text, body.expect)
    return CardSaved(name=written["name"], path=written["path"], expect=written["expect"])


async def save_card(request: Request, body: SaveBody) -> JSONResponse:
    return JSONResponse(await _executor.call(request, _saved, body))


async def problems_of(request: Request, body: ProblemsBody) -> JSONResponse:
    return JSONResponse(await _executor.call(request, _problems, body.text))


def add(app: FastAPI) -> None:
    app.add_api_route("/api/profile/card/save", save_card, methods=["POST"], response_model=None)
    app.add_api_route(
        "/api/profile/card/problems", problems_of, methods=["POST"], response_model=None
    )
