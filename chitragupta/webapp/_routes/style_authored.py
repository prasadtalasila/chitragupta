"""The learnt style's tier-4 routes."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from pydantic import StringConstraints

from chitragupta.core.draft.dossier import GENRES
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._style import build_dossier_style
from chitragupta.core.draft.dossier._style_sources import spelled
from chitragupta.core.draft.style_actions import (
    build_style_dismiss,
    build_style_fix,
    build_style_restore,
)
from chitragupta.core.draft.style_notes import build_style_notes_write, note_places
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation
from chitragupta.webapp._routes._reads import Some, Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import (
    OnDraft,
    draft_of,
    said,
    the_draft,
    watched,
)

MAX_NOTE = 4_000

# One choice, or a mix of collections and papers.
Sources = Text | Some


class FromPapers(OnDraft):
    from_spec: Sources


class StyledInit(OnDraft):
    genre: Literal[GENRES]  # type: ignore[valid-type]
    style_from: Sources


class Finding(OnDraft):
    id: Text


class Fix(Finding):
    with_: Text | None = None


class Dismissal(Finding):
    reason: Text | None = None


class Note(Body):
    citekey: Text
    note: Annotated[str, StringConstraints(min_length=1, max_length=MAX_NOTE)]


def _naming(field: str, title: str, text: str) -> Callable[[dict[str, Any]], Confirmation]:
    told = said(title, text)
    return lambda arguments: told({**arguments, field: spelled(arguments[field])})


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/style/from",
        100,
        FromPapers,
        build_dossier_style,
        lambda b: {"draft": draft_of(b), "from_spec": b.from_spec},
        _naming(
            "from_spec",
            "Measure the style?",
            "This measures the writing style of {from_spec} into `{draft}`'s style.md "
            "and records the papers in its scope.md. The measured numbers are replaced. The "
            "ranges you edited, the observed patterns and the conflicts a skill found are kept.",
        ),
        watched,
        the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/init/style",
        103,
        StyledInit,
        build_dossier_init,
        lambda b: {
            "draft": draft_of(b),
            "genre": b.genre,
            "outline": False,
            "style_from": b.style_from,
        },
        _naming(
            "style_from",
            "Create the dossier with a learnt style?",
            "This creates `{draft}`'s dossier for a {genre}, measures the writing style of "
            "{style_from} into its style.md, and fills an unset language from the papers' "
            "dialect.",
        ),
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/style-notes/write",
        101,
        Note,
        build_style_notes_write,
        lambda b: {"citekey": b.citekey, "note": b.note},
        said(
            "Write the style note?",
            "This records your note on {citekey}'s prose, replacing any note it had.",
        ),
        lambda arguments: list(note_places(arguments["citekey"])),
    ),
    AuthoredRoute(
        "/api/draft/style/fix",
        115,
        Fix,
        build_style_fix,
        lambda b: {"draft": draft_of(b), "id": b.id, "with_": b.with_},
        said(
            "Fix the style finding?",
            "This rewrites the places of {id} in `{draft}` where Vale offers a fix, after a "
            "snapshot when the draft has a dossier, and gates the draft after.",
        ),
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/style/dismiss",
        116,
        Dismissal,
        build_style_dismiss,
        lambda b: {"draft": draft_of(b), "id": b.id, "reason": b.reason},
        said(
            "Dismiss the style finding?",
            "This records {id} as dismissed in `{draft}`'s style-dismissed.md, "
            "so it stays dismissed until its sentence changes.",
        ),
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/style/restore",
        117,
        Finding,
        build_style_restore,
        lambda b: {"draft": draft_of(b), "id": b.id},
        said(
            "Restore the style finding?",
            "This removes {id} from `{draft}`'s dismissed findings, so it shows again.",
        ),
        watched,
        writes=the_draft,
    ),
)
