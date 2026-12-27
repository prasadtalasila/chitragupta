"""Saved queries: one file each under `content/queries/`, so one writer cannot lose another's.

A file holds the passages' text, so it can be read after the paper is parsed again.
"""

import json
import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, NamedTuple, TypedDict, get_args

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.query._changed import corpus_digest
from chitragupta.core.draft.query._collections import QueryCollection, named, slug_of
from chitragupta.core.draft.query._papers import QueryPaper
from chitragupta.core.draft.query._passages import (
    Kind,
    Mode,
    PassageRef,
    QueryPassage,
    ref_of,
)
from chitragupta.core.draft.query._summary import DEFAULT_WORDS, SummaryCheck
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

ID = re.compile(r"^\d{8}-[a-z0-9-]{1,40}-[0-9a-f]{6}$")
BAD_ID = "{id!r} is not the id of a saved query. `draft query list` prints them."
GONE = "There is no saved query `{id}`: it was deleted, or never saved here."
ANOTHER = "The saved query `{id}` holds another query. Save this one on its own."
DAMAGED = "The saved query `{id}` is damaged and cannot be read. Delete it to clear it away."
LATER = (
    "The saved query `{id}` was written by a later version of chitragupta. "
    "Update chitragupta to read it."
)
NOT_FROM = "This summary was written from other passages than these. Summarise again."

_SLUG = 40
VERSION = 1


class QueryUnreadable(Conflict):
    REASON = "record_unreadable"


class QueryFromLater(Conflict):
    REASON = "record_unreadable"


class SavedFiles(NamedTuple):
    # Newest first.
    readable: list["SavedQuery"]
    # Ids of the damaged files, and of the ones a later version wrote.
    unreadable: list[str]
    later: list[str]


class QuerySummary(TypedDict):
    text: str
    written: str
    harness: str | None
    model: str | None
    # The passages it was written from.
    given: list[PassageRef]
    check: SummaryCheck


class SavedQuery(TypedDict):
    v: Literal[1]
    id: str
    query: str
    mode: Mode
    collection: QueryCollection | None
    k: int
    reranked: bool
    saved_at: str
    # The digest of the parsed corpus, and of the collection's papers, when it was saved.
    corpus: str
    papers: list[QueryPaper]
    summary: QuerySummary | None


