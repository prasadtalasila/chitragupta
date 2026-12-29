"""`dossier discover`'s filters: one INSERT that keeps the (draft, citekey) pairs every given filter
allows. Blank means all; no filter ever adds a citekey the dossiers or drafts did not carry.
"""

import json
import sqlite3
from dataclasses import dataclass

from chitragupta.core.progname import prog_for
from chitragupta.core.corpus.discover import _data
from chitragupta.core.draft.dossier_files import _corpus_rows, known_citekeys
from chitragupta.core.draft.dossier._discover_index import search
from chitragupta.core.draft.dossier._discover_rows import Collected
from chitragupta.core.draft.dossier._discover_shapes import Filters, Summary
from chitragupta.core.draft.dossier._discover_topics import loaded, resolve_label
from chitragupta.core.refusals import NotFound, UsageRefused

VERDICTS = ("kept", "rejected", "cited", "contested")
GROUPS = ("paper", "draft", "topic")
CANDIDATES = 5
ALL = -1

_SAME_PAIR = "x.draft = p.draft AND x.citekey = p.citekey"
_JUDGED = "EXISTS (SELECT 1 FROM judgements x WHERE {pair} AND x.verdict = '{verdict}')"
_VERDICT_CLAUSES = {
    "kept": _JUDGED.format(pair=_SAME_PAIR, verdict="kept"),
    "rejected": _JUDGED.format(pair=_SAME_PAIR, verdict="rejected"),
    "cited": f"EXISTS (SELECT 1 FROM citations x WHERE {_SAME_PAIR})",
}
_GROUP_OF_VIEW = {"find": "paper", "contested": "paper", "topics": "topic"}


@dataclass(frozen=True)
class Ask:
    paper: str | None
    draft: str | None
    topic: str | None
    verdict: str | None
    query: str | None
    group_by: str | None


