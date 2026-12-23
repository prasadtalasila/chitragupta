"""`draft query`: ask the corpus, and keep what it answered."""

import argparse
import sys
from collections.abc import Iterator
from functools import partial

from chitragupta.cli.draft._dossier_pick import DRAFT_PATH_HELP
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.query import (
    QueryDeletedPayload,
    QueryListPayload,
    QueryPaper,
    QueryRunPayload,
    QuerySendPayload,
    QueryShowPayload,
    build_query_delete,
    build_query_list,
    build_query_run,
    build_query_send,
    build_query_show,
    build_query_summary,
)
from chitragupta.core.draft.query._collections import QueryCollection
from chitragupta.core.draft.query._run import DEFAULT_K
from chitragupta.core.draft.query._summary import MAX_WORDS
from chitragupta.core.progname import prog_for

BUILDS = {  # pylint: disable=invalid-name
    "run": build_query_run,
    "list": build_query_list,
    "show": build_query_show,
    "summary": build_query_summary,
    "delete": build_query_delete,
    "send": build_query_send,
}

CHANGED = "The corpus has changed since, so the results and summary may be out of date."


def _count(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"not a whole number from 1: {raw!r}")
    return value


def _add_run(sub) -> None:
    p_run = sub.add_parser("run", help="Ranked papers, each with its best passages")
    p_run.add_argument("query")
    p_run.add_argument(
        "--semantic",
        action="store_true",
        help="Rank by meaning with the embedding index instead of by keywords; refused "
        "where there is no index",
    )
    p_run.add_argument(
        "--collection",
        help="Only papers in this collection or beneath it: a slug path, or a display path "
        "with '/' (`corpus ledger --collections` lists both); an unknown one exits 2",
    )
    p_run.add_argument(
        "--k", type=_count, default=DEFAULT_K, help=f"Papers to return (default {DEFAULT_K})"
    )
    p_run.add_argument(
        "--prompt",
        action="store_true",
        help="Also print the prompt that asks an agent to summarise these passages",
    )
    p_run.add_argument(
        "--save", action="store_true", help="Keep the query and its results under content/queries/"
    )


def _add_saved(sub) -> None:
    p_list = sub.add_parser("list", help="The saved queries, newest first")
    p_list.add_argument("--find", metavar="TEXT", help="Only queries that contain this text")
    p_show = sub.add_parser(
        "show", help="One saved query, with the result numbers it was saved with"
    )
    p_show.add_argument("id")
    p_show.add_argument(
        "--copy", action="store_true", help="Print it as plain text to paste, each passage cited"
    )
    p_summary = sub.add_parser("summary", help="File a summary with a saved query, read from stdin")
    p_summary.add_argument("id")
    p_delete = sub.add_parser("delete", help="Delete one saved query and its summary")
    p_delete.add_argument("id")


def _add_send(sub) -> None:
    p_send = sub.add_parser(
        "send", help="Add a saved query, and passages of it, to a section of a draft's outline"
    )
    p_send.add_argument("id")
    p_send.add_argument("--draft", required=True, help=DRAFT_PATH_HELP)
    p_send.add_argument(
        "--heading",
        required=True,
        help="The outline section to add to, as `dossier outline` names it",
    )
    p_send.add_argument(
        "--passages",
        nargs="+",
        type=_count,
        metavar="N",
        help="Result numbers, as `show` prints them; without it the query goes alone",
    )
    p_send.add_argument(
        "--apply", action="store_true", help="Write the lines; without it they are only shown"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(
        prog=f"{prog_for('draft')} query",
        description="Ask the corpus: ranked papers and their best passages. A query can be saved "
        "with its results and a summary.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    _add_run(sub)
    _add_saved(sub)
    _add_send(sub)
    for each in sub.choices.values():
        each.add_argument("--json", action="store_true", help="Machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import run

    # Read here: a builder never reads stdin.
    text = sys.stdin.read() if args.command == "summary" else ""
    return run(
        f"draft query {args.command}",
        partial(_build, args, text),
        RENDERS[args.command],
        as_json=args.json,
    )


def _build(
    args: argparse.Namespace, text: str
) -> QueryRunPayload | QueryListPayload | QueryShowPayload | QueryDeletedPayload | QuerySendPayload:
    if args.command == "run":
        return build_query_run(
            args.query,
            semantic=args.semantic,
            collection=args.collection,
            k=args.k,
            prompt=args.prompt,
            save=args.save,
        )
    if args.command == "list":
        return build_query_list(args.find)
    if args.command == "show":
        return build_query_show(args.id, copy=args.copy)
    if args.command == "summary":
        return build_query_summary(args.id, text)
    if args.command == "send":
        return build_query_send(
            args.id,
            draft=args.draft,
            heading=args.heading,
            passages=args.passages,
            apply=args.apply,
        )
    return build_query_delete(args.id)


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
            "missing. `python -m chitragupta.corpus sync` parses them again.\n"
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
            yield f"  Longer than {MAX_WORDS} words ({check['words']})\n"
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
