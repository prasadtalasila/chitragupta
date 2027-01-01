"""The new-draft dialog's tier-4 routes."""

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from chitragupta.core.draft.dossier import GENRES, SCOPE_MD, dossier_dir, recorded_genre
from chitragupta.core.draft.new_draft.command import build_dossier_init
from chitragupta.core.refusals import UsageRefused
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, said
from chitragupta.webapp._routes._reads import MAX_ITEMS, Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.style_authored import MAX_NOTE, Sources
from chitragupta.webapp._routes.draft_authored import (
    INIT,
    Init,
    OnDraft,
    draft_of,
    the_draft,
    watched,
)

Free = Annotated[str, StringConstraints(max_length=MAX_NOTE)]
Terms = Annotated[tuple[Free, ...], Field(max_length=MAX_ITEMS)]


class NewScopeBody(Body):
    reader: Free | None = None
    covers: Free | None = None
    does_not_cover: Free | None = None
    language: Free | None = None
    card: Free | None = None
    condition: Free | None = None
    consequence: Free | None = None
    question: Free | None = None
    key_terms: Terms | None = None
    objections: Annotated[tuple[tuple[Free, Free], ...], Field(max_length=MAX_ITEMS)] | None = None


class NewSectionBody(Body):
    heading: Free
    brief: Free = ""
    claims: Terms = ()
    queries: Terms = ()


class InitDraftBody(OnDraft):
    genre: Literal[GENRES]  # type: ignore[valid-type]
    title: Text
    topic: Free = ""
    scope: NewScopeBody | None = None
    sections: Annotated[tuple[NewSectionBody, ...], Field(max_length=MAX_ITEMS)] = ()
    style_from: Sources | None = None
    style_like: Text | None = None
    figure_conventions: bool = False
    skeleton: bool = False


def _scope(body: InitDraftBody) -> dict[str, Any] | None:
    if body.scope is None:
        return None
    return {
        name: [*value] if isinstance(value, tuple) else value
        for name, value in body.scope.model_dump(exclude_none=True).items()
    }


def _sections(body: InitDraftBody) -> list[dict[str, Any]]:
    return [
        {
            "heading": section.heading,
            "brief": section.brief,
            "claims": [*section.claims],
            "queries": [*section.queries],
        }
        for section in body.sections
    ]


def _created(arguments: dict[str, Any]) -> Confirmation:
    styled = arguments["style_from"] or arguments["style_like"]
    return said(
        "Create the draft?",
        "This creates `{draft}` and its dossier for a {genre}"
        + (", with a learnt style" if styled else "")
        + (", with figure conventions" if arguments["figure_conventions"] else "")
        + (", to be written as a skeleton first" if arguments["skeleton"] else "")
        + ". Nothing goes to the agent.",
    )(arguments)


def _outline_said(arguments: dict[str, Any]) -> Confirmation:
    if (dossier_dir(Path(arguments["draft"])) / SCOPE_MD).is_file():
        return said(
            "Start an empty outline?",
            "This adds an empty outline.md to `{draft}`'s dossier, for you to fill in. The draft "
            "does not change.",
        )(arguments)
    return said("Create the dossier and its outline?", INIT + " It adds an empty outline.md.")(
        arguments
    )


def _figures(body: OnDraft) -> dict[str, Any]:
    draft = draft_of(body)
    genre = recorded_genre(dossier_dir(Path(draft)))
    if genre is None:
        raise UsageRefused(f"{draft} has no recorded genre; create its dossier first.")
    return {"draft": draft, "genre": genre, "figure_conventions": True}


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/init/outline",
        12,
        Init,
        build_dossier_init,
        lambda b: {"draft": draft_of(b), "genre": b.genre, "outline": True},
        _outline_said,
        watched,
        writes=the_draft,
        label="Create the dossier and its outline",
    ),
    AuthoredRoute(
        "/api/draft/dossier/init/draft",
        113,
        InitDraftBody,
        build_dossier_init,
        lambda b: {
            "draft": draft_of(b),
            "genre": b.genre,
            "title": b.title,
            "topic": b.topic,
            "scope": _scope(b),
            "sections": _sections(b),
            "style_from": b.style_from,
            "style_like": b.style_like,
            "figure_conventions": b.figure_conventions,
            "skeleton": b.skeleton,
        },
        _created,
        watched,
        writes=the_draft,
        label="Create the draft",
        renamed={"scope": "prepare", "sections": "prepare"},
        order=(
            "draft",
            "genre",
            "title",
            "topic",
            "style_from",
            "style_like",
            "figure_conventions",
            "skeleton",
            "scope",
            "sections",
        ),
    ),
    AuthoredRoute(
        "/api/draft/dossier/figure-conventions",
        11,
        OnDraft,
        build_dossier_init,
        _figures,
        said(
            "Switch on figure conventions?",
            "This records figure conventions in `{draft}`'s dossier: the agent learns them "
            "later from the source figures its kept evidence references, before it draws. "
            "Nothing goes to the agent now.",
        ),
        watched,
        writes=the_draft,
        label="Switch on figure conventions",
    ),
)
