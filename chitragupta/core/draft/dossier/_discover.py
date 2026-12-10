"""Cross-draft questions answered from the dossiers: read-only, one SQL query
per view over a per-call index, and no citekey is ever produced that a dossier
or draft did not already carry."""

import difflib
import sqlite3
from contextlib import closing

from chitragupta.core import events, results
from chitragupta.core.corpus.discover import _data, _resolve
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
    Option("topic", "--topic"),
    Flag("topics", "--topics"),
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
        for side in ("kept", "rejected", "cited"):
            entries = row.get(side)
            for entry in entries if isinstance(entries, list) else []:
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
    con: sqlite3.Connection,
    citekey: str,
    limit: int,
    known: set[str] | None,
    labels: dict[str, list[dict]],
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
                "topics": labels.get(citekey, []),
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


def _topic_set() -> dict:
    return _data.load_topic_set()


def _paper_topics() -> dict[str, list[dict]]:
    try:
        return _data.topics_of(_topic_set())
    except _data.MissingArtefact:
        return {}


def _label(topic_set: dict, phrase: str) -> str:
    labels = [t["label"] for t in topic_set["topics"]]
    found = _resolve.exact_match(phrase, labels) or _resolve.fuzzy_match(phrase, labels)
    if found:
        return found
    closest = difflib.get_close_matches(phrase, labels, n=5, cutoff=0)
    raise NotFound(
        f"No topic label matches {phrase!r}. Closest: {', '.join(closest)}. "
        "List them all with `python -m chitragupta.draft dossier discover --topics`."
    )


def _verdicts(
    con: sqlite3.Connection,
) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, list[str]]]:
    kept: dict[str, list[str]] = {}
    rejected: dict[str, list[str]] = {}
    cited: dict[str, list[str]] = {}
    for r in con.execute("SELECT citekey, draft, verdict FROM judgements ORDER BY draft"):
        side = kept if r["verdict"] == "kept" else rejected
        if r["draft"] not in side.setdefault(r["citekey"], []):
            side[r["citekey"]].append(r["draft"])
    for r in con.execute("SELECT DISTINCT citekey, draft FROM citations ORDER BY draft"):
        cited.setdefault(r["citekey"], []).append(r["draft"])
    return kept, rejected, cited


def _topic_rows(con: sqlite3.Connection, phrase: str, known: set[str] | None) -> list[dict]:
    topic_set = _topic_set()
    label = _label(topic_set, phrase)
    kept, rejected, cited = _verdicts(con)
    rows = []
    for member in _data.members_of(topic_set)[label]:
        key = member["citekey"]
        rows.append(
            {
                "topic": label,
                "citekey": key,
                "score": member["score"],
                "in_ledger": _flag(known, key),
                "kept": [{"draft": d} for d in kept.get(key, [])],
                "rejected": [{"draft": d} for d in rejected.get(key, [])],
                "cited": [{"draft": d} for d in cited.get(key, [])],
                "used": key in kept or key in cited,
                "unused": key not in kept and key not in rejected and key not in cited,
            }
        )
    return rows


def _topics_rows(con: sqlite3.Connection) -> list[dict]:
    kept, rejected, cited = _verdicts(con)
    used = kept.keys() | cited.keys()
    rows = []
    for label, members in _data.members_of(_topic_set()).items():
        keys = [m["citekey"] for m in members]
        rows.append(
            {
                "topic": label,
                "members": len(keys),
                "kept": sum(1 for k in keys if k in used),
                "rejected": sum(1 for k in keys if k in rejected and k not in used),
                "unused": sum(1 for k in keys if k not in used and k not in rejected),
            }
        )
    return rows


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
    topic: str | None = None,
    topics: bool = False,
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
            ("topic", topic),
            ("topics", topics or None),
        )
        if v
    ]
    if len(chosen) != 1:
        raise UsageRefused(
            "Pass exactly one of a text query, --paper, --title, --draft, --contested, "
            "--topic or --topics; "
            f"got {', '.join(chosen) or 'none'}."
        )
    if limit < 1:
        raise UsageRefused("--limit must be at least 1.")
    collected = collect()
    view = "paper" if title else chosen[0] if chosen[0] != "query" else "find"
    if not collected.drafts and view not in ("topic", "topics"):
        events.note("No dossiers found, so there is nothing to search.")
        return DossierDiscoverPayload(view=view, rows=[], gaps=[], drafts_read=0)
    known = known_citekeys()
    with closing(open_index(collected)) as con:
        if title:
            rows = _paper_rows(con, _title_key(title), limit + 1, known, _paper_topics())
        elif paper:
            rows = _paper_rows(con, paper, limit + 1, known, _paper_topics())
        elif draft:
            rows = _draft_rows(con, _resolve_draft(collected, draft), limit + 1, known)
        elif contested:
            rows = _contested_rows(con, limit + 1, known)
        elif topic:
            rows = _topic_rows(con, topic, known)
        elif topics:
            rows = _topics_rows(con)
        else:
            rows = _find_rows(con, query or "", limit + 1, known)
    if view in ("topic", "topics"):
        return DossierDiscoverPayload(
            view=view,
            rows=rows if view == "topics" else _with_paths(rows, collected.paths),
            gaps=_gaps(collected.gaps),
            drafts_read=len(collected.drafts),
            truncated=False,
        )
    return DossierDiscoverPayload(
        view=view,
        rows=_with_paths(rows[:limit], collected.paths),
        gaps=_gaps(collected.gaps),
        drafts_read=len(collected.drafts),
        truncated=len(rows) > limit,
    )
