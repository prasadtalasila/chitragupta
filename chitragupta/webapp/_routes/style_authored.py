"""The learnt style's tier-4 routes."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import StringConstraints

from chitragupta.core.draft.dossier import GENRES
from chitragupta.core.draft.new_draft.command import build_dossier_init
from chitragupta.core.draft.style.learnt import build_dossier_style
from chitragupta.core.draft.style.example_papers import spelled
from chitragupta.core.draft.style.actions import (
    build_style_dismiss,
    build_style_fix,
    build_style_restore,
    plan_style_fix,
)
from chitragupta.core import config
from chitragupta.core.draft.style.edits import applied
from chitragupta.core.draft.style.fix import Edit
from chitragupta.core.draft.style.notes import build_style_notes_write, note_places
from chitragupta.core.draft.style.occurrences import sentence_at
from chitragupta.core.draft.style.spelling.actions import (
    build_style_add_word,
    build_style_remove_word,
)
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
    language: Text | None = None
    reason: Text | None = None


class Word(Body):
    word: Text


class Note(Body):
    citekey: Text
    note: Annotated[str, StringConstraints(min_length=1, max_length=MAX_NOTE)]


def _naming(field: str, title: str, text: str) -> Callable[[dict[str, Any]], Confirmation]:
    told = said(title, text)
    return lambda arguments: told({**arguments, field: spelled(arguments[field])})


def _becomes(text: str, place: Edit) -> str:
    """One place, read with its own edit alone."""
    edit, line = place.edit, place.edit["line"]
    after = applied(text, [edit])
    column = min(edit["column"], max(len(after.split("\n")[line - 1]), 1))
    removed = place.occurrence["fix"]["kind"] == "remove"
    what = "is deleted" if removed else f"becomes “{edit['text']}”"
    return f"Line {line}: “{place.finding['match']}” {what}: “{sentence_at(after, line, column)}”"


def fix_said(arguments: dict[str, Any]) -> Confirmation:
    draft, ident = arguments["draft"], arguments["id"]
    found = plan_style_fix(Path(draft), ident, arguments["with_"])
    places = len(found.edits)
    return Confirmation(
        "Fix the style finding?",
        f"This changes {places} place{'' if places == 1 else 's'} in `{draft}`, after a snapshot "
        "when the draft has a dossier, and checks its citations after.",
        (
            *(_becomes(found.text, place) for place in found.edits),
            *(f"One place stays as it is: {each.reason}." for each in found.skipped),
        ),
    )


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
        label="Measure the style",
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
        label="Create the dossier with a learnt style",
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
        label=None,
    ),
    AuthoredRoute(
        "/api/draft/style/fix",
        115,
        Fix,
        build_style_fix,
        lambda b: {"draft": draft_of(b), "id": b.id, "with_": b.with_},
        fix_said,
        watched,
        writes=the_draft,
        # It runs the check, which takes seconds on a long draft.
        slow_confirm=True,
        label="Fix",
    ),
    AuthoredRoute(
        "/api/draft/style/dismiss",
        116,
        Dismissal,
        build_style_dismiss,
        lambda b: {"draft": draft_of(b), "id": b.id, "reason": b.reason, "language": b.language},
        said(
            "Dismiss the style finding?",
            "This records {id} as dismissed in `{draft}`'s style-dismissed.md, "
            "so it stays dismissed until its sentence changes.",
        ),
        watched,
        writes=the_draft,
        label="Dismiss",
        order=("draft", "id", "reason", "language"),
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
        label="Restore",
    ),
    AuthoredRoute(
        "/api/draft/style/add-word",
        180,
        Word,
        build_style_add_word,
        lambda b: {"word": b.word},
        said(
            "Add to the dictionary?",
            "This adds “{word}” to content/style/spelling.txt, so no draft of this project "
            "reports it as misspelt.",
        ),
        lambda arguments: [config.SPELLING_WORDS_PATH],
        label="Add to dictionary",
    ),
    AuthoredRoute(
        "/api/draft/style/remove-word",
        181,
        Word,
        build_style_remove_word,
        lambda b: {"word": b.word},
        said(
            "Remove from the dictionary?",
            "This takes “{word}” off content/style/spelling.txt, so it is checked again.",
        ),
        lambda arguments: [config.SPELLING_WORDS_PATH],
        label="Remove from dictionary",
    ),
)
