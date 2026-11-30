"""`review digest`: how much of a verbatim digest is not the sources' own words."""

import argparse
from pathlib import Path

from chitragupta.cli._run import DEFAULT_STYLE
from chitragupta.cli.help_format import ClickParser
from chitragupta.cli.review import _emit
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._digest_match import CLASSES
from chitragupta.core.review.verbatim_digest import (
    DigestPayload,
    DigestRecheckPayload,
    DigestRecheckReport,
    DigestReport,
    build_digest,
    build_digest_recheck,
)

BUILDS = {"digest": build_digest, "recheck": build_digest_recheck}  # pylint: disable=invalid-name

REFUSALS = {UsageRefused: DEFAULT_STYLE}


def build_parser(parser=None) -> argparse.ArgumentParser:
    if parser is None:
        parser = ClickParser(
            description="How much of a verbatim digest is not the sources' own words.",
        )
    parser.add_argument("draft", help="The digest to check, under content/drafts/")
    _emit.add_formats(parser)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the payload (or, with --baseline, the comparison) as JSON "
        "instead of the summary. The .json sibling is filed either way.",
    )
    parser.add_argument(
        "--baseline",
        help="Compare this run against a previously filed <stem>.digest.json: "
        "resolved, persisting and new items, counts and fractions before and "
        "after, and whether unsupported text fell.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


def run(args: argparse.Namespace) -> int:
    options = {"formats": _emit.formats(args), "record_formats": args.formats}

    def build(draft: Path) -> DigestPayload | DigestRecheckPayload:
        if args.baseline:
            return build_digest_recheck(draft, args.baseline, **options)
        return build_digest(draft, **options)

    render = render_recheck_report if args.baseline else render_report
    return _emit.run(args.draft, build, render, as_json=args.json, refusals=REFUSALS)


def render_text(payload: DigestPayload) -> str:
    return render_report(payload) + _emit.written_lines(payload["written"])


def render_report(_report: DigestReport) -> str:
    return ""


def render_recheck(payload: DigestRecheckPayload) -> str:
    return render_recheck_report(payload) + _emit.written_lines(payload["written"])


def render_recheck_report(report: DigestRecheckReport) -> str:
    lines = [f"baseline: {report['baseline']}", ""]
    for group in ("resolved", "persisting", "new"):
        lines.append(f"{group}: {len(report[group])}")
        lines += [
            f"  - `{item['id']}` [{item['class']}] {item['summary']}" for item in report[group]
        ]
    lines.append("")
    for cls in CLASSES:
        lines.append(f"{cls}: {report['counts_before'][cls]} -> {report['counts_after'][cls]}")
    lines.append(
        f"unsupported fraction: {report['unsupported_before']} -> {report['unsupported_after']}"
    )
    lines.append(f"copied fraction: {report['copied_before']} -> {report['copied_after']}")
    lines.append(f"fell: {'yes' if report['fell'] else 'no'}")
    return "\n".join(lines) + "\n"


RENDERS = {"digest": render_text, "recheck": render_recheck}  # pylint: disable=invalid-name
