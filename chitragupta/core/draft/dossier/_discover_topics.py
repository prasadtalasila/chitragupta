"""`dossier discover`'s topic views: the topic sets joined to the verdicts of the counted pairs."""

import difflib
import sqlite3

from chitragupta.core.progname import prog_for
from chitragupta.core.corpus.discover import _data, _resolve
from chitragupta.core.draft.dossier._discover_shapes import TopicRow, TopicsRow
from chitragupta.core.refusals import NotFound


def loaded() -> dict:
    return _data.load_topic_set()


def paper_topics() -> dict[str, list[dict]]:
    try:
        return _data.topics_of(loaded())
    except _data.MissingArtefact:
        return {}


def resolve_label(topic_set: dict, phrase: str) -> str:
    labels = [t["label"] for t in topic_set["topics"]]
    found = _resolve.exact_match(phrase, labels) or _resolve.fuzzy_match(phrase, labels)
    if found:
        return found
    closest = difflib.get_close_matches(phrase, labels, n=5, cutoff=0)
    raise NotFound(
        f"No topic label matches {phrase!r}. Closest: {', '.join(closest)}. "
        f"List them all with `{prog_for('draft')} dossier discover --topics`."
    )


def _verdicts(
    con: sqlite3.Connection,
) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, list[str]]]:
    kept: dict[str, list[str]] = {}
    rejected: dict[str, list[str]] = {}
    cited: dict[str, list[str]] = {}
    for r in con.execute(
        "SELECT citekey, draft, verdict FROM judgements JOIN counted USING (draft, citekey)"
        " ORDER BY draft"
    ):
        side = kept if r["verdict"] == "kept" else rejected
        if r["draft"] not in side.setdefault(r["citekey"], []):
            side[r["citekey"]].append(r["draft"])
    for r in con.execute(
        "SELECT DISTINCT citekey, draft FROM citations JOIN counted USING (draft, citekey)"
        " ORDER BY draft"
    ):
        cited.setdefault(r["citekey"], []).append(r["draft"])
    return kept, rejected, cited


def topic_rows(con: sqlite3.Connection, label: str, known: set[str] | None) -> list[TopicRow]:
    kept, rejected, cited = _verdicts(con)
    rows = []
    for member in _data.members_of(loaded())[label]:
        key = member["citekey"]
        rows.append(
            {
                "topic": label,
                "citekey": key,
                "score": member["score"],
                "in_ledger": None if known is None else key in known,
                "kept": [{"draft": d} for d in kept.get(key, [])],
                "rejected": [{"draft": d} for d in rejected.get(key, [])],
                "cited": [{"draft": d} for d in cited.get(key, [])],
                "used": key in kept or key in cited,
                "unused": key not in kept and key not in rejected and key not in cited,
            }
        )
    return rows


def topics_rows(con: sqlite3.Connection, paper: str | None = None) -> list[TopicsRow]:
    kept, rejected, cited = _verdicts(con)
    used = kept.keys() | cited.keys()
    rows = []
    for label, members in _data.members_of(loaded()).items():
        keys = [m["citekey"] for m in members]
        if paper is not None and paper not in keys:
            continue
        rows.append(
            {
                "topic": label,
                "members": len(keys),
                "used": sum(1 for k in keys if k in used),
                "rejected": sum(1 for k in keys if k in rejected and k not in used),
                "unused": sum(1 for k in keys if k not in used and k not in rejected),
            }
        )
    return rows
