"""`review agenda`: one ranked, deduplicated worklist merged across every other aid."""

import argparse
import sys
from pathlib import Path

from chitragupta.cli._run import DEFAULT_STYLE
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core import events
from chitragupta.core.corpus.ledger import NoLedger
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _aids
from chitragupta.core.review.agenda import (
    AgendaPayload,
    AgendaRecheckPayload,
    AgendaRecheckReport,
    AgendaReport,
    build_agenda,
    build_agenda_recheck,
)
from chitragupta.core.review.agenda._refresh import NOT_RUN

BUILDS = {"agenda": build_agenda, "recheck": build_agenda_recheck}  # pylint: disable=invalid-name

REFUSALS = {UsageRefused: DEFAULT_STYLE, NoLedger: ("[error] ", "stderr")}


def build_parser(parser=None) -> argparse.ArgumentParser:
    """This aid's flags, hung off the subparser chitragupta/cli/review/ created."""
    if parser is None:
        parser = ClickParser(
            description="One ranked, deduplicated worklist merged across every other aid.",
        )
    parser.add_argument("draft", help="Markdown draft to check")
    _emit.add_formats(parser)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the worklist as JSON instead of just the "
        "written-files summary. The .json sibling is filed beside the "
        "Markdown report either way.",
    )
    parser.add_argument(
        "--accept",
        action="append",
        metavar="ID",
        help="Record this agenda item id as considered and accepted, so "
        "it stays off the worklist while the finding's identity is "
        "unchanged. Repeatable. Only claim-support, uncited-claim and "
        "unsupported-claim may be accepted; an edit to the accepted span "
        "brings the item back, the id being a hash of that span.",
    )
    parser.add_argument(
        "--baseline",
        help="Re-run the eight aids and compare the result against a "
        "previously written agenda .json, reporting resolved/persisting/"
        "new items and the objective count before and after. This is the "
        "only mode that runs another aid -- the bare command never does "
        "-- and it costs seconds rather than milliseconds.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    """Exits 0 whatever the worklist holds: the agenda has no verdict."""
    options = {
        "accept": args.accept or (),
        "formats": _emit.formats(args),
        "record_json": args.json,
    }

    def build(draft: Path) -> AgendaPayload | AgendaRecheckPayload:
        if args.baseline:
            return build_agenda_recheck(draft, args.baseline, **options)
        return build_agenda(draft, **options)

    return _emit.run(
        args.draft,
        build,
        render_recheck_report if args.baseline else render_report,
        as_json=args.json,
        refusals=REFUSALS,
        renderers={NOT_RUN: print_not_run},
    )


def print_not_run(event: events.Event) -> None:
    """A refreshed aid's refusal, as that aid's own command prints it."""
    from chitragupta.cli.review._registry import AIDS  # cycle: the registry imports this module

    table = AIDS[event["aid"]][0].REFUSALS
    prefix, _ = next(table[cls] for cls in _aids.NOT_RUN[event["aid"]].__mro__ if cls in table)
    print(f"{prefix}{event['text']}", file=sys.stderr)


def render_text(payload: AgendaPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(_report: AgendaReport) -> str:
    return ""


def render_recheck(payload: AgendaRecheckPayload) -> str:
    return render_recheck_report(payload) + _emit.written_lines(payload["written"])


def render_recheck_report(report: AgendaRecheckReport) -> str:
    """Every group prints, empty or not: an absent group reads as nonexistent."""
    lines = [f"baseline: {report['baseline']}", ""]
    for label in ("resolved", "persisting", "new", "accepted"):
        lines.append(f"  {label} ({len(report[label])}):")
        if not report[label]:
            lines.append("      -")
        for item in report[label]:
            lines.append(f"      `{item['id']}` [{item['class']}]: {item['summary']}")
        lines.append("")
    lines.append(
        f"objective items (unattended): {report['objective_before']} -> "
        f"{report['objective_after']} ({report['objective_delta']:+d}), "
        f"{report['objective_new']} new"
    )
    if report["not_refreshed"]:
        errors = report["refresh_errors"]
        names = [
            f"{aid} (raised: {errors[aid]})" if aid in errors else aid
            for aid in report["not_refreshed"]
        ]
        lines.append(
            f"not refreshed: {', '.join(names)} -- their items are "
            "an earlier run's, and are left out of every group and count above"
        )
    return "\n".join(lines) + "\n"


RENDERS = {"agenda": render_text, "recheck": render_recheck}  # pylint: disable=invalid-name
