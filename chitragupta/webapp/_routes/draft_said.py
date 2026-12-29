"""What a person is told before a draft's label, language or references are written."""

from pathlib import Path
from typing import Any

from chitragupta.core.draft.dossier._language import check_language
from chitragupta.core.draft.dossier._versions_commands import (
    check_label,
    unchanged_since,
    unchanged_words,
)
from chitragupta.core.draft.references import papers_cited, plan_references
from chitragupta.core.reference_entries import MissingCitekey
from chitragupta.core.draft.references_section import is_reference_title
from chitragupta.core.refusals import NotFound, Refusal
from chitragupta.webapp._routes._authored import Confirmation

SNAPSHOT = "Take a snapshot?"
PASS = "Start a revision pass"


def snapshot_said(arguments: dict[str, Any]) -> Confirmation:
    label = arguments["label"]
    if label:
        # Refused here, while the label can still be changed in the dialog.
        check_label(arguments["draft"], label)
    held = unchanged_since(Path(arguments["draft"]))
    if held is not None:
        return _nothing_changed(unchanged_words(held), label, arguments["new_revision"])
    if not label:
        return Confirmation(SNAPSHOT, "Give the label first.", blocked=True)
    text = (
        f"This keeps `{arguments['draft']}` as it is now, labelled `{label}`, as its next "
        "numbered version."
    )
    if arguments["new_revision"]:
        text += " It also starts a new revision pass in the retrieval log."
    return Confirmation(SNAPSHOT, text)


def _nothing_changed(unchanged: str, label: str, new_revision: bool) -> Confirmation:
    since = f"{unchanged}, so"
    if not new_revision:
        return Confirmation(SNAPSHOT, f"{since} there is no new version to take.", blocked=True)
    text = (
        f"{since} this takes no new version and only starts a new revision pass in the retrieval "
        f"log, labelled `{label}`."
        if label
        else f"{since} this only starts a new revision pass: give it a label first."
    )
    return Confirmation(f"{PASS}?", text, action=PASS, blocked=not label)


# Refused before the dialog can write, as the core would refuse it after.
def language_said(arguments: dict[str, Any]) -> Confirmation:
    try:
        check_language(arguments["language"])
    except ValueError as exc:
        raise Refusal(str(exc)) from exc
    return Confirmation(
        "Set the language?",
        f"This records {arguments['language']} as `{arguments['draft']}`'s language in its "
        "scope.md, which draft style and the skills then write to.",
    )


def references_said(arguments: dict[str, Any]) -> Confirmation:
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
        f"This lists {papers_cited(plan.citekeys)} `{draft}` cites, from your corpus, under "
        f"`## {plan.heading}`, {where}. The rest of the text stays, and the draft's citations are "
        "checked after."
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
