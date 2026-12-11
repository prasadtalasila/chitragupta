"""`dossier discover`'s per-paper, per-draft, contested and text views over the
pairs `choose` kept in the per-call index's `chosen` table."""

import sqlite3

from chitragupta.core.draft.dossier._discover_index import search
from chitragupta.core.draft.dossier._discover_rows import clip
from chitragupta.core.draft.dossier._discover_shapes import (
    ContestedRow,
    DraftRow,
    FindRow,
    PaperRow,
)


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


def _judged(con: sqlite3.Connection, draft: str, citekey: str) -> list[sqlite3.Row]:
    return con.execute(
        f"SELECT verdict, relevance, claim, query, reason, {FILE}, line FROM judgements"
        " WHERE draft = ? AND citekey = ? ORDER BY verdict",
        (draft, citekey),
    ).fetchall()


def chosen_pairs(con: sqlite3.Connection, *, by_draft: bool) -> list[sqlite3.Row]:
    order = "draft, citekey" if by_draft else "citekey, draft"
    return con.execute(f"SELECT draft, citekey FROM chosen ORDER BY {order}").fetchall()


def paper_rows(
    con: sqlite3.Connection,
    pairs: list[sqlite3.Row],
    known: set[str] | None,
    labels: dict[str, list[dict]],
    titles: dict[str, str],
) -> list[PaperRow]:
    rows: list[PaperRow] = []
    for draft, key in pairs:
        judged = _judged(con, draft, key)
        rows.append(
            {
                "draft": draft,
                "citekey": key,
                "in_ledger": flag(known, key),
                "title": titles.get(key),
                "topics": labels.get(key, []),
                "verdicts": [j["verdict"] for j in judged],
                "judgements": [dict(j) for j in judged],
                "citations": _citations(con, draft, key),
            }
        )
    return rows


def draft_rows(
    con: sqlite3.Connection,
    pairs: list[sqlite3.Row],
    known: set[str] | None,
    titles: dict[str, str],
) -> list[DraftRow]:
    rows: list[DraftRow] = []
    for draft, key in pairs:
        judged = _judged(con, draft, key)
        cited = _citations(con, draft, key)
        rows.append(
            {
                "draft": draft,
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


def _across(kept: set[str], rejected: set[str]) -> bool:
    return any(k != r for k in kept for r in rejected)


def contested_keys(con: sqlite3.Connection) -> list[str]:
    sides: dict[str, tuple[set[str], set[str]]] = {}
    for r in con.execute(
        "SELECT DISTINCT citekey, draft, verdict FROM judgements JOIN chosen USING (draft, citekey)"
    ):
        sides.setdefault(r["citekey"], (set(), set()))[r["verdict"] == "rejected"].add(r["draft"])
    both = {key: pair for key, pair in sides.items() if pair[0] and pair[1]}
    return sorted(both, key=lambda key: (not _across(*both[key]), key))


def _sides(con: sqlite3.Connection, key: str, verdict: str, columns: str) -> list[sqlite3.Row]:
    return con.execute(
        f"SELECT draft, {columns}, {FILE}, line FROM judgements JOIN chosen USING (draft, citekey)"
        " WHERE citekey = ? AND verdict = ? ORDER BY draft",
        (key, verdict),
    ).fetchall()


def contested_rows(
    con: sqlite3.Connection, keys: list[str], known: set[str] | None, titles: dict[str, str]
) -> list[ContestedRow]:
    rows: list[ContestedRow] = []
    for key in keys:
        kept = _sides(con, key, "kept", "relevance, claim")
        rejected = _sides(con, key, "rejected", "query, reason")
        drafts = ({r["draft"] for r in kept}, {r["draft"] for r in rejected})
        rows.append(
            {
                "citekey": key,
                "in_ledger": flag(known, key),
                "title": titles.get(key),
                "drafts": sorted(drafts[0] | drafts[1]),
                "across_drafts": _across(*drafts),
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
