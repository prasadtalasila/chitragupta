"""The drafting layer's tier-4 routes."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, StringConstraints

from chitragupta.core import config
from chitragupta.core.draft.dossier import GENRES
from chitragupta.core.draft.dossier._draft_fingerprint import build_dossier_stamp
from chitragupta.core.draft.dossier._acronyms import build_dossier_acronyms_suggest
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._language import build_dossier_set_language, check_language
from chitragupta.core.draft.dossier._prune import build_dossier_prune
from chitragupta.core.draft.dossier._renames import build_dossier_apply_renames
from chitragupta.core.draft.dossier._retrieval import build_dossier_mark_revision
from chitragupta.core.draft.dossier._rollback import build_dossier_rollback, plan_rollback
from chitragupta.core.draft.dossier._skeleton import EXISTS, build_dossier_skeleton, outline_of
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot, check_label
from chitragupta.core.draft.references import build_references, papers_cited, plan_references
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.policy.scope import draft_problem
from chitragupta.core.reference_entries import MissingCitekey
from chitragupta.core.references_section import is_reference_title
from chitragupta.core.refusals import Conflict, NotFound, Refusal
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, dossier_files
from chitragupta.webapp._routes._reads import Many, Text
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


class Snapshotted(Labelled):
    new_revision: bool = False


class Versioned(OnDraft):
    version: Label


class MaybeLabelled(OnDraft):
    label: Label | None = None


class Language(OnDraft):
    language: Text


class Pruned(OnDraft):
    citekeys: Many = ()


class Referenced(OnDraft):
    heading: Text | None = None


def the_draft(arguments: dict[str, Any]) -> tuple[str, ...]:
    return (arguments["draft"],)


class Init(OnDraft):
    genre: Literal[GENRES]  # type: ignore[valid-type]


def draft_of(body: OnDraft) -> str:
    return confined(body.draft, "draft", DRAFTS)


Arguments = Callable[[Any], dict[str, Any]]


def drafted(**extra: Any) -> Arguments:
    return lambda body: {"draft": draft_of(body), **extra}


def watched(arguments: dict[str, Any]) -> list[Path]:
    return dossier_files(arguments["draft"])


def said(title: str, text: str) -> Callable[[dict[str, Any]], Confirmation]:
    return lambda arguments: Confirmation(title, text.format(**arguments))


# Refused here as `skeleton_said` does, while the label can still be changed in the dialog.
def _snapshot_said(arguments: dict[str, Any]) -> Confirmation:
    check_label(arguments["draft"], arguments["label"])
    text = (
        f"This keeps `{arguments['draft']}` as it is now, labelled `{arguments['label']}`, as its "
        "next numbered version."
    )
    if arguments["new_revision"]:
        text += " It also starts a new revision pass in the retrieval log."
    return Confirmation("Take a snapshot?", text)


# Refused before the dialog can write, as the core would refuse it after.
def _language_said(arguments: dict[str, Any]) -> Confirmation:
    try:
        check_language(arguments["language"])
    except ValueError as exc:
        raise Refusal(str(exc)) from exc
    return Confirmation(
        "Set the language?",
        f"This records {arguments['language']} as `{arguments['draft']}`'s language in its "
        "scope.md, which draft style and the skills then write to.",
    )


def _references_said(arguments: dict[str, Any]) -> Confirmation:
    draft = arguments["draft"]
    try:
        plan = plan_references(draft, arguments["heading"])
    except MissingCitekey as exc:
        raise NotFound(
            f"`{draft}` cites what is not in your corpus: {', '.join(exc.citekeys)}. Sync the "
            "corpus or correct the citation first."
        ) from exc
    if not plan.citekeys:
        raise Refusal(f"`{draft}` cites {plan.cites}, so there are no references to write.")
    where = (
        f"in place of `{plan.replaces}` and everything under it, up to the next heading"
        if plan.replaces
        else "at the end of the draft"
    )
    text = (
        f"This lists {papers_cited(plan.citekeys)} `{draft}` cites, from the ledger, under "
        f"`## {plan.heading}`, {where}. The rest of the text stays, and the draft is gated after."
    )
    if plan.more:
        text += (
            f" The draft has {plan.more + 1} reference sections: only this first one is replaced."
        )
    if plan.namesake:
        text += (
            f" The draft already has a section called `{plan.heading}`, which stays, so it will "
            "have two of that name."
        )
    if not is_reference_title(plan.heading):
        text += (
            f" A later run will not find a section called `{plan.heading}` and will add "
            "another: it looks for References, Bibliography or Works cited, numbered or not."
        )
    return Confirmation("Write the references?", text)


def drafted_version(body: Versioned) -> dict[str, Any]:
    return {"draft": draft_of(body), "version": body.version, "force": True}


def _rollback_said(arguments: dict[str, Any]) -> Confirmation:
    plan = plan_rollback(Path(arguments["draft"]), arguments["version"])
    return Confirmation(
        "Roll back the draft?",
        f"This writes `{arguments['draft']}`, its figures and its dossier back as version "
        f"{plan.version} holds them: {len(plan.restore)} files. Files made since are left.",
        (
            *(
                f"It {'overwrites' if path.exists() else 'creates'} {draft_relpath(path)}."
                for path in plan.restore
            ),
            *(f"It leaves {draft_relpath(path)}." for path in plan.left),
            "A before-rollback snapshot is taken first, so this can itself be rolled back.",
        ),
    )


def _rollback_watch(arguments: dict[str, Any]) -> list[Path]:
    plan = plan_rollback(Path(arguments["draft"]), arguments["version"])
    return [*plan.restore, *plan.left, *plan.held.values()]


SKELETON_WORDS = (
    "This writes outline.md from `{draft}`'s title and headings, with no brief, claim or "
    "query. An existing outline.md is never replaced."
)


# Said before the dialog opens, so it never offers a write the core would refuse.
def skeleton_said(arguments: dict[str, Any]) -> Confirmation:
    outline = outline_of(Path(arguments["draft"]))
    if outline.exists():
        raise Conflict(EXISTS.format(outline=draft_relpath(outline)))
    return Confirmation("Write the outline from the draft?", SKELETON_WORDS.format(**arguments))


INIT = (
    "This creates `{draft}`'s dossier for a {genre}: scope.md and the empty files a "
    "genre skill fills, and records the corpus it starts from."
)

ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/init",
        11,
        Init,
        build_dossier_init,
        lambda b: {"draft": draft_of(b), "genre": b.genre, "outline": False},
        said("Create the dossier?", INIT),
        watched,
        writes=the_draft,
    ),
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
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/snapshot",
        16,
        Snapshotted,
        build_dossier_snapshot,
        lambda b: {"draft": draft_of(b), "label": b.label, "new_revision": b.new_revision},
        _snapshot_said,
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/stamp",
        18,
        OnDraft,
        build_dossier_stamp,
        drafted(),
        said(
            "Stamp the dossier?",
            "This records `{draft}`'s current text and corpus in its scope.md as the point the "
            "agent starts from. If you edited the draft by hand since the last stamp, the agent's "
            "next revision will not notice those edits.",
        ),
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/skeleton",
        98,
        OnDraft,
        build_dossier_skeleton,
        drafted(),
        skeleton_said,
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/apply-renames",
        15,
        OnDraft,
        build_dossier_apply_renames,
        drafted(),
        said(
            "Apply the renames?",
            "This swaps each citekey that sync recorded as renamed, in `{draft}` and its "
            "dossier, removes a rejected duplicate of a paper the draft keeps from "
            "`rejected.md`, and gates the draft after.",
        ),
        watched,
        the_draft,
        the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/prune/apply",
        22,
        Pruned,
        build_dossier_prune,
        lambda b: {"draft": draft_of(b), "citekeys": list(b.citekeys) or None, "apply": True},
        said(
            "Prune the evidence?",
            "This removes from `{draft}`'s evidence.md each block whose citekey the draft no "
            "longer cites, or only the ones named.",
        ),
        watched,
        the_draft,
    ),
    AuthoredRoute(
        "/api/draft/references",
        37,
        Referenced,
        build_references,
        lambda b: {"draft": draft_of(b), "heading": b.heading or "References"},
        _references_said,
        watched,
        the_draft,
        the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/set-language",
        25,
        Language,
        build_dossier_set_language,
        lambda b: {"draft": draft_of(b), "language": b.language},
        _language_said,
        watched,
        writes=the_draft,
    ),
    AuthoredRoute(
        "/api/draft/dossier/acronyms-suggest/apply",
        27,
        OnDraft,
        build_dossier_acronyms_suggest,
        drafted(apply=True),
        said(
            "Add the suggested acronyms?",
            "This adds each acronym `{draft}` uses and the project's acronyms file lacks "
            "to that file.",
        ),
        lambda arguments: [*dossier_files(arguments["draft"]), config.ACRONYMS_PATH],
    ),
    AuthoredRoute(
        "/api/draft/dossier/rollback/force",
        112,
        Versioned,
        build_dossier_rollback,
        drafted_version,
        _rollback_said,
        _rollback_watch,
        gate=the_draft,
    ),
)
