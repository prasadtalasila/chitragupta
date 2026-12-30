"""A reader report saved by a conversation that may only read: unasked only for a reading the webapp
follows, since a line beside the draft then says that it runs.
"""

import json
from pathlib import Path
from typing import NamedTuple

from chitragupta.core.policy import cards, draft_paths, lines, new_card, reads
from chitragupta.core.policy.actions import Decision, Layout, allow
from chitragupta.core.policy.scope import Scope

_FLAGS = ("--alone", "--brief", "--json")
_OPTIONS = {**dict.fromkeys(_FLAGS, "flag"), **dict.fromkeys(("--card", "--formats"), "once")}


class Asked(NamedTuple):
    draft: str
    card: str
    prints: bool


def asked(rest: tuple[str, ...], layout: Layout) -> Asked | None:
    """`rest`: the words after `review reader`. None when they name no draft and card for sure."""
    found = cards.parsed(rest, _OPTIONS)
    if found is None or len(found[0]) != 1 or not found[1].get("--card"):
        return None
    draft = draft_paths.draft_named(layout.roots, reads.resolved(layout, found[0][0]))
    return None if draft is None else Asked(draft, found[1]["--card"], "--brief" in found[1])


def _carries(rest: tuple[str, ...], option: str) -> bool:
    return any(lines.abbreviates(word, option) for word in rest)


def _ask(draft: str | None, card: str | None) -> Decision:
    named = [f"The draft: `{draft}`."] if draft else []
    named += [f"The card: `{card}`."] if card else []
    return Decision("ask", "reading", card=" ".join([cards.WHY["reading"], *named]))


def command(rest: tuple[str, ...], scope: Scope, layout: Layout) -> Decision:
    # With no card nothing is filed, and what the reader knows has its own row, which asks.
    marks = _carries(rest, "--knows") or _carries(rest, "--forgets")
    if marks or not _carries(rest, "--card"):
        return allow("listed")
    found = asked(rest, layout)
    if found is None:
        return _ask(None, None)
    if found.prints or (found.draft, found.card) in scope.readings:
        return allow("listed")
    return _ask(found.draft, found.card)


def _card(text: str | None) -> str | None:
    try:
        said = json.loads(text or "null")
    except (ValueError, RecursionError):
        return None
    card = said.get("card") if isinstance(said, dict) else None
    named = isinstance(card, str) and (card == new_card.DRAFT_READER or new_card.can_name(card))
    return card if named else None


def hand_over(path: Path, text: str | None, scope: Scope, layout: Layout) -> Decision | None:
    """`path` must be resolved. None when it is no draft's hand-over."""
    drafts = draft_paths.handed_over(layout.roots, path)
    if not drafts:
        return None
    card = _card(text)
    if any(draft in drafts and card in (None, named) for draft, named in scope.readings):
        return allow("listed")
    return _ask(" or ".join(drafts), card)


def write_asked(
    path: str, resolved: Path, text: str | None, scope: Scope, layout: Layout
) -> Decision | None:
    """Of a write that would ask: a reader's hand-over, or a new card saved in a terminal. None for
    any other.
    """
    if scope.only_reads:
        return hand_over(resolved, text, scope, layout)
    new = scope.terminal and new_card.writable(layout, path)
    return allow("listed") if new else None
