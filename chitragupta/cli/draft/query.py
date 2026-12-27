"""`draft query`: ask the corpus, and keep what it answered."""

import argparse
import sys
from functools import partial

from chitragupta.cli.draft._dossier_pick import DRAFT_PATH_HELP
from chitragupta.cli.draft._query_render import RENDERS
from chitragupta.cli.help_format import ClickParser
from chitragupta.core.draft.query import (
    QueryDeletedPayload,
    QueryListPayload,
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
from chitragupta.core.draft.query._run import DEFAULT_K
from chitragupta.core.draft.query._summary import DEFAULT_WORDS, MAX_WORDS, MIN_WORDS
from chitragupta.core.progname import prog_for

BUILDS = {  # pylint: disable=invalid-name
    "run": build_query_run,
    "list": build_query_list,
    "show": build_query_show,
    "summary": build_query_summary,
    "delete": build_query_delete,
    "send": build_query_send,
}

WORDS = f"{MIN_WORDS} to {MAX_WORDS} words, default {DEFAULT_WORDS}"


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
        "--words",
        type=int,
        metavar="N",
        help=f"With --prompt, how long the summary may be ({WORDS})",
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
    p_summary.add_argument(
        "--words",
        type=int,
        default=DEFAULT_WORDS,
        metavar="N",
        help=f"The length it was asked for, which it is checked against ({WORDS})",
    )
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
            words=args.words,
            save=args.save,
        )
    if args.command == "list":
        return build_query_list(args.find)
    if args.command == "show":
        return build_query_show(args.id, copy=args.copy)
    if args.command == "summary":
        return build_query_summary(args.id, text, words=args.words)
    if args.command == "send":
        return build_query_send(
            args.id,
            draft=args.draft,
            heading=args.heading,
            passages=args.passages,
            apply=args.apply,
        )
    return build_query_delete(args.id)
