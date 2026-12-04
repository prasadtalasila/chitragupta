"""The drafting layer's tier-4 routes: the dossier's bookkeeping, and the
writes that rewrite a draft or its dossier."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from pydantic import AfterValidator, StringConstraints

from chitragupta.core.draft.dossier._draft_fingerprint import build_dossier_stamp
from chitragupta.core.draft.dossier._retrieval import build_dossier_mark_revision
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.core.policy.scope import draft_problem
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, dossier_files
from chitragupta.webapp._routes._writes import Body

MAX_LABEL = 200


def _a_draft(value: str) -> str:
    problem = draft_problem(value)
    if problem:
        raise ValueError(problem)
    return value


DraftPath = Annotated[
    str, StringConstraints(min_length=1, max_length=MAX_PATH), AfterValidator(_a_draft)
]
Label = Annotated[str, StringConstraints(min_length=1, max_length=MAX_LABEL)]


class OnDraft(Body):
    draft: DraftPath


class Labelled(OnDraft):
    label: Label


class MaybeLabelled(OnDraft):
    label: Label | None = None


def draft_of(body: OnDraft) -> str:
    return confined(body.draft, "draft", DRAFTS)


Arguments = Callable[[Any], dict[str, Any]]


def drafted(**extra: Any) -> Arguments:
    return lambda body: {"draft": draft_of(body), **extra}


def watched(arguments: dict[str, Any]) -> list[Path]:
    return dossier_files(arguments["draft"])


def said(title: str, text: str) -> Callable[[dict[str, Any]], Confirmation]:
    return lambda arguments: Confirmation(title, text.format(**arguments))


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/mark-revision",
        14,
        MaybeLabelled,
        build_dossier_mark_revision,
        lambda b: {"draft": draft_of(b), "label": b.label or ""},
        said(
            "Mark a revision?",
            "This logs a revision marker in `{draft}`'s retrieval.md and snapshots the "
            "draft if it changed since its last snapshot.",
        ),
        watched,
    ),
    AuthoredRoute(
        "/api/draft/dossier/snapshot",
        16,
        Labelled,
        build_dossier_snapshot,
        lambda b: {"draft": draft_of(b), "label": b.label},
        said(
            "Take a snapshot?",
            "This keeps `{draft}` as it is now, labelled `{label}`, as its next numbered version.",
        ),
        watched,
    ),
    AuthoredRoute(
        "/api/draft/dossier/stamp",
        18,
        OnDraft,
        build_dossier_stamp,
        drafted(),
        said(
            "Stamp the dossier?",
            "This records `{draft}`'s current fingerprint and corpus in its scope.md, so "
            "status stops reporting it as changed.",
        ),
        watched,
    ),
)
