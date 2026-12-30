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
from chitragupta.core.profile import parse
from chitragupta.core.profile.cards import (
    ProblemRow,
    build_card_copy,
    build_card_delete,
    build_card_knows,
    exact,
    free,
    held,
    own,
    save,
)
from chitragupta.core.refusals import Conflict, Refusal, UsageRefused
from chitragupta.core.review import report_path
from chitragupta.core.review.reader import build_reader
from chitragupta.webapp import _executor
from chitragupta.webapp._routes._authored import AuthoredRoute, Changed, Confirmation, Expect, said
from chitragupta.webapp._routes._reads import CardName
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import OnDraft, dossier_files, draft_of, the_draft

MAX_CARD = 100_000
MAX_TERM = 512
MAX_TERMS = 64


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


class CardProblems(TypedDict):
    problems: list[ProblemRow]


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


def _refusal(check: Callable[[], object]) -> str | None:
    """What the core would refuse with, so the confirmation says it before the write is tried."""
    try:
        check()
    except Refusal as refused:
        return str(refused)
    return None


def _why_not(arguments: dict[str, Any], kind: str) -> str | None:
    name = arguments["name"]
    if kind == "delete":
        return _refusal(lambda: own(name))
    if kind == "knows":
        return _refusal(lambda: exact(own(name)))
    return _refusal(lambda: (exact(held(name)), free(arguments["new_name"])))


def _checked(
    said_when_ready: Callable[[dict[str, Any]], Confirmation], kind: str
) -> Callable[[dict[str, Any]], Confirmation]:
    def confirm(arguments: dict[str, Any]) -> Confirmation:
        ready = said_when_ready(arguments)
        why = _why_not(arguments, kind)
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
            said("Copy the card?", "This makes a card named `{new_name}` from `{name}`."), "copy"
        ),
        _files,
    ),
    AuthoredRoute(
        "/api/profile/card/knows",
        174,
        Knows,
        build_card_knows,
        lambda body: {"name": body.name, "terms": list(body.terms)},
        _checked(_knows_said, "knows"),
        _files,
    ),
    AuthoredRoute(
        "/api/profile/card/delete",
        175,
        Named,
        build_card_delete,
        _by_name(),
        _checked(
            said("Delete the card?", "This deletes `{name}`, which cannot be undone."), "delete"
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


def _problems(text: str) -> CardProblems:
    rows = [ProblemRow(line=each.line, text=each.text) for each in parse(text)[1]]
    return CardProblems(problems=rows)


def _saved(body: SaveBody) -> CardSaved:
    try:
        written = save(body.name, body.text, body.expect)
    except Conflict as moved:
        raise Changed(str(moved)) from moved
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
