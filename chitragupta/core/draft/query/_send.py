"""`draft query send`: a query and its passages, added to one section of a draft's outline in one
write. Neither the summary nor a `claim:` or `brief:` is ever written here.
"""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core._journal_steps import read_held, write_unchanged
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._outline import Pick
from chitragupta.core.draft.dossier._outline_add import add_lines
from chitragupta.core.draft.dossier._pick_command import NO_OUTLINE_FOR_AGENT
from chitragupta.core.draft.dossier._picks import NO_OUTLINE, chosen, no_dossier
from chitragupta.core.draft.dossier._skeleton import outline_of, skeleton_text
from chitragupta.core.draft.query import _store
from chitragupta.core.draft.query._papers import passages_of
from chitragupta.core.draft.query._passages import QueryPassage
from chitragupta.core.envelope import Envelope
from chitragupta.core.failures import decoded
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.policy import scope
from chitragupta.core.refusals import Conflict, UsageRefused, WriteScopeRefused

NO_SUCH = "The saved query has no passage {number}: `draft query show` prints their numbers."
NOT_PICKABLE = "Passage {number} has no number in its paper, so it cannot be picked."


class Sent(TypedDict):
    draft: str
    outline: str
    heading: str
    # The lines added, or that would be; what the section holds already is in neither.
    queries: list[str]
    picks: list[str]
    # There was no outline, so one is built from the draft's headings first.
    skeleton: bool
    # Whether anything was written.
    applied: bool


class QuerySendPayload(Sent, Envelope, results.Noted):
    pass


def send(draft: Path, heading: str, query: str, picks: list[Pick], *, apply: bool) -> Sent:
    if not dossier_dir(draft).is_dir():
        raise no_dossier(draft)
    outline = outline_of(draft)
    held = read_held(outline)
    skeleton = held is None
    if skeleton and not draft.is_file():
        raise Conflict(NO_OUTLINE)
    if skeleton and apply and not scope.load().unrestricted:
        raise WriteScopeRefused(NO_OUTLINE_FOR_AGENT.format(draft=draft_relpath(draft)))
    text = skeleton_text(draft) if held is None else decoded(held, outline)
    added = add_lines(text, heading, query, picks)
    written = apply and bool(added.queries or added.picks)
    if written:
        write_unchanged("The pick", outline, held, added.text.encode("utf-8"))
    return Sent(
        draft=draft_relpath(draft),
        outline=draft_relpath(outline),
        heading=heading,
        queries=added.queries,
        picks=added.picks,
        skeleton=skeleton,
        applied=written,
    )


def _numbered(saved: dict[int, QueryPassage], number: int) -> Pick:
    passage = saved.get(number)
    if passage is None:
        raise UsageRefused(NO_SUCH.format(number=number))
    return picked(passage)


def picked(passage: QueryPassage) -> Pick:
    """Read from the paper again, so a changed one is refused."""
    if not passage["pickable"]:
        raise UsageRefused(NOT_PICKABLE.format(number=passage["number"]))
    return chosen(passage["citekey"], passage["index"], passage["digest"])


SEND = Invocation(
    "draft query send",
    Positional("id"),
    Option("draft", "--draft", kind="path"),
    Option("heading", "--heading"),
    Option("passages", "--passages", kind="words"),
    Flag("apply", "--apply"),
)


@results.command(SEND)
def build_query_send(
    id: str,  # pylint: disable=redefined-builtin
    *,
    draft: str,
    heading: str,
    passages: list[int] | None = None,
    apply: bool = False,
) -> QuerySendPayload:
    """Without `passages` the query goes alone."""
    held = _store.load(id)
    saved = {passage["number"]: passage for passage in passages_of(held["papers"])}
    picks = [_numbered(saved, number) for number in passages or []]
    return send(  # type: ignore[return-value]
        Path(draft), heading, held["query"], picks, apply=apply
    )
