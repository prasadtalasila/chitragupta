"""`draft dossier pick`: where a pick on a draft can go, the line it would
add, and with `--apply` the pick itself. The webapp's pick routes run the
same two builders."""

from pathlib import Path
from typing import Literal

from chitragupta.core import results
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._picks import (
    PickAdded,
    PickTargets,
    add_pick,
    chosen_by_prefix,
    pick_line,
    pick_targets,
    undossiered,
)
from chitragupta.core.draft.dossier._skeleton import outline_of
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.policy import scope
from chitragupta.core.refusals import UsageRefused, WriteScopeRefused

NO_OUTLINE_FOR_AGENT = (
    "`{draft}` has no outline yet, and only a person starts one: ask them to run "
    "`chitragupta draft dossier skeleton {draft}` in a terminal, or to pick a passage "
    "from the webapp, before an agent picks into it."
)
APPLY_NEEDS = "--apply needs the draft and all of --heading, --citekey, --passage and --digest."
BAD_HEADING = (
    "A heading is one line of printable text, not starting with `#`, with no space at either end."
)
PARTIAL = "Give all of --heading, --citekey, --passage and --digest, or none of them."

INVOCATION = Invocation(
    "draft dossier pick",
    Positional("draft", kind="path"),
    Option("heading", "--heading"),
    Option("citekey", "--citekey"),
    Option("passage", "--passage", kind="int"),
    Option("digest", "--digest"),
    Flag("apply", "--apply"),
)


class PickTargetsDocument(Envelope, results.Noted):
    view: Literal["targets"]
    targets: PickTargets | None
    undossiered: list[str]
    would_add: str | None


class PickAddedDocument(PickAdded, Envelope, results.Noted):
    view: Literal["picked"]


# The heading is written into outline.md as `## {heading}`: one more line must not ride in with it.
def _heading_problem(heading: str) -> bool:
    return (
        not heading
        or heading != heading.strip()
        or heading.startswith("#")
        or not heading.isprintable()
    )


def _given(*values: object) -> bool:
    named = [value is not None for value in values]
    if any(named) and not all(named):
        raise UsageRefused(PARTIAL)
    return all(named)


def _targets(draft: str | None, would: str | None) -> PickTargetsDocument:
    return PickTargetsDocument(  # type: ignore[typeddict-item]
        view="targets",
        targets=None if draft is None else pick_targets(Path(draft)),
        undossiered=undossiered(),
        would_add=would,
    )


@results.command(INVOCATION)
def build_dossier_pick(
    draft: str | None = None,
    heading: str | None = None,
    citekey: str | None = None,
    passage: int | None = None,
    digest: str | None = None,
    *,
    apply: bool = False,
) -> PickTargetsDocument | PickAddedDocument:
    named = _given(heading, citekey, passage, digest)
    if named and _heading_problem(heading):  # type: ignore[arg-type]
        raise UsageRefused(BAD_HEADING)
    if apply and (draft is None or not named):
        raise UsageRefused(APPLY_NEEDS)
    pick = chosen_by_prefix(citekey, passage, digest) if named else None  # type: ignore[arg-type]
    if not apply:
        return _targets(draft, None if pick is None else pick_line(pick))
    path = Path(draft)  # type: ignore[arg-type]
    if not outline_of(path).exists() and not scope.load().unrestricted:
        raise WriteScopeRefused(NO_OUTLINE_FOR_AGENT.format(draft=draft_relpath(path)))
    added = add_pick(path, heading, pick)  # type: ignore[arg-type]
    return PickAddedDocument(view="picked", **added)  # type: ignore[typeddict-item]