# The query, its mode and its collection's slug: what tells one saved query from another.
Asked = tuple[str, Mode, str | None]


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _new_id(query: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")[:_SLUG].strip("-") or "query"
    return f"{datetime.now():%Y%m%d}-{slug}-{secrets.token_hex(3)}"


def _path(id: str) -> Path:  # pylint: disable=redefined-builtin
    if not ID.fullmatch(id):
        raise UsageRefused(BAD_ID.format(id=id))
    return config.QUERIES_DIR / f"{id}.json"


_OPTIONAL_TEXT = (str, type(None))
_FIELDS: dict[type, dict[str, Any]] = {
    SavedQuery: {"query": str, "k": int, "reranked": bool, "corpus": str, "papers": list},
    QueryCollection: {"slug": str, "name": str},
    QueryPaper: {"citekey": str, "title": _OPTIONAL_TEXT, "year": _OPTIONAL_TEXT, "passages": list},
    QueryPassage: {
        "citekey": str,
        "kind": str,
        "index": int,
        "digest": str,
        "number": int,
        "text": str,
        "page": (int, type(None)),
        "pickable": bool,
    },
    QuerySummary: {
        "text": str,
        "written": str,
        "harness": _OPTIONAL_TEXT,
        "model": _OPTIONAL_TEXT,
        "given": list,
        "check": dict,
    },
    SummaryCheck: {"words": int, "limit": int, "too_long": bool, "unknown": list},
}


_KINDS = get_args(Kind)


def _known(passage: Any) -> bool:
    return _holds(passage, QueryPassage) and passage["kind"] in _KINDS


def _holds(value: Any, shape: type) -> bool:
    return isinstance(value, dict) and all(
        name in value and isinstance(value[name], kind) for name, kind in _FIELDS[shape].items()
    )


def _sound(held: Any) -> bool:
    """Everything a render reads is there, so one damaged file cannot break the list."""
    try:
        return (
            _holds(held, SavedQuery)
            and (held["v"], held["mode"] in ("keyword", "semantic")) == (VERSION, True)
            and (held["collection"] is None or _holds(held["collection"], QueryCollection))
            and datetime.fromisoformat(held["saved_at"]).tzinfo is not None
            and all(
                _holds(paper, QueryPaper) and all(_known(passage) for passage in paper["passages"])
                for paper in held["papers"]
            )
            and (
                held["summary"] is None
                or _holds(held["summary"], QuerySummary)
                and _holds(held["summary"]["check"], SummaryCheck)
            )
        )
    except (KeyError, TypeError, ValueError):
        return False


def _default_limit(held: Any) -> None:
    """A summary filed before its check held its limit was asked for the default."""
    check = held.get("summary") if isinstance(held, dict) else None
    check = check.get("check") if isinstance(check, dict) else None
    if isinstance(check, dict):
        check.setdefault("limit", DEFAULT_WORDS)


def load(id: str) -> SavedQuery:  # pylint: disable=redefined-builtin
    path = _path(id)
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise NotFound(GONE.format(id=id)) from None
    except (OSError, ValueError) as exc:
        raise QueryUnreadable(DAMAGED.format(id=id)) from exc
    if isinstance(held, dict) and isinstance(held.get("v"), int) and held["v"] > VERSION:
        raise QueryFromLater(LATER.format(id=id))
    _default_limit(held)
    if not _sound(held):
        raise QueryUnreadable(DAMAGED.format(id=id))
    return SavedQuery(**{**held, "id": id})  # type: ignore[typeddict-item]


def _write(held: SavedQuery) -> SavedQuery:
    config.QUERIES_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(held, indent=2, ensure_ascii=False) + "\n"
    write_atomically(_path(held["id"]), text)
    return held


def _written_from(summary: QuerySummary, papers: list[QueryPaper]) -> bool:
    shown = [ref_of(passage) for paper in papers for passage in paper["passages"]]
    return all(ref in shown for ref in summary["given"])


def save(
    query: str,
    mode: Mode,
    k: int,
    papers: list[QueryPaper],
    *,
    collection: str | None = None,
    id: str | None = None,  # pylint: disable=redefined-builtin
    summary: QuerySummary | None = None,
) -> SavedQuery:
    """With `id`, rewrites that file and keeps its summary unless given another, or unless `papers`
    no longer holds a passage it was written from; `NotFound` when it
    was deleted meanwhile, `Conflict` when it holds another query, mode or
    collection. That file's own collection may have left the `.bib`, so it is not looked up again.
    """
    if summary is not None and not _written_from(summary, papers):
        raise Conflict(NOT_FROM)
    if id is None:
        within = named(collection)
    else:
        held = load(id)
        within = held["collection"]
        if _asked(held) != (query, mode, collection):
            raise Conflict(ANOTHER.format(id=id))
        kept = held["summary"]
        summary = summary or (kept if kept and _written_from(kept, papers) else None)
    return _write(
        SavedQuery(
            v=1,
            id=id or _new_id(query),
            query=query,
            mode=mode,
            collection=within,
            k=k,
            reranked=mode == "semantic" and config.RERANK,
            saved_at=now(),
            corpus=corpus_digest(mode, slug_of(within)),
            papers=papers,
            summary=summary,
        )
    )


def _asked(held: SavedQuery) -> Asked:
    return held["query"], held["mode"], slug_of(held["collection"])


def attach_summary(
    id: str,  # pylint: disable=redefined-builtin
    summary: QuerySummary,
    asked: Asked | None = None,
) -> SavedQuery:
    """`Conflict` when the file holds another query than `asked`, the one that was summarised, or
    no longer holds the passages it was written from."""
    held = load(id)
    if asked is not None and _asked(held) != asked:
        raise Conflict(ANOTHER.format(id=id))
    if not _written_from(summary, held["papers"]):
        raise Conflict(NOT_FROM)
    return _write({**held, "summary": summary})


def delete(id: str) -> None:  # pylint: disable=redefined-builtin
    try:
        _path(id).unlink()
    except FileNotFoundError:
        raise NotFound(GONE.format(id=id)) from None


def saved_files() -> SavedFiles:
    readable: list[SavedQuery] = []
    unreadable, later = [], []
    for path in sorted(config.QUERIES_DIR.glob("*.json")):
        if not ID.fullmatch(path.stem):
            continue
        try:
            readable.append(load(path.stem))
        except QueryUnreadable:
            unreadable.append(path.stem)
        except QueryFromLater:
            later.append(path.stem)
        except NotFound:
            continue
    readable.sort(key=lambda held: datetime.fromisoformat(held["saved_at"]), reverse=True)
    return SavedFiles(readable, unreadable, later)