def _title_key(words: str, *, alone: bool = False) -> str:
    rows = _corpus_rows()
    if rows is None:
        raise NotFound(
            f"No readable ledger to look a title up in. Run `{prog_for('corpus')} sync`, "
            "or pass the citekey with --paper."
        )
    needles = words.lower().split()
    if not needles:
        raise UsageRefused("A title needs at least one word.")
    found = [r for r in rows if all(n in (r["title"] or "").lower() for n in needles)]
    if not found and alone and len(needles) == 1:
        raise NotFound(
            f"{words!r} is no citekey a dossier, draft or the ledger names, and no title "
            f"holds that word. Find the citekey with "
            f"`{prog_for('draft')} retrieve search {words!r}`."
        )
    if not found:
        raise NotFound(
            f"No parsed paper has every word of {words!r} in its title. Find the citekey with "
            f"`{prog_for('draft')} retrieve search {words!r}`."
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


def _paper(collected: Collected, paper: str | None, title: str | None) -> str | None:
    mentioned = {j.citekey for j in collected.judgements} | {c.citekey for c in collected.citations}
    if title:
        key = _title_key(title)
    elif not paper:
        return None
    elif paper in mentioned or paper in (known_citekeys() or set()):
        key = paper
    else:
        key = _title_key(paper, alone=True)
    if key not in mentioned:
        raise NotFound(
            f"No dossier or draft mentions {key}. Search the dossiers' text with "
            f'`{prog_for("draft")} dossier discover "<text>"`.'
        )
    return key


def _refuse_conflicts(**asked) -> None:
    verdict, group_by = asked["verdict"], asked["group_by"]
    clashes = [
        ("--title", "--paper", asked["title"] and asked["paper"]),
        ("--contested", "--verdict", asked["contested"] and verdict not in (None, "contested")),
        ("--topics", "--group-by", asked["topics"] and group_by not in (None, "topic")),
    ]
    for one, other, clash in clashes:
        if clash:
            raise UsageRefused(f"{one} and {other} ask different questions; pass one.")
    if verdict not in (None, *VERDICTS):
        raise UsageRefused(f"--verdict takes one of {', '.join(VERDICTS)}.")
    if group_by not in (None, *GROUPS):
        raise UsageRefused(f"--group-by takes one of {', '.join(GROUPS)}.")


def ask_of(
    collected: Collected,
    *,
    query: str | None,
    paper: str | None,
    title: str | None,
    draft: str | None,
    topic: str | None,
    verdict: str | None,
    group_by: str | None,
    contested: bool,
    topics: bool,
) -> Ask:
    verdict, group_by = verdict or None, group_by or None
    _refuse_conflicts(
        paper=paper,
        title=title,
        contested=contested,
        verdict=verdict,
        topics=topics,
        group_by=group_by,
    )
    if collected.drafts:
        paper = _paper(collected, paper, title)
        draft = _resolve_draft(collected, draft) if draft else None
    return Ask(
        paper=paper or None,
        draft=draft or None,
        topic=resolve_label(loaded(), topic) if topic else None,
        verdict="contested" if contested else verdict,
        query=query or None,
        group_by="topic" if topics else group_by,
    )


def view_of(ask: Ask, given: dict[str, bool]) -> str:
    """`given` names which filters the caller passed; with no grouping, one alone selects its own
    view.
    """
    if ask.group_by == "topic":
        return "topic" if ask.topic else "topics"
    if ask.verdict == "contested":
        return "contested"
    if ask.group_by:
        return ask.group_by
    named = [name for name, value in given.items() if value]
    alone = {"draft": "draft", "topic": "topic", "query": "find"}
    return alone.get(named[0], "paper") if len(named) == 1 else "paper"


def given_of(ask: Ask) -> dict[str, bool]:
    return {
        name: getattr(ask, name) is not None
        for name in ("paper", "draft", "topic", "verdict", "query")
    }


def group_of(ask: Ask, view: str) -> str:
    return ask.group_by or _GROUP_OF_VIEW.get(view, view)


def filters_of(ask: Ask, title: str | None, view: str) -> Filters:
    return {
        "paper": ask.paper,
        "title": title,
        "draft": ask.draft,
        "topic": ask.topic,
        "verdict": ask.verdict,
        "query": ask.query,
        "group_by": group_of(ask, view),
    }


def _hits(con: sqlite3.Connection, query: str) -> None:
    con.execute("CREATE TEMP TABLE hits (draft TEXT, citekey TEXT)")
    con.executemany(
        "INSERT INTO hits VALUES (?, ?)",
        [(r["draft"], r["citekey"]) for r in search(con, query, ALL)],
    )


def _pairs(con: sqlite3.Connection, table: str, clauses: list[str], params: list[str]) -> None:
    con.execute(f"CREATE TEMP TABLE {table} (draft TEXT, citekey TEXT)")
    con.execute(
        f"INSERT INTO {table} SELECT draft, citekey FROM (SELECT draft, citekey FROM judgements"
        " UNION SELECT draft, citekey FROM citations) AS p"
        f" WHERE {' AND '.join(clauses) or '1'}",
        params,
    )


def choose(con: sqlite3.Connection, ask: Ask) -> None:
    """`counted` holds the pairs a topic's counts read: a paper picks topics and a verdict is what
    the counts sort by, so neither narrows them.
    """
    clauses: list[str] = []
    params: list[str] = []
    if ask.draft is not None:
        clauses.append("p.draft = ?")
        params.append(ask.draft)
    if ask.query is not None:
        _hits(con, ask.query)
        clauses.append(f"EXISTS (SELECT 1 FROM hits x WHERE {_SAME_PAIR})")
    _pairs(con, "counted", clauses, params)
    if ask.paper is not None:
        clauses.append("p.citekey = ?")
        params.append(ask.paper)
    if ask.topic is not None:
        members = [m["citekey"] for m in _data.members_of(loaded())[ask.topic]]
        clauses.append("p.citekey IN (SELECT value FROM json_each(?))")
        params.append(json.dumps(members))
    if ask.verdict in _VERDICT_CLAUSES:
        clauses.append(_VERDICT_CLAUSES[ask.verdict])
    _pairs(con, "chosen", clauses, params)
    if ask.verdict == "contested":
        con.execute(
            "DELETE FROM chosen WHERE citekey NOT IN (SELECT citekey FROM judgements"
            " JOIN chosen USING (draft, citekey) GROUP BY citekey"
            " HAVING SUM(verdict = 'kept') > 0 AND SUM(verdict = 'rejected') > 0)"
        )


def summary(con: sqlite3.Connection) -> Summary:
    row = con.execute(
        "SELECT COUNT(DISTINCT draft) AS drafts, COUNT(DISTINCT citekey) AS papers,"
        f" COALESCE(SUM({_VERDICT_CLAUSES['kept']}), 0) AS kept,"
        f" COALESCE(SUM({_VERDICT_CLAUSES['rejected']}), 0) AS rejected,"
        f" COALESCE(SUM({_VERDICT_CLAUSES['cited']}), 0) AS cited,"
        " (SELECT COUNT(*) FROM citations JOIN chosen USING (draft, citekey)) AS citations"
        " FROM chosen AS p"
    ).fetchone()
    return {
        "drafts": row["drafts"],
        "papers": row["papers"],
        "kept": row["kept"],
        "rejected": row["rejected"],
        "cited": row["cited"],
        "citations": row["citations"],
    }
