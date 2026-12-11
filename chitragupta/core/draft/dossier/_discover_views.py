"""`dossier discover`'s per-paper, per-draft, contested and text views: one SQL
query each over the per-call index."""

import sqlite3

from chitragupta.core.draft.dossier._discover_index import search
from chitragupta.core.draft.dossier._discover_rows import clip
from chitragupta.core.draft.dossier._discover_shapes import (
    ContestedRow,
    DraftRow,
    FindRow,
    PaperRow,
)
from chitragupta.core.refusals import NotFound


FILE = "CASE verdict WHEN 'kept' THEN 'evidence.md' ELSE 'rejected.md' END AS file"


def _citations(con: sqlite3.Connection, draft: str, citekey: str) -> list[dict]:
    return [
        dict(c)
        for c in con.execute(
            "SELECT section, line, text FROM citations WHERE draft = ? AND citekey = ?"
            " ORDER BY line",
            (draft, citekey),
        )
    ]


def flag(known: set[str] | None, citekey: str) -> bool | None:
    return None if known is None else citekey in known


def paper_rows(
    con: sqlite3.Connection,
    citekey: str,
    limit: int,
    known: set[str] | None,
    labels: dict[str, list[dict]],
    titles: dict[str, str],
) -> list[PaperRow]:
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
            f"SELECT verdict, relevance, claim, query, reason, {FILE}, line FROM judgements"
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
                "in_ledger": flag(known, citekey),
                "title": titles.get(citekey),
                "topics": labels.get(citekey, []),
                "verdicts": [j["verdict"] for j in judged],
                "judgements": [dict(j) for j in judged],
                "citations": [dict(c) for c in cited],
            }
        )
    return rows


def draft_rows(
    con: sqlite3.Connection,
    name: str,
    limit: int,
    known: set[str] | None,
    titles: dict[str, str],
) -> list[DraftRow]:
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
            f"SELECT verdict, relevance, claim, query, reason, {FILE}, line FROM judgements"
            " WHERE draft = ? AND citekey = ? ORDER BY verdict",
            (name, key),
        ).fetchall()
        cited = _citations(con, name, key)
        rows.append(
            {
                "draft": name,
                "citekey": key,
                "in_ledger": flag(known, key),
                "verdicts": [j["verdict"] for j in judged],
                "reasons": [clip(j["reason"]) for j in judged if j["reason"]],
                "cited": bool(cited),
                "sections": sorted({c["section"] for c in cited if c["section"]}),
                "title": titles.get(key),
                "judgements": [dict(j) for j in judged],
                "citations": cited,
            }
        )
    return rows


def contested_rows(
    con: sqlite3.Connection, limit: int, known: set[str] | None, titles: dict[str, str]
) -> list[ContestedRow]:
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
            f"SELECT draft, relevance, claim, {FILE}, line FROM judgements"
            " WHERE citekey = ? AND verdict = 'kept' ORDER BY draft",
            (key,),
        ).fetchall()
        rejected = con.execute(
            f"SELECT draft, query, reason, {FILE}, line FROM judgements WHERE citekey = ?"
            " AND verdict = 'rejected' ORDER BY draft",
            (key,),
        ).fetchall()
        rows.append(
            {
                "citekey": key,
                "in_ledger": flag(known, key),
                "title": titles.get(key),
                "drafts": sorted({r["draft"] for r in kept} | {r["draft"] for r in rejected}),
                "across_drafts": any(k["draft"] != r["draft"] for k in kept for r in rejected),
                "kept": [
                    {
                        "draft": r["draft"],
                        "relevance": clip(r["relevance"]),
                        "claim": clip(r["claim"]),
                        "file": r["file"],
                        "line": r["line"],
                        "citations": _citations(con, r["draft"], key),
                    }
                    for r in kept
                ],
                "rejected": [
                    {
                        "draft": r["draft"],
                        "query": r["query"],
                        "reason": clip(r["reason"]),
                        "file": r["file"],
                        "line": r["line"],
                    }
                    for r in rejected
                ],
            }
        )
    return rows


def find_rows(
    con: sqlite3.Connection, text: str, limit: int, known: set[str] | None
) -> list[FindRow]:
    return [
        {
            "kind": r["kind"],
            "draft": r["draft"],
            "citekey": r["citekey"],
            "in_ledger": flag(known, r["citekey"]),
            "body": clip(r["body"]),
            "rank": r["rank"],
        }
        for r in search(con, text, limit)
    ]
