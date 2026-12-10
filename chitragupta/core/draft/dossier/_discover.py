"""Cross-draft questions answered from the dossiers: read-only, one SQL query
per view over a per-call index, and no citekey is ever produced that a dossier
or draft did not already carry."""

import sqlite3
from contextlib import closing

from chitragupta.core import events, results
from chitragupta.core.draft.dossier import _corpus_rows, known_citekeys
from chitragupta.core.draft.dossier._discover_index import open_index, search
from chitragupta.core.draft.dossier._discover_rows import Collected, Gap, collect
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, UsageRefused

CANDIDATES = 5

DISCOVER = Invocation(
    "draft dossier discover",
    Positional("query"),
    Option("paper", "--paper"),
    Option("title", "--title"),
    Option("draft", "--draft"),
    Flag("contested", "--contested"),
    Option("limit", "--limit", kind="int", default=20),
)


class DossierDiscoverPayload(Envelope, results.Noted):
    view: str
    rows: list[dict]
    gaps: list[dict]
    drafts_read: int
    truncated: bool = False


def _with_paths(rows: list[dict], paths: dict[str, str | None]) -> list[dict]:
    for row in rows:
        if "draft" in row:
            row["path"] = paths.get(row["draft"])
        for side in ("kept", "rejected"):
            for entry in row.get(side, []):
                entry["path"] = paths.get(entry["draft"])
    return rows


def _flag(known: set[str] | None, citekey: str) -> bool | None:
    return None if known is None else citekey in known


def _title_key(words: str) -> str:
    rows = _corpus_rows()
    if rows is None:
        raise NotFound(
            "No readable ledger to look a title up in. Run `python -m chitragupta.corpus sync`, "
            "or pass the citekey with --paper."
        )
    needles = words.lower().split()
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


def _paper_rows(
    con: sqlite3.Connection, citekey: str, limit: int, known: set[str] | None
) -> list[dict]:
    drafts = [
        r["draft"]
        for r in con.execute(
            "SELECT draft FROM judgements WHERE citekey = ? UNION"
            " SELECT draft FROM citations WHERE citekey = ? ORDER BY draft LIMIT ?",
            (citekey, citekey, limit),
        )
    ]
    if not drafts:
        raise NotFound(
            f"No dossier or draft mentions {citekey}. Search the dossiers' text with "
            f'`python -m chitragupta.draft dossier discover "<text>"`.'
        )
    rows = []
    for name in drafts:
        judged = con.execute(
            "SELECT verdict, relevance, claim, query, reason FROM judgements"
            " WHERE citekey = ? AND draft = ? ORDER BY verdict",
            (citekey, name),
        ).fetchall()
        cited = con.execute(
            "SELECT section, line, text FROM citations WHERE citekey = ? AND draft = ?"
            " ORDER BY line",
            (citekey, name),
        ).fetchall()
        rows.append(
            {
                "draft": name,
                "citekey": citekey,
                "in_ledger": _flag(known, citekey),
                "verdicts": [j["verdict"] for j in judged],
                "judgements": [dict(j) for j in judged],
                "citations": [dict(c) for c in cited],
            }
        )
    return rows


def _resolve_draft(collected: Collected, partial: str) -> str:
    needle = partial.lower().strip("/")
    if needle in collected.drafts:
        return needle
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


def _draft_rows(
    con: sqlite3.Connection, name: str, limit: int, known: set[str] | None
) -> list[dict]:
    keys = [
        r["citekey"]
        for r in con.execute(
            "SELECT citekey FROM judgements WHERE draft = ? UNION"
            " SELECT citekey FROM citations WHERE draft = ? ORDER BY citekey LIMIT ?",
            (name, name, limit),
        )
    ]
    rows = []
    for key in keys:
        judged = con.execute(
            "SELECT verdict, reason FROM judgements WHERE draft = ? AND citekey = ?"
            " ORDER BY verdict",
            (name, key),
        ).fetchall()
        cited = con.execute(
            "SELECT section, line FROM citations WHERE draft = ? AND citekey = ? ORDER BY line",
            (name, key),
        ).fetchall()
        rows.append(
            {
                "draft": name,
                "citekey": key,
                "in_ledger": _flag(known, key),
                "verdicts": [j["verdict"] for j in judged],
                "reasons": [j["reason"] for j in judged if j["reason"]],
                "cited": bool(cited),
                "sections": sorted({c["section"] for c in cited if c["section"]}),
            }
        )
    return rows


