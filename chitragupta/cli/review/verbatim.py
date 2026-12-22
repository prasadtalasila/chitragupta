"""`review verbatim`: how much wording a draft shares with the sources it cites."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

from chitragupta.cli._run import DEFAULT_STYLE, dispatched, print_dispatched, print_refusal
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.cli.review._verbatim_render import (
    render_locate,
    render_overlap,
    render_recheck,
    render_scan,
    render_scan_report,
)
from chitragupta.core import results, review
from chitragupta.core.refusals import Refusal, UsageRefused
from chitragupta.core.review.verbatim_check import (
    NOT_YET_PRINTED,
    build_verbatim_locate,
    build_verbatim_overlap,
    build_verbatim_recheck,
    build_verbatim_scan,
)

BUILDS = {  # pylint: disable=invalid-name
    "overlap": build_verbatim_overlap,
    "scan": build_verbatim_scan,
    "recheck": build_verbatim_recheck,
    "locate": build_verbatim_locate,
}
RENDERS = {  # pylint: disable=invalid-name
    "overlap": render_overlap,
    "scan": render_scan,
    "recheck": render_recheck,
    "locate": render_locate,
}

REFUSALS = {UsageRefused: DEFAULT_STYLE}
_JSON_HELP = "Print the result as JSON instead of as text."


def _bounded_int(minimum: int, name: str) -> Callable[[str], int]:
    """An argparse `type` that rejects an out-of-range value as a usage
    error: `--limit 0` and a negative `--gap` otherwise degrade silently
    into "nothing to report".
    """

    def parse(raw: str) -> int:
        try:
            value = int(raw)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{raw!r} is not a valid value") from None
        if value < minimum:
            raise argparse.ArgumentTypeError(f"{name} must be >= {minimum}")
        return value

    return parse


def _add_scan(sub) -> None:
    p_scan = sub.add_parser("scan", help="whole-draft x whole-corpus scan")
    p_scan.add_argument("draft", help="Markdown draft to scan")
    p_scan.add_argument(
        "--min-run",
        type=_bounded_int(1, "--min-run"),
        default=None,
        help="Reporting length floor in words (default: the corpus index's own n-gram size)",
    )
    p_scan.add_argument(
        "--gap",
        type=_bounded_int(0, "--gap"),
        default=None,
        help="Non-matching words tolerated inside a run (default: 1)",
    )
    p_scan.add_argument(
        "--limit",
        type=_bounded_int(1, "--limit"),
        default=None,
        help="Cap how many findings print (default: all of them)",
    )
    p_scan.add_argument(
        "--json",
        action="store_true",
        help="Print the findings as JSON instead of as text, for a "
        "caller that would otherwise parse the printed form. "
        "--write files it beside the report either way.",
    )
    p_scan.add_argument(
        "--write",
        action="store_true",
        help="Also write the report to content/review/, mirroring the "
        "draft's path. Off by default: printing is the usual use.",
    )
    p_scan.add_argument(
        "--lexical",
        action="store_true",
        help="With --write: re-run only the exact and skip-gram tiers and re-file the "
        "report, keeping the filed restatements whose words are still in the draft. "
        "Takes no --min-run, --gap, --limit or --formats: they are the filed report's.",
    )
    p_scan.add_argument(
        "--line",
        type=_bounded_int(1, "--line"),
        metavar="N",
        help="Also print the card of each flagged passage in the block holding line N: "
        "the draft's words beside the source's, and the command that accepts it. Never filed.",
    )
    _emit.add_formats(p_scan)
    # Unset, so --lexical can refuse one that was given.
    p_scan.set_defaults(formats=None)


def build_parser(parser: argparse.ArgumentParser | None = None) -> argparse.ArgumentParser:
    """The `verbatim` aid's four modes, declared once for __main__."""
    if parser is None:
        parser = ClickParser(
            description="Report how much wording a draft shares with the sources it cites.",
        )
    sub = parser.add_subparsers(dest="mode")

    p_overlap = sub.add_parser("overlap", help="per-citekey verbatim runs")
    p_overlap.add_argument("draft", help="Markdown draft to check")
    p_overlap.add_argument("citekey", help="The cited source to compare against")
    p_overlap.add_argument(
        "--n",
        type=_bounded_int(1, "--n"),
        default=8,
        help="Minimum run length in words (default: 8)",
    )
    p_overlap.add_argument("--json", action="store_true", help=_JSON_HELP)

    _add_scan(sub)

    p_recheck = sub.add_parser("recheck", help="this scan against a recorded one")
    p_recheck.add_argument("draft", help="Markdown draft to re-scan")
    p_recheck.add_argument(
        "--baseline",
        required=True,
        help="A scan payload to compare against, as written by "
        "`scan --write`. Its --min-run and --gap are reused, "
        "so the two scans are comparable.",
    )
    p_recheck.add_argument(
        "--json", action="store_true", help="Print the comparison as JSON instead of as text."
    )

    p_locate = sub.add_parser("locate", help="which page a phrase is on")
    p_locate.add_argument("citekey", help="The source to search")
    p_locate.add_argument("phrases", nargs="+", help="Phrases to locate")
    p_locate.add_argument("--json", action="store_true", help=_JSON_HELP)

    # The entry point's `verbatim` subparser is a different parser object,
    # so run() needs this one to print help when no mode was given.
    parser.set_defaults(_parser=parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    """No mode prints the usage and exits 0: the same request as `--help`,
    not an error.
    """
    parser = build_parser()
    return run(parser.parse_args(sys.argv[1:] if argv is None else argv))


# Catches `UsageRefused` alone: `cli/_run.run` would also catch `NoLedger`,
# which the dispatcher prints with its own `[error]` prefix.
def _show(
    build: Callable[[], Mapping[str, Any]], render: Callable[[Any], str], as_json: bool
) -> int:
    try:
        payload = build()
    except UsageRefused as exc:
        return print_refusal(exc, REFUSALS, as_json=as_json)
    except Refusal as exc:
        if not dispatched(exc, as_json, "review"):
            raise
        return print_dispatched(exc, as_json=as_json)
    sys.stdout.write(json.dumps(payload, indent=2) + "\n" if as_json else render(payload))
    return 0


def _scan(args: argparse.Namespace) -> int:
    return _emit.run(
        args.draft,
        partial(
            build_verbatim_scan,
            min_run=args.min_run,
            gap=args.gap,
            limit=args.limit,
            formats=None if args.formats is None else _emit.formats(args),
            write=args.write,
            lexical=args.lexical,
            line=args.line,
        ),
        render_scan_report,
        as_json=args.json,
        refusals=REFUSALS,
        not_yet_printed=NOT_YET_PRINTED,
    )


def run(args: argparse.Namespace) -> int:
    """Exits 0 findings or not; 1 for a draft the layer will not read; 2
    for a malformed invocation."""
    if args.mode is None:
        args._parser.print_help()
        return 0
    if args.mode == "locate":
        return _show(
            lambda: build_verbatim_locate(args.citekey, args.phrases), render_locate, args.json
        )
    if args.mode == "scan":
        return _scan(args)
    if args.mode == "overlap":
        build = partial(build_verbatim_overlap, Path(args.draft), args.citekey, args.n)
    else:
        build = partial(build_verbatim_recheck, Path(args.draft), args.baseline)
    # Only the draft check is a refusal here, as in `_emit.run`.
    try:
        review.reviewable(Path(args.draft))
    except Refusal as exc:
        if args.json:
            results.refused(exc, build.func, *build.args)
        return print_refusal(exc, {}, as_json=args.json)
    return _show(build, RENDERS[args.mode], args.json)
