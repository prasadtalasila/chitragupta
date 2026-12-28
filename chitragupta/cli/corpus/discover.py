"""`corpus discover`: resolve a phrase to a topic and walk the stored graph."""

import argparse
import json
import sys

from chitragupta.cli.help_format import ClickParser
from chitragupta.core import events
from chitragupta.core.corpus.discover import (
    NOT_YET_PRINTED,
    DiscoverPayload,
    _absence,
    _around,
    _clusters,
    _compare,
    _groups,
    _hops,
    _origin,
    _paths,
    _render,
    build_discover,
)
from chitragupta.core.corpus.discover._views import NOTED, SHOWN
from chitragupta.core.corpus.ledger_refusals import NoLedger
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, UsageRefused, WriteScopeRefused

BUILD = build_discover  # pylint: disable=invalid-name

# The refusals discover raises, itself or through paper search; any other propagates.
REFUSALS = (NoLedger, NotFound, UsageRefused)

_PROSE = {
    "list": _render.render_list,
    "topic": _render.render_topic,
    "search": _render.render_search,
    "paper": _render.render_paper,
    "why": _absence.render,
    "groups": _groups.render_groups,
    "hops": _hops.render_hops,
    "clusters": _clusters.render_clusters,
    "path": _paths.render_path,
    "compare": _compare.render_compare,
    "around": _around.render_around,
}

DESCRIPTION = (
    "Discover topics in the synced corpus: resolve a phrase to a topic, "
    "list its papers and linked topics, show one paper's topics -- or "
    "explore the stored graph analytics: the merge-tree cut (--groups), "
    "family disagreement (--clusters), typed paths (--path), absence "
    "verdicts (--why), set comparison (--compare), hop rings (--hops) "
    "and what surrounds several topics (--around)."
)


def build_parser() -> argparse.ArgumentParser:
    parser = ClickParser(prog=f"{prog_for('corpus')} discover", description=DESCRIPTION)
    parser.add_argument(
        "phrase",
        nargs="*",
        help="a topic to look up -- a known label, a near-miss, or any free phrase",
    )
    parser.add_argument(
        "--paper",
        metavar="CITEKEY",
        help="show this paper's topics instead of resolving a phrase",
    )
    parser.add_argument(
        "--why",
        nargs=2,
        metavar=("TOPIC", "TOPIC"),
        help=(
            "why is there no overlap edge between these two topics? "
            "shared papers, the hypergeometric tail, and the gate's verdict"
        ),
    )
    parser.add_argument(
        "--groups",
        type=int,
        metavar="N",
        help="cut the stored merge tree into as close to N groups as it allows",
    )
    parser.add_argument(
        "--compare",
        nargs="+",
        metavar="TOPIC",
        help=(
            "compare two or more topics: pairwise shared papers, the "
            "papers held by all, the bridges held by several, and the "
            "edges among them"
        ),
    )
    parser.add_argument(
        "--hops",
        metavar="N",
        help=(
            "with a phrase: the topic's neighbourhood as rings by hop "
            "distance (a count, or 'all' for everything reachable); "
            "add --family to measure over one family"
        ),
    )
    parser.add_argument(
        "--clusters",
        action="store_true",
        help=("the stored MCL partitions of both edge families and where they disagree"),
    )
    parser.add_argument(
        "--inflation",
        type=float,
        default=2.0,
        help="which stored inflation --clusters reads (default: 2.0)",
    )
    parser.add_argument(
        "--path",
        nargs=2,
        metavar=("TOPIC", "TOPIC"),
        help=(
            "the strongest chain between two topics over one family "
            "(--family required), each hop with its evidence"
        ),
    )
    parser.add_argument(
        "--family",
        choices=("overlap", "semantic"),
        help=(
            "which edge family --path walks, and --hops and --around measure over -- "
            "never one fused weight"
        ),
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--out",
        metavar="FILE",
        help="also write the topic view as a Markdown overview file",
    )
    parser.add_argument(
        "--k",
        type=int,
        default=5,
        help="results to show when falling back to paper search (default: 5)",
    )
    parser.add_argument(
        "--origins",
        metavar="LIST",
        help=(
            "show only topics of these origins, comma-separated: "
            f"{', '.join(_origin.CLASSES)} (a corroborated topic -- named by hand "
            "and extracted from the corpus -- is shown by seed and by keyword too)"
        ),
    )
    parser.add_argument(
        "--around",
        nargs="+",
        metavar="TOPIC",
        help="show these topics, by their exact labels, and those linked to them, nearest first",
    )
    parser.add_argument(
        "--steps",
        default="1",
        metavar="N",
        help="with --around: how many links away to go, or 'all' (default: 1)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        metavar="N",
        help="with --around: show N topics, counting the ones you chose (default: all)",
    )
    parser.add_argument(
        "--min-papers",
        type=int,
        metavar="N",
        help="show only topics with N papers or more (default: 1)",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    from chitragupta.cli._run import print_refusal
    from chitragupta.core.results import printed
    from chitragupta.core.verdicts import exit_code

    outer = events.current()

    def show(event: events.Event) -> None:
        if event.get("kind") == NOTED:
            if not args.json:
                print(f"note: {event['text']}")
        elif event.get("kind") == SHOWN:
            if not args.json:
                sys.stdout.write(render_text(event["payload"]))
        else:
            outer(event)

    with events.sink(show):
        try:
            payload = _build(args)
        except (*REFUSALS, WriteScopeRefused) as exc:
            # Stderr in every mode, so stdout carries a payload or nothing.
            return print_refusal(exc, {}, as_json=args.json)
    if args.json:
        print(json.dumps(printed(payload, NOT_YET_PRINTED), indent=2))
    if payload.get("out_error"):
        print(payload["out_error"], file=sys.stderr)
    return exit_code("corpus discover", payload)


def _build(args: argparse.Namespace) -> DiscoverPayload:
    return build_discover(
        args.phrase,
        paper=args.paper,
        why=args.why,
        groups=args.groups,
        compare=args.compare,
        hops=args.hops,
        clusters=args.clusters,
        inflation=args.inflation,
        path=args.path,
        family=args.family,
        out=args.out,
        k=args.k,
        origins=args.origins,
        min_papers=args.min_papers,
        around=args.around,
        steps=args.steps,
        limit=args.limit,
    )


def render_text(payload: DiscoverPayload) -> str:
    return _PROSE[payload["view"]](payload) + "\n"
