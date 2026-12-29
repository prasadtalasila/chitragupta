"""`dossier discover`'s text: every citekey printed is one a dossier row or
draft citation already carried, and a gap is always reported, never dropped."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import BARE, Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._discover import DossierDiscoverPayload, build_dossier_discover
from chitragupta.core.refusals import NotFound, UsageRefused


def _ledger(row: dict) -> str:
    return " (not parsed in the ledger)" if row["in_ledger"] is False else ""


def _find(row: dict) -> Iterator[str]:
    yield f"{row['citekey']}{_ledger(row)}  {row['draft']}  [{row['kind']}]\n"
    yield f"    {row['body']}\n"


def _paper(row: dict) -> Iterator[str]:
    state = ", ".join(row["verdicts"]) or "cited"
    yield f"{row['draft']}  {row['citekey']}{_ledger(row)}: {state}\n"
    for judged in row["judgements"]:
        detail = judged["claim"] or judged["reason"]
        if detail:
            yield f"    {judged['verdict']}: {detail}\n"
    for cited in row["citations"]:
        yield f"    cited in {cited['section'] or 'the draft'}, line {cited['line']}\n"
    if row["topics"]:
        yield f"    topics: {', '.join(t['label'] for t in row['topics'])}\n"


def _draft(row: dict) -> Iterator[str]:
    state = ", ".join(row["verdicts"]) or "cited only"
    yield f"{row['citekey']}{_ledger(row)}: {state}\n"
    for reason in row["reasons"]:
        yield f"    {reason}\n"
    if row["sections"]:
        yield f"    cited in {', '.join(row['sections'])}\n"


def _contested(row: dict) -> Iterator[str]:
    where = "across drafts" if row["across_drafts"] else "within one draft"
    yield f"{row['citekey']}{_ledger(row)}  contested {where}: {', '.join(row['drafts'])}\n"
    for kept in row["kept"]:
        yield f"    kept in {kept['draft']}: {kept['claim']}\n"
    for rejected in row["rejected"]:
        yield (
            f"    rejected in {rejected['draft']} for {rejected['query']!r}: {rejected['reason']}\n"
        )


def _topic(row: dict) -> Iterator[str]:
    sides = [
        f"{side} in {', '.join(e['draft'] for e in row[side])}"
        for side in ("kept", "rejected", "cited")
        if row[side]
    ]
    state = "; ".join(sides) or "unused"
    yield f"{row['citekey']}{_ledger(row)}  score {row['score']:.2f}: {state}\n"


def _topics(row: dict) -> Iterator[str]:
    yield (
        f"{row['topic']}: {row['members']} members, {row['used']} used, "
        f"{row['rejected']} rejected, {row['unused']} unused\n"
    )


BLOCKS = {
    "find": _find,
    "paper": _paper,
    "draft": _draft,
    "contested": _contested,
    "topic": _topic,
    "topics": _topics,
}


def _drafts_of(row: dict) -> Iterator[str]:
    if "draft" in row:
        yield row["draft"]
    yield from row.get("drafts", ())
    for name in ("kept", "rejected", "cited"):
        if isinstance(row.get(name), list):
            yield from (entry["draft"] for entry in row[name])


def _filters(payload: DossierDiscoverPayload) -> str:
    asked = payload["filters"]
    named = [
        f"{label} {asked[key]}"
        for label, key in (
            ("paper", "paper"),
            ("title", "title"),
            ("draft", "draft"),
            ("topic", "topic"),
            ("verdict", "verdict"),
            ("text", "query"),
        )
        if asked[key]
    ]
    return ", ".join(named) or "all papers in all drafts"


def _summary(payload: DossierDiscoverPayload) -> str:
    done = payload["summary"]
    noun = "draft" if done["drafts"] == 1 else "drafts"
    return f"{done['drafts']} {noun} · {done['kept']} kept · {done['rejected']} rejected\n"


def discover_lines(payload: DossierDiscoverPayload) -> Iterator[Line]:
    yield out(f"{_filters(payload)}\n")
    if not payload["rows"]:
        yield out("Nothing found.\n")
    for row in payload["rows"]:
        for text in BLOCKS[payload["view"]](row):
            yield out(text)
    if payload["truncated"]:
        yield out(
            f"showing {len(payload['rows'])} of {payload['total']}; raise --limit to see more\n"
        )
    if payload["view"] != "topics":
        yield out(_summary(payload))
    gaps = payload["gaps"]
    if payload["view"] == "topics":
        mine = gaps
    else:
        shown = {draft for row in payload["rows"] for draft in _drafts_of(row)}
        mine = [gap for gap in gaps if gap["draft"] in shown]
    for gap in mine:
        where = f"{gap['file']}:{gap['line']}" if gap["line"] else gap["file"]
        yield out(f"  {gap['draft']} {where}: {gap['why']}\n")
    if len(gaps) > len(mine):
        yield out(f"and {len(gaps) - len(mine)} more gaps in other drafts\n")
    if gaps:
        yield out(f"unparsed: {len(gaps)} gaps\n")


COMMANDS = {
    "discover": Command(
        build_dossier_discover,
        lambda a: build_dossier_discover(
            a.query,
            paper=a.paper,
            title=a.title,
            draft=a.draft,
            contested=a.contested,
            topic=a.topic,
            topics=a.topics,
            verdict=a.verdict,
            group_by=a.group_by,
            limit=a.limit,
        ),
        discover_lines,
        {NotFound: BARE, UsageRefused: BARE, DossierError: ERROR},
    ),
}
