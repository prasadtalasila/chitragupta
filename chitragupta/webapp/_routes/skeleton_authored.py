"""The tier-4 routes of a skeleton draft and of its outline."""

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints

from chitragupta.core.draft.new_draft.command import build_dossier_init
from chitragupta.core.draft.dossier._outline_drop import build_dossier_drop_pick, plan_drop
from chitragupta.core.draft.dossier._outline_rename import build_dossier_rename_heading, plan_rename
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._stage import SKELETON_GENRES, check_plannable
from chitragupta.core.draft.dossier._stage_command import SETTABLE, build_dossier_stage
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation
from chitragupta.webapp._routes._reads import MAX_ITEMS, Text
from chitragupta.webapp._routes.draft_authored import OnDraft, draft_of, said, the_draft, watched

QuestionId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}$")]
Answered = tuple[QuestionId, Literal["same", "cut"]]


class Settled(OnDraft):
    settle: Annotated[tuple[Answered, ...], Field(min_length=1, max_length=MAX_ITEMS)]


class Staged(OnDraft):
    stage: Literal[SETTABLE]  # type: ignore[valid-type]


class Planned(OnDraft):
    genre: Literal[SKELETON_GENRES]  # type: ignore[valid-type]


class Renamed(OnDraft):
    old: Text
    new: Text


class DroppedPick(OnDraft):
    heading: Text
    citekey: Text
    digest: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{12}$")]


STAGE_WORDS = {
    "skeleton": "This checks that every point of `{draft}` is supported, checks its citations, "
    "keeps a snapshot labelled skeleton and records that the skeleton is ready for you.",
    "expanding": "This keeps a snapshot of `{draft}` labelled skeleton-edited, records the points "
    "you cut in its steering.md and records that the full draft is being written. If it cannot "
    "place a point, it lists the point instead and keeps only the snapshot.",
}


def _stage_said(arguments: dict[str, Any]) -> Confirmation:
    return said("Move the skeleton on?", STAGE_WORDS[arguments["stage"]])(arguments)


# A refusal is given here, before the dialog offers a write the core would refuse.
def _planned_said(arguments: dict[str, Any]) -> Confirmation:
    check_plannable(Path(arguments["draft"]), arguments["genre"])
    return said(
        "Ask for a skeleton first?",
        "This records in `{draft}`'s dossier that the agent writes its points first, for you to "
        "cut and reorder. Nothing goes to the agent now.",
    )(arguments)


def _renamed_said(arguments: dict[str, Any]) -> Confirmation:
    old, new = arguments["old"], arguments["new"]
    _, figures = plan_rename(Path(arguments["draft"]), old, new)
    lines = f" {figures} figures line{'s' if figures > 1 else ''} of evidence.md follow."
    return Confirmation(
        "Use the draft's heading?",
        "This changes one heading in outline.md. Its brief, claims, queries and picks stay, and "
        "the draft does not change." + (lines if figures else ""),
        (f"Now: {old}", f"Then: {new}"),
    )


def _dropped_said(arguments: dict[str, Any]) -> Confirmation:
    names = {name: arguments[name] for name in ("heading", "citekey", "digest")}
    return Confirmation(
        "Drop this pick?",
        "This takes one pick out of outline.md. The paper stays in your corpus, and other picks "
        "from it stay.",
        (plan_drop(Path(arguments["draft"]), **names).entry,),
    )


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/points/settle",
        154,
        Settled,
        build_dossier_points,
        lambda b: {"draft": draft_of(b), "settle": [word for pair in b.settle for word in pair]},
        said(
            "Record your answer?",
            "This records in `{draft}`'s dossier which reworded points are the same and which "
            "you cut.",
        ),
        watched,
        writes=the_draft,
        label="Record your answer",
    ),
    AuthoredRoute(
        "/api/draft/dossier/stage",
        155,
        Staged,
        build_dossier_stage,
        lambda b: {"draft": draft_of(b), "stage": b.stage},
        _stage_said,
        watched,
        writes=the_draft,
        label="Move the skeleton on",
    ),
    AuthoredRoute(
        "/api/draft/dossier/init/skeleton",
        156,
        Planned,
        build_dossier_init,
        lambda b: {"draft": draft_of(b), "genre": b.genre, "skeleton": True},
        _planned_said,
        watched,
        writes=the_draft,
        label="Ask for a skeleton first",
    ),
    AuthoredRoute(
        "/api/draft/dossier/rename-heading/apply",
        158,
        Renamed,
        build_dossier_rename_heading,
        lambda b: {"draft": draft_of(b), "old": b.old, "new": b.new, "apply": True},
        _renamed_said,
        watched,
        writes=the_draft,
        label="Use the draft's heading",
    ),
    AuthoredRoute(
        "/api/draft/dossier/drop-pick/apply",
        160,
        DroppedPick,
        build_dossier_drop_pick,
        lambda b: {
            "draft": draft_of(b),
            "heading": b.heading,
            "citekey": b.citekey,
            "digest": b.digest,
            "apply": True,
        },
        _dropped_said,
        watched,
        writes=the_draft,
        label="Drop the pick",
    ),
)
