"""Cross-draft questions answered from the dossiers, over a per-call index. No citekey is ever
produced that a dossier or draft did not already carry. Filters combine; a blank call answers every
(draft, citekey) pair.
"""

import sqlite3
from contextlib import closing

from chitragupta.core import events, results
from chitragupta.core.draft.dossier_files import known_citekeys
from chitragupta.core.draft.dossier.discover._filters import (
    ALL,
    GROUPS,
    VERDICTS,
    Ask,
    ask_of,
    choose,
    filters_of,
    given_of,
    group_of,
    summary,
    view_of,
)
from chitragupta.core.draft.dossier.discover._index import open_index
from chitragupta.core.draft.dossier.discover._rows import Gap, collect, titles
from chitragupta.core.draft.dossier.discover._shapes import Filters, GapRow, Row, Summary
from chitragupta.core.draft.dossier.discover._topics import paper_topics, topic_rows, topics_rows
from chitragupta.core.draft.dossier.discover._views import (
    chosen_pairs,
    contested_keys,
    contested_rows,
    draft_rows,
    find_rows,
    paper_rows,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused

ZERO: Summary = {"drafts": 0, "papers": 0, "kept": 0, "rejected": 0, "cited": 0, "citations": 0}

DISCOVER = Invocation(
    "draft dossier discover",
    Positional("query"),
    Option("paper", "--paper"),
    Option("title", "--title"),
    Option("draft", "--draft"),
    Flag("contested", "--contested"),
    Option("topic", "--topic"),
    Flag("topics", "--topics"),
    Option("verdict", "--verdict"),
    Option("group_by", "--group-by"),
    Option("limit", "--limit", kind="int", default=20),
)


class DossierDiscoverPayload(Envelope, results.Noted):
    view: str
    group_by: str
    filters: Filters
    summary: Summary
    rows: list[Row]
    gaps: list[GapRow]
    drafts_read: int
    truncated: bool = False
    total: int = 0


def _with_paths(rows: list, paths: dict[str, str | None]) -> list:
    for row in rows:
        if "draft" in row:
            row["path"] = paths.get(row["draft"])
        for side in ("kept", "rejected", "cited"):
            entries = row.get(side)
            for entry in entries if isinstance(entries, list) else []:
                entry["path"] = paths.get(entry["draft"])
    return rows


def _gaps(gaps: list[Gap]) -> list[GapRow]:
    return [{"draft": g.draft, "file": g.file, "line": g.line, "why": g.why} for g in gaps]


def _answer(con: sqlite3.Connection, view: str, ask: Ask, limit: int) -> tuple[list, int]:
    known = known_citekeys()
    if view in ("topic", "topics"):
        rows = (
            topic_rows(con, ask.topic or "", known)
            if view == "topic"
            else topics_rows(con, ask.paper)
        )
        return rows, len(rows)
    if view == "find":
        found = find_rows(con, ask.query or "", ALL, known)
        return found[:limit], len(found)
    if view == "contested":
        keys = contested_keys(con)
        return contested_rows(con, keys[:limit], known, titles()), len(keys)
    pairs = chosen_pairs(con, by_draft=view == "draft")
    if view == "draft":
        return draft_rows(con, pairs[:limit], known, titles()), len(pairs)
    return paper_rows(con, pairs[:limit], known, paper_topics(), titles()), len(pairs)


@results.command(DISCOVER)
def build_dossier_discover(
    query: str | None = None,
    *,
    paper: str | None = None,
    title: str | None = None,
    draft: str | None = None,
    contested: bool = False,
    topic: str | None = None,
    topics: bool = False,
    verdict: str | None = None,
    group_by: str | None = None,
    limit: int = 20,
) -> DossierDiscoverPayload:
    """A missing ledger leaves `in_ledger` None, never an error."""
    if limit < 1:
        raise UsageRefused("--limit must be at least 1.")
    collected = collect()
    ask = ask_of(
        collected,
        query=query,
        paper=paper,
        title=title,
        draft=draft,
        topic=topic,
        verdict=verdict,
        group_by=group_by,
        contested=contested,
        topics=topics,
    )
    view = view_of(ask, given_of(ask))
    echo = {"view": view, "group_by": group_of(ask, view), "filters": filters_of(ask, title, view)}
    if not collected.drafts and view not in ("topic", "topics"):
        events.note("No dossiers found, so there is nothing to search.")
        return DossierDiscoverPayload(
            **echo,
            summary=ZERO.copy(),
            rows=[],
            gaps=[],
            drafts_read=0,
            truncated=False,
            total=0,
        )
    with closing(open_index(collected)) as con:
        choose(con, ask)
        rows, total = _answer(con, view, ask, limit)
        counted = summary(con)
    if not counted["drafts"] and view not in ("topic", "topics"):
        events.note("No dossier row or draft citation matches every filter given.")
    if ask.verdict and view in ("topic", "topics"):
        events.note(
            "The topic counts are over every verdict; a verdict filter does not narrow them."
        )
    return DossierDiscoverPayload(
        **echo,
        summary=counted,
        rows=rows if view == "topics" else _with_paths(rows, collected.paths),
        gaps=_gaps(collected.gaps),
        drafts_read=len(collected.drafts),
        truncated=total > len(rows),
        total=total,
    )