def _contested_rows(con: sqlite3.Connection, limit: int, known: set[str] | None) -> list[dict]:
    keys = [
        r["citekey"]
        for r in con.execute(
            "SELECT citekey FROM judgements GROUP BY citekey"
            " HAVING SUM(verdict = 'kept') > 0 AND SUM(verdict = 'rejected') > 0"
            " ORDER BY citekey LIMIT ?",
            (limit,),
        )
    ]
    rows = []
    for key in keys:
        kept = con.execute(
            "SELECT draft, relevance, claim FROM judgements WHERE citekey = ? AND verdict = 'kept'"
            " ORDER BY draft",
            (key,),
        ).fetchall()
        rejected = con.execute(
            "SELECT draft, query, reason FROM judgements WHERE citekey = ?"
            " AND verdict = 'rejected' ORDER BY draft",
            (key,),
        ).fetchall()
        rows.append(
            {
                "citekey": key,
                "in_ledger": _flag(known, key),
                "drafts": sorted({r["draft"] for r in kept} | {r["draft"] for r in rejected}),
                "across_drafts": any(k["draft"] != r["draft"] for k in kept for r in rejected),
                "kept": [dict(r) for r in kept],
                "rejected": [dict(r) for r in rejected],
            }
        )
    return rows


def _find_rows(
    con: sqlite3.Connection, text: str, limit: int, known: set[str] | None
) -> list[dict]:
    return [
        {
            "kind": r["kind"],
            "draft": r["draft"],
            "citekey": r["citekey"],
            "in_ledger": _flag(known, r["citekey"]),
            "body": r["body"],
            "rank": r["rank"],
        }
        for r in search(con, text, limit)
    ]


def _gaps(gaps: list[Gap]) -> list[dict]:
    return [{"draft": g.draft, "file": g.file, "line": g.line, "why": g.why} for g in gaps]


@results.command(DISCOVER)
def build_dossier_discover(
    query: str | None = None,
    *,
    paper: str | None = None,
    title: str | None = None,
    draft: str | None = None,
    contested: bool = False,
    limit: int = 20,
) -> DossierDiscoverPayload:
    """Read-only; a missing ledger leaves `in_ledger` None, never an error."""
    chosen = [
        n
        for n, v in (
            ("query", query),
            ("paper", paper),
            ("title", title),
            ("draft", draft),
            ("contested", contested or None),
        )
        if v
    ]
    if len(chosen) != 1:
        raise UsageRefused(
            "Pass exactly one of a text query, --paper, --title, --draft or --contested; "
            f"got {', '.join(chosen) or 'none'}."
        )
    if limit < 1:
        raise UsageRefused("--limit must be at least 1.")
    collected = collect()
    view = "paper" if title else chosen[0] if chosen[0] != "query" else "find"
    if not collected.drafts:
        events.note("No dossiers found, so there is nothing to search.")
        return DossierDiscoverPayload(view=view, rows=[], gaps=[], drafts_read=0)
    known = known_citekeys()
    with closing(open_index(collected)) as con:
        if title:
            rows = _paper_rows(con, _title_key(title), limit + 1, known)
        elif paper:
            rows = _paper_rows(con, paper, limit + 1, known)
        elif draft:
            rows = _draft_rows(con, _resolve_draft(collected, draft), limit + 1, known)
        elif contested:
            rows = _contested_rows(con, limit + 1, known)
        else:
            rows = _find_rows(con, query or "", limit + 1, known)
    return DossierDiscoverPayload(
        view=view,
        rows=_with_paths(rows[:limit], collected.paths),
        gaps=_gaps(collected.gaps),
        drafts_read=len(collected.drafts),
        truncated=len(rows) > limit,
    )
