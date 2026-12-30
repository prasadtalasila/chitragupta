"""`draft query list`, `show`, `summary` and `delete`."""

from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.query import _store
from chitragupta.core.draft.query._changed import corpus_digest
from chitragupta.core.draft.query._collections import QueryCollection, slug_of
from chitragupta.core.draft.query._copy import copied
from chitragupta.core.draft.query._papers import QueryPaper, passages_of
from chitragupta.core.draft.query._passages import Mode, ref_of
from chitragupta.core.draft.query._store import QuerySummary, SavedQuery
from chitragupta.core.draft.query._summary import DEFAULT_WORDS, check_summary, refuse_length
from chitragupta.core.corpus.retrieval import query_terms
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused

EMPTY = "A summary cannot be empty."


class SavedRow(TypedDict):
    id: str
    query: str
    mode: Mode
    collection: QueryCollection | None
    saved_at: str
    papers: int
    passages: int
    summary: bool
    # Any parsed paper counts, whether or not the query found it.
    changed: bool


class QueryListPayload(Envelope, results.Noted):
    find: str | None
    queries: list[SavedRow]
    # Ids of damaged files, which can only be deleted.
    unreadable: list[str]
    # Ids of files that a later version of chitragupta wrote.
    later: list[str]


class QueryShowPayload(Envelope, results.Noted):
    id: str
    query: str
    mode: Mode
    collection: QueryCollection | None
    # The words a keyword query is searched on now; empty for a semantic one.
    terms: list[str]
    k: int
    reranked: bool
    saved_at: str
    papers: list[QueryPaper]
    summary: QuerySummary | None
    changed: bool
    copied: str | None


class QueryDeletedPayload(Envelope, results.Noted):
    id: str


def _searched(held: SavedQuery) -> tuple[Mode, str | None]:
    return held["mode"], slug_of(held["collection"])


def shown(held: SavedQuery, *, copy: bool = False) -> QueryShowPayload:
    text = None
    if copy:
        text = copied(
            held["query"],
            held["mode"],
            held["saved_at"],
            held["papers"],
            held["summary"],
            held["collection"],
        )
    return QueryShowPayload(  # type: ignore[typeddict-item]
        **{name: value for name, value in held.items() if name not in ("v", "corpus")},
        terms=query_terms(held["query"])[0] if held["mode"] == "keyword" else [],
        changed=held["corpus"] != corpus_digest(*_searched(held)),
        copied=text,
    )


@results.command(Invocation("draft query list", Option("find", "--find")))
@ledger.unreadable_refused()
def build_query_list(find: str | None = None) -> QueryListPayload:
    readable, unreadable, later = _store.saved_files()
    wanted = [held for held in readable if (find or "").lower() in held["query"].lower()]
    now = {searched: corpus_digest(*searched) for searched in map(_searched, wanted)}
    return QueryListPayload(
        find=find,
        queries=[
            SavedRow(
                id=held["id"],
                query=held["query"],
                mode=held["mode"],
                collection=held["collection"],
                saved_at=held["saved_at"],
                papers=len(held["papers"]),
                passages=len(passages_of(held["papers"])),
                summary=held["summary"] is not None,
                changed=held["corpus"] != now[_searched(held)],
            )
            for held in wanted
        ],
        unreadable=[] if find else unreadable,
        later=[] if find else later,
    )


@results.command(Invocation("draft query show", Positional("id"), Flag("copy", "--copy")))
@ledger.unreadable_refused()
def build_query_show(id: str, *, copy: bool = False) -> QueryShowPayload:  # pylint: disable=redefined-builtin
    return shown(_store.load(id), copy=copy)


# The summary arrives on stdin and is no argument.
@results.command(
    Invocation(
        "draft query summary",
        Positional("id"),
        Option("words", "--words", kind="int", default=DEFAULT_WORDS),
    )
)
@ledger.unreadable_refused()
def build_query_summary(
    id: str,  # pylint: disable=redefined-builtin
    text: str,
    *,
    words: int = DEFAULT_WORDS,
) -> QueryShowPayload:
    refuse_length(words)
    if not text.strip():
        raise UsageRefused(EMPTY)
    given = passages_of(_store.load(id)["papers"])
    session = run_session()
    summary = QuerySummary(
        text=text.strip(),
        written=_store.now(),
        harness=session[0] if session else None,
        model=None,
        given=[ref_of(passage) for passage in given],
        check=check_summary(text, given, words),
    )
    return shown(_store.attach_summary(id, summary))


@results.command(Invocation("draft query delete", Positional("id")))
def build_query_delete(id: str) -> QueryDeletedPayload:  # pylint: disable=redefined-builtin
    _store.delete(id)
    return QueryDeletedPayload(id=id)
