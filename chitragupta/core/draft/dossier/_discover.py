"""Cross-draft questions answered from the dossiers: read-only, one SQL query
per view over a per-call index, and no citekey is ever produced that a dossier
or draft did not already carry."""

import sqlite3
from contextlib import closing

from chitragupta.core import events, results
from chitragupta.core.draft.dossier import _corpus_rows, known_citekeys
from chitragupta.core.draft.dossier._discover_index import open_index
from chitragupta.core.draft.dossier._discover_views import (
    contested_rows,
    draft_rows,
    find_rows,
    paper_rows,
)
from chitragupta.core.draft.dossier._discover_rows import Collected, Gap, collect, titles
from chitragupta.core.draft.dossier._discover_topics import paper_topics, topic_rows, topics_rows
from chitragupta.core.draft.dossier._discover_shapes import (
    GapRow,
    Row,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, UsageRefused

CANDIDATES = 5
ALL = -1

DISCOVER = Invocation(
    "draft dossier discover",
    Positional("query"),
    Option("paper", "--paper"),
    Option("title", "--title"),
    Option("draft", "--draft"),
    Flag("contested", "--contested"),
    Option("topic", "--topic"),
    Flag("topics", "--topics"),
    Option("limit", "--limit", kind="int", default=20),
)


class DossierDiscoverPayload(Envelope, results.Noted):
    view: str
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


def _title_key(words: str) -> str:
    rows = _corpus_rows()
    if rows is None:
        raise NotFound(
            "No readable ledger to look a title up in. Run `python -m chitragupta.corpus sync`, "
            "or pass the citekey with --paper."
        )
    needles = words.lower().split()
    if not needles:
        raise UsageRefused("--title needs at least one word.")
    found = [r for r in rows if all(n in (r["title"] or "").lower() for n in needles)]
    if not found:
        raise NotFound(
            f"No parsed paper has every word of {words!r} in its title. Find the citekey with "
            f"`python -m chitragupta.draft retrieve search {words!r}`."
        )
    if len(found) > 1:
        listed = "; ".join(f"{r['citekey']} ({r['title']})" for r in found[:CANDIDATES])
        more = f" and {len(found) - CANDIDATES} more" if len(found) > CANDIDATES else ""
        raise UsageRefused(f"{words!r} matches {len(found)} papers: {listed}{more}. Add words.")
    return found[0]["citekey"]


def _resolve_draft(collected: Collected, partial: str) -> str:
    exact = partial.strip("/")
    if exact in collected.drafts:
        return exact
    needle = exact.lower()
    found = [d for d in collected.drafts if needle in d.lower()]
    if not found:
        raise NotFound(
            f"No dossier path contains {partial!r}. Dossiers: {', '.join(collected.drafts)}."
        )
    if len(found) > 1:
        raise UsageRefused(
            f"{partial!r} matches {len(found)} drafts: {', '.join(found)}. Add more of the path."
        )
    return found[0]


def _gaps(gaps: list[Gap]) -> list[GapRow]:
    return [{"draft": g.draft, "file": g.file, "line": g.line, "why": g.why} for g in gaps]


def _only_view(**asked) -> str:
    chosen = [name for name, value in asked.items() if value]
    if len(chosen) != 1:
        raise UsageRefused(
            "Pass exactly one of a text query, --paper, --title, --draft, --contested, "
            "--topic or --topics; "
            f"got {', '.join(chosen) or 'none'}."
        )
    return chosen[0]


def _answer(con: sqlite3.Connection, collected: Collected, **asked) -> list:
    known = known_citekeys()
    if asked["title"]:
        return paper_rows(con, _title_key(asked["title"]), ALL, known, paper_topics(), titles())
    if asked["paper"]:
        return paper_rows(con, asked["paper"], ALL, known, paper_topics(), titles())
    if asked["draft"]:
        return draft_rows(con, _resolve_draft(collected, asked["draft"]), ALL, known, titles())
    if asked["contested"]:
        return contested_rows(con, ALL, known, titles())
    if asked["topic"]:
        return topic_rows(con, asked["topic"], known)
    if asked["topics"]:
        return topics_rows(con)
    return find_rows(con, asked["query"] or "", ALL, known)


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
    limit: int = 20,
) -> DossierDiscoverPayload:
    """Read-only; a missing ledger leaves `in_ledger` None, never an error."""
    asked = {
        "query": query,
        "paper": paper,
        "title": title,
        "draft": draft,
        "contested": contested,
        "topic": topic,
        "topics": topics,
    }
    chosen = _only_view(**asked)
    if limit < 1:
        raise UsageRefused("--limit must be at least 1.")
    collected = collect()
    view = "paper" if title else "find" if chosen == "query" else chosen
    if not collected.drafts and view not in ("topic", "topics"):
        events.note("No dossiers found, so there is nothing to search.")
        return DossierDiscoverPayload(view=view, rows=[], gaps=[], drafts_read=0)
    with closing(open_index(collected)) as con:
        rows = _answer(con, collected, **asked)
    whole = view in ("topic", "topics")
    return DossierDiscoverPayload(
        view=view,
        rows=rows
        if view == "topics"
        else _with_paths(rows if whole else rows[:limit], collected.paths),
        gaps=_gaps(collected.gaps),
        drafts_read=len(collected.drafts),
        truncated=not whole and len(rows) > limit,
        total=len(rows),
    )
