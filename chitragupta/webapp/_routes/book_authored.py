"""The book track's tier-4 routes: the two sign-offs. Each confirmation's
words are the agent's sign-off card's, made by the same function, so a
person reads the same sentence whichever way the record is asked for."""

from pathlib import Path
from typing import Annotated, Any

from pydantic import AfterValidator, Field, StringConstraints

from chitragupta.core import config
from chitragupta.core.draft import citation_gate, spec, unit
from chitragupta.core.draft.spec._commands import build_spec_sign
from chitragupta.core.draft.unit._commands import build_unit_accept
from chitragupta.core.policy.cards import SignOff
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, book_problem, confined
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation
from chitragupta.webapp._routes._reads import MAX_ITEMS, Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp.agent._signoff import subject_card

MAX_NAME = 200


def _a_book(value: str) -> str:
    problem = book_problem(value)
    if problem:
        raise ValueError(problem)
    return value


BookPath = Annotated[
    str, StringConstraints(min_length=1, max_length=MAX_PATH), AfterValidator(_a_book)
]


class Sign(Body):
    book: BookPath
    by: Annotated[str, StringConstraints(min_length=1, max_length=MAX_NAME)] | None = None


class Accept(Body):
    book: BookPath
    unit: Text
    sources: Annotated[tuple[Text, ...], Field(max_length=MAX_ITEMS)] = ()


def _book(body: Sign | Accept) -> str:
    return confined(body.book, "book", DRAFTS)


def _spec_files(arguments: dict[str, Any]) -> list[Path]:
    book = Path(arguments["book"])
    return [spec.spec_path(book), spec.signoff_path(book)]


def _unit_files(arguments: dict[str, Any]) -> list[Path]:
    book, name = Path(arguments["book"]), arguments["unit"]
    return [*_spec_files(arguments), unit.draft_path(book, name), unit.record_path(book, name)]


def _book_named(arguments: dict[str, Any]) -> str:
    return Path(arguments["book"]).resolve().relative_to(config.PROJECT_ROOT.resolve()).as_posix()


def _sign_said(arguments: dict[str, Any]) -> Confirmation:
    subject = SignOff("draft spec sign", _book_named(arguments), None, arguments["by"])
    return Confirmation("Sign the outline?", subject_card(subject, config.PROJECT_ROOT))


def _cited(arguments: dict[str, Any]) -> tuple[str, ...]:
    draft = unit.draft_path(Path(arguments["book"]), arguments["unit"])
    if not draft.is_file():
        return ()
    found = citation_gate.extract_citekeys_for(draft, draft.read_text(encoding="utf-8"))
    return tuple(dict.fromkeys(key for _, key in found))


def _accept_said(arguments: dict[str, Any]) -> Confirmation:
    subject = SignOff("draft unit accept", _book_named(arguments), arguments["unit"], None)
    text = subject_card(subject, config.PROJECT_ROOT)
    sources = arguments["sources"]
    named = f"Its sources: {', '.join(sources)}." if sources else "No source is ticked."
    return Confirmation("Accept this unit?", text, (named,), _cited(arguments))


ROUTES = (
    AuthoredRoute(
        "/api/draft/spec/sign",
        43,
        Sign,
        build_spec_sign,
        lambda b: {"book": _book(b), "by": b.by or ""},
        _sign_said,
        _spec_files,
    ),
    AuthoredRoute(
        "/api/draft/unit/accept",
        49,
        Accept,
        build_unit_accept,
        lambda b: {"book": _book(b), "unit": b.unit, "sources": list(b.sources)},
        _accept_said,
        _unit_files,
    ),
)
