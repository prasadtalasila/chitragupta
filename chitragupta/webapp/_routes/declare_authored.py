"""A person's declaration of who wrote a draft's unrecorded text, confirmed with what the core says
it would change.
"""

from pathlib import Path
from typing import Any

from chitragupta.core.draft.authorship import Claim, decided_by, planned, run_open
from chitragupta.core.draft.dossier._declare_author import build_dossier_declare_author
from chitragupta.core.wording import counted
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation
from chitragupta.webapp._routes.draft_authored import Label, OnDraft, draft_of

RUN_INCLUDED = "An agent run is open: what it has written so far is included."


class Declaration(OnDraft):
    author: Label
    at: Label | None = None
    unrecorded: bool = False


def _arguments(body: Declaration) -> dict[str, Any]:
    return {
        "draft": draft_of(body),
        "author": body.author,
        "at": body.at,
        "unrecorded": body.unrecorded,
    }


def _said(arguments: dict[str, Any]) -> Confirmation:
    draft, who = Path(arguments["draft"]), arguments["author"]
    told = planned(draft, Claim(who, arguments["at"], arguments["unrecorded"]))
    where = f"`{arguments['draft']}`"
    if told.snapshot is not None:
        where += f", up to snapshot {told.snapshot}"
    if told.units:
        what = counted(told.units, "unit")
        rest = "Text recorded as somebody else's is not changed."
    else:
        what = counted(told.steps, "step")
        rest = "No word of the present text changes author."
    return Confirmation(
        "Declare the author?",
        f"This records {who} as the author of {what} of {where}. {rest}",
        (RUN_INCLUDED,) if arguments["unrecorded"] and run_open(draft) else (),
    )


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/declare-author",
        137,
        Declaration,
        build_dossier_declare_author,
        _arguments,
        _said,
        lambda arguments: decided_by(Path(arguments["draft"])),
        slow_confirm=True,
        label="Declare author",
    ),
)
