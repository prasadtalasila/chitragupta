"""The book track's two sign-offs. Each confirmation's words come from the same function as the
agent's sign-off card, so a person reads the same sentence whichever way the record is asked for.
"""

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, Field, StringConstraints

from chitragupta.core import config
from chitragupta.core.draft import citation_gate, spec, unit
from chitragupta.core.draft.dossier import GENRES, OUTLINE_MD, dossier_dir
from chitragupta.core.draft.spec._align import chapter_draft, chapters
from chitragupta.core.draft.spec._commands import build_spec_init, build_spec_sign
from chitragupta.core.draft.spec._edit import build_spec_write
from chitragupta.core.draft.spec._read import read_parsed
from chitragupta.core.draft.spec._seed import build_spec_seed
from chitragupta.core.draft.unit._accept_many import build_unit_accept_many
from chitragupta.core.draft.unit._commands import build_unit_accept
from chitragupta.core.draft.unit import recorded_sources
from chitragupta.core.policy.cards import SignOff
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, book_problem, confined
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, said
from chitragupta.webapp._routes._reads import MAX_ITEMS, Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp.agent._signoff import subject_card

MAX_NAME = 200
MAX_SPEC = 1_000_000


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


class Write(Body):
    book: BookPath
    text: Annotated[str, StringConstraints(max_length=MAX_SPEC)]
    base: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{12}$")] | None = None


class Init(Body):
    book: BookPath
    title: Text | None = None
    author: Text | None = None


class Seed(Body):
    book: BookPath
    genre: Literal[GENRES]  # type: ignore[valid-type]


class Accept(Body):
    book: BookPath
    unit: Text
    sources: Annotated[tuple[Text, ...], Field(max_length=MAX_ITEMS)] = ()


class AcceptMany(Body):
    book: BookPath
    units: Annotated[tuple[Text, ...], Field(min_length=1, max_length=MAX_ITEMS)]


def _book(body: Sign | Accept | AcceptMany | Write) -> str:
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


def _write_said(arguments: dict[str, Any]) -> Confirmation:
    named = _book_named(arguments)
    return Confirmation(
        "Save the outline?",
        f"This replaces `{named}`'s spec.md with your text. It does not sign the outline, "
        "and a signature already given stays as it is.",
    )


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


def _many_files(arguments: dict[str, Any]) -> list[Path]:
    return [
        *_spec_files(arguments),
        *(
            path
            for name in arguments["units"]
            for path in _unit_files({"book": arguments["book"], "unit": name})[2:]
        ),
    ]


def _many_said(arguments: dict[str, Any]) -> Confirmation:
    book, units = Path(arguments["book"]), arguments["units"]
    details = tuple(
        f"`{name}`: "
        + (
            f"accepted again with the grounding recorded before ({', '.join(known)})."
            if (known := recorded_sources(book, name))
            else "accepted with no grounding papers."
        )
        for name in units
    )
    named = _book_named(arguments)
    return Confirmation(
        f"Accept {len(units)} units?",
        f"This records that YOU accepted these units of `{named}`, each on its own record "
        "and digest. The citations of each are checked first; a unit it refuses is left as it was "
        "and the others go on.",
        details,
    )


def _seeded_files(arguments: dict[str, Any]) -> list[Path]:
    drafts = _chapters(arguments)
    return [*_spec_files(arguments), *(dossier_dir(Path(draft)) / OUTLINE_MD for draft in drafts)]


def _chapters(arguments: dict[str, Any]) -> tuple[str, ...]:
    _text, parsed = read_parsed(arguments["book"])
    return tuple(str(chapter_draft(Path(arguments["book"]), c["id"])) for c, _ in chapters(parsed))


ROUTES = (
    AuthoredRoute(
        "/api/draft/spec/init",
        41,
        Init,
        build_spec_init,
        lambda b: {"book": _book(b), "title": b.title, "author": b.author},
        said("Start the book?", "This writes `{book}`'s spec.md, an outline to fill in."),
        _spec_files,
        label="Start the book",
    ),
    AuthoredRoute(
        "/api/draft/spec/write",
        130,
        Write,
        build_spec_write,
        lambda b: {"book": _book(b), "text": b.text, **({"base": b.base} if b.base else {})},
        _write_said,
        _spec_files,
        label=None,
    ),
    AuthoredRoute(
        "/api/draft/spec/seed",
        47,
        Seed,
        build_spec_seed,
        lambda b: {"book": _book(b), "genre": b.genre, "dry_run": False},
        said(
            "Seed the chapters?",
            "This adds each section the signed outline names to its chapter's outline.md, "
            "creating a {genre} dossier where there is none. It never removes a heading.",
        ),
        _seeded_files,
        writes=_chapters,
        label="Seed the chapters",
    ),
    AuthoredRoute(
        "/api/draft/spec/sign",
        43,
        Sign,
        build_spec_sign,
        lambda b: {"book": _book(b), "by": b.by or ""},
        _sign_said,
        _spec_files,
        label="Sign the outline",
    ),
    AuthoredRoute(
        "/api/draft/unit/accept",
        49,
        Accept,
        build_unit_accept,
        lambda b: {"book": _book(b), "unit": b.unit, "sources": list(b.sources)},
        _accept_said,
        _unit_files,
        label="Accept",
        renamed={"sources": "source"},
    ),
    AuthoredRoute(
        "/api/draft/unit/accept-many",
        131,
        AcceptMany,
        build_unit_accept_many,
        lambda b: {"book": _book(b), "units": list(b.units)},
        _many_said,
        _many_files,
        label="Accept units",
    ),
)
