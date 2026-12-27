"""What `draft query` prints of each payload."""

from collections.abc import Iterator

from chitragupta.core.draft.query import (
    QueryDeletedPayload,
    QueryListPayload,
    QueryPaper,
    QueryRunPayload,
    QuerySendPayload,
    QueryShowPayload,
)
from chitragupta.core.draft.query._collections import QueryCollection
from chitragupta.core.progname import prog_for

CHANGED = "The corpus has changed since, so the results and summary may be out of date."


def _paper_lines(papers: list[QueryPaper]) -> Iterator[str]:
    for paper in papers:
        yield f"{paper['title'] or paper['citekey']}\n"
        yield f"  {paper['citekey']}" + (f" ({paper['year']})\n" if paper["year"] else "\n")
        for passage in paper["passages"]:
            page = "?" if passage["page"] is None else passage["page"]
            yield f"  [{passage['number']}] p.{page}  {' '.join(passage['text'].split())}\n"
        yield "\n"


def _within(collection: QueryCollection | None) -> str:
    return f" in {collection['name']}" if collection else ""


def _ranking(payload: QueryRunPayload) -> str:
    if payload["mode"] == "keyword":
        return "keywords (BM25)"
    return "meaning" + (", then reranked" if payload["reranked"] else "")


def _run_lines(payload: QueryRunPayload) -> Iterator[str]:
    yield from _paper_lines(payload["papers"])
    if payload["reason"]:
        yield f"{payload['reason']}\n"
    if payload["unsearched"]:
        yield (
            f"{payload['unsearched']} parsed paper(s) could not be searched: their text is "
            f"missing. `{prog_for('corpus')} sync` parses them again.\n"
        )
    if payload["papers"]:
        within = _within(payload["collection"])
        yield f"{len(payload['papers'])} paper(s){within}, ranked by {_ranking(payload)}.\n"
    if payload["prompt"]:
        yield f"\n{payload['prompt']}\n"
    if payload["saved"]:
        yield f"Saved as {payload['saved']}\n"


def render_run(payload: QueryRunPayload) -> str:
    return "".join(_run_lines(payload))


def _list_lines(payload: QueryListPayload) -> Iterator[str]:
    for row in payload["queries"]:
        parts = [
            row["saved_at"][:10],
            row["mode"] + _within(row["collection"]),
            f"{row['papers']} paper(s)",
            f"{row['passages']} passage(s)",
            "summary" if row["summary"] else "no summary",
            *(["corpus changed since"] if row["changed"] else []),
        ]
        yield f"{row['id']}\n  {row['query']}\n  {', '.join(parts)}\n"
    for held in payload["unreadable"]:
        yield f"{held}\n  damaged: it can only be deleted\n"
    for held in payload["later"]:
        yield f"{held}\n  written by a later version of chitragupta: update to read it\n"


def render_list(payload: QueryListPayload) -> str:
    return "".join(_list_lines(payload)) or "No saved queries.\n"


def _show_lines(payload: QueryShowPayload) -> Iterator[str]:
    yield f"{payload['query']}\n"
    how = payload["mode"] + _within(payload["collection"])
    yield f"  {payload['id']}, saved {payload['saved_at'][:10]}, {how}\n"
    if payload["changed"]:
        yield f"  {CHANGED}\n"
    yield "\n"
    if payload["summary"]:
        check = payload["summary"]["check"]
        yield f"Summary written by the agent\n{payload['summary']['text']}\n"
        if check["unknown"]:
            yield f"  Cites papers it was not given: {', '.join(check['unknown'])}\n"
        if check["too_long"]:
            yield f"  Longer than {check['limit']} words ({check['words']})\n"
        yield "\n"
    yield from _paper_lines(payload["papers"])


def render_show(payload: QueryShowPayload) -> str:
    return payload["copied"] or "".join(_show_lines(payload))


def render_delete(payload: QueryDeletedPayload) -> str:
    return f"deleted {payload['id']}\n"


def render_send(payload: QuerySendPayload) -> str:
    lines = [*payload["queries"], *payload["picks"]]
    if not lines:
        return "Already there. Nothing was added.\n"
    done = "Added" if payload["applied"] else "Would add"
    said = [f"{done} to {payload['heading']} in {payload['outline']}:", *(f"  {x}" for x in lines)]
    if payload["skeleton"] and not payload["applied"]:
        said.append("There is no outline yet, so it is built from the draft's headings first.")
    if not payload["applied"]:
        said.append("--apply writes it.")
    return "\n".join(said) + "\n"


RENDERS = {  # pylint: disable=invalid-name
    "run": render_run,
    "list": render_list,
    "show": render_show,
    "summary": render_show,
    "delete": render_delete,
    "send": render_send,
}
